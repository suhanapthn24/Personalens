"""
Uncertainty Engine.

Combines multiple independent signals into a single uncertainty score in
[0, 1], plus human-readable reason codes explaining WHY the system is
uncertain. This deliberately avoids a single threshold rule
(e.g. "if evidence_count < 2: uncertainty = 1") because real uncertainty
has several distinct causes that call for different remedial actions:

  - sparse:        not enough evidence has ever been collected
  - stale:         evidence exists but hasn't been refreshed recently
  - low_quality:   evidence exists but is mostly weak/passive
  - conflicting:   different evidence sources disagree with each other

Each signal is computed independently and then combined with configurable
weights. The combination is a weighted average of sub-scores, each already
normalised to [0, 1], so the final score stays in [0, 1] without needing
an extra squashing function.
"""
from __future__ import annotations

import math
from dataclasses import dataclass
from datetime import datetime, timezone

from app.ml.learner_model import EvidenceEvent, EvidenceType, LearnerConceptState, PRIOR_ALPHA, PRIOR_BETA


@dataclass
class UncertaintyWeights:
    """Configurable weights for each uncertainty signal. Must sum to 1.0."""

    distributional: float = 0.30   # Beta-distribution variance / spread
    sparsity: float = 0.20         # effective evidence count
    quality: float = 0.15          # average evidence quality/weight
    recency: float = 0.20          # time-decayed staleness of performance evidence
    conflict: float = 0.15         # disagreement across evidence sources

    def normalized(self) -> "UncertaintyWeights":
        total = self.distributional + self.sparsity + self.quality + self.recency + self.conflict
        if total <= 0:
            raise ValueError("Uncertainty weights must sum to a positive number")
        return UncertaintyWeights(
            distributional=self.distributional / total,
            sparsity=self.sparsity / total,
            quality=self.quality / total,
            recency=self.recency / total,
            conflict=self.conflict / total,
        )


# Recency half-life in days: after this many days without PERFORMANCE
# evidence, the recency-uncertainty sub-score reaches 0.5, and it
# approaches 1.0 asymptotically for very stale evidence. Configurable
# because different domains "decay" at different rates (e.g. a fast-moving
# coding-tool skill decays faster than a math theorem).
DEFAULT_RECENCY_HALF_LIFE_DAYS = 14.0

# Effective-evidence-count at which sparsity-uncertainty reaches 0.5.
# Chosen so that ~4 solid pieces of evidence is "half as uncertain as
# having none"; it is a smooth saturating curve, not a hard cutoff.
DEFAULT_SPARSITY_HALF_SATURATION = 4.0

SPARSE_THRESHOLD = 0.55
STALE_THRESHOLD = 0.55
LOW_QUALITY_THRESHOLD = 0.55
CONFLICT_THRESHOLD = 0.35


@dataclass
class UncertaintyResult:
    concept_id: str
    uncertainty: float
    reasons: list[str]
    components: dict[str, float]

    def to_dict(self) -> dict:
        return {
            "concept_id": self.concept_id,
            "uncertainty": round(self.uncertainty, 4),
            "reasons": self.reasons,
            "components": {k: round(v, 4) for k, v in self.components.items()},
        }


def _distributional_uncertainty(state: LearnerConceptState) -> float:
    """
    Normalise Beta-distribution variance against the variance of the
    UNIFORM prior Beta(1,1), which is 1/12 (~0.0833). Note this is NOT the
    theoretical maximum variance of a Beta distribution (0.25, attained
    only as alpha,beta -> 0, an unreachable bimodal edge case); it is the
    variance of "we know nothing yet", which is the correct reference
    point for a brand-new concept. A brand-new concept therefore scores
    1.0 here, and variance shrinks (score -> 0) as evidence accumulates
    and the posterior concentrates.
    """
    prior_variance = (PRIOR_ALPHA * PRIOR_BETA) / (
        ((PRIOR_ALPHA + PRIOR_BETA) ** 2) * (PRIOR_ALPHA + PRIOR_BETA + 1)
    )
    return min(1.0, state.mastery_variance / prior_variance)


def _sparsity_uncertainty(
    state: LearnerConceptState,
    half_saturation: float = DEFAULT_SPARSITY_HALF_SATURATION,
) -> float:
    """
    Smooth saturating decay: uncertainty = half_saturation / (half_saturation + n)
    n=0 -> 1.0 (maximally uncertain), n=half_saturation -> 0.5, n->inf -> 0.
    """
    n = max(0.0, state.effective_evidence_count)
    return half_saturation / (half_saturation + n)


def _quality_uncertainty(state: LearnerConceptState) -> float:
    """
    Average evidence "quality" weight actually observed (not the raw
    per-event quality field, but how much each event actually contributed
    relative to the maximum possible PERFORMANCE-grade contribution).
    Low average quality (e.g. mostly passive behaviour) => high uncertainty.
    """
    if not state.evidence_events:
        return 1.0
    from app.ml.learner_model import DEFAULT_EVIDENCE_WEIGHTS

    max_weight = max(DEFAULT_EVIDENCE_WEIGHTS.values())
    scores = []
    for ev in state.evidence_events:
        w = DEFAULT_EVIDENCE_WEIGHTS.get(ev.evidence_type, 0.1)
        scores.append((w * ev.quality) / max_weight)
    avg = sum(scores) / len(scores)
    return max(0.0, 1.0 - avg)


def _recency_uncertainty(
    state: LearnerConceptState,
    now: datetime | None = None,
    half_life_days: float = DEFAULT_RECENCY_HALF_LIFE_DAYS,
) -> float:
    """
    Continuous exponential-decay recency score:
        uncertainty = 1 - 0.5 ** (days_since_validated / half_life_days)
    No performance evidence at all -> uncertainty = 1.0.
    days_since_validated = 0 -> uncertainty = 0.0.
    days_since_validated = half_life_days -> uncertainty = 0.5.
    """
    if state.last_validated_at is None:
        return 1.0
    now = now or datetime.now(timezone.utc)
    last = state.last_validated_at
    if last.tzinfo is None:
        last = last.replace(tzinfo=timezone.utc)
    days_since = max(0.0, (now - last).total_seconds() / 86400.0)
    return 1.0 - (0.5 ** (days_since / half_life_days))


def _conflict_score(state: LearnerConceptState) -> float:
    """
    Measures disagreement between evidence sources by comparing the
    implied mastery of PERFORMANCE evidence vs. SELF_REPORT/BEHAVIOUR
    evidence. If a learner self-reports high confidence but performs
    poorly on diagnostics (or vice versa), conflict is high.

    We approximate "implied mastery per source group" as the fraction of
    correct==True events in each group (self-report events are treated as
    "correct" when magnitude >= 0.5, i.e. the learner claimed to know it).
    """
    perf_events = [e for e in state.evidence_events if e.evidence_type == EvidenceType.PERFORMANCE]
    soft_events = [
        e for e in state.evidence_events
        if e.evidence_type in (EvidenceType.SELF_REPORT, EvidenceType.BEHAVIOUR)
    ]

    def implied_mastery(events: list[EvidenceEvent]) -> float | None:
        if not events:
            return None
        scores = []
        for e in events:
            if e.correct is True:
                scores.append(1.0)
            elif e.correct is False:
                scores.append(0.0)
            else:
                scores.append(e.magnitude)
        return sum(scores) / len(scores)

    perf_mastery = implied_mastery(perf_events)
    soft_mastery = implied_mastery(soft_events)

    if perf_mastery is None or soft_mastery is None:
        return 0.0  # cannot detect conflict without both source types
    return abs(perf_mastery - soft_mastery)


def compute_uncertainty(
    state: LearnerConceptState,
    graph_importance: float = 0.0,
    now: datetime | None = None,
    weights: UncertaintyWeights | None = None,
    half_life_days: float = DEFAULT_RECENCY_HALF_LIFE_DAYS,
) -> UncertaintyResult:
    """
    Combine independent uncertainty signals into a single score plus
    reason codes. graph_importance (0..1) is accepted so that callers can
    surface a "missing performance validation on an important prerequisite"
    style reason, but it does not directly enter the numeric combination
    (importance affects PROBE PRIORITY, not the concept's own uncertainty
    -- conflating the two would make an unimportant concept look falsely
    certain just because nobody has bothered to test it).
    """
    weights = (weights or UncertaintyWeights()).normalized()

    distributional = _distributional_uncertainty(state)
    sparsity = _sparsity_uncertainty(state)
    quality = _quality_uncertainty(state)
    recency = _recency_uncertainty(state, now=now, half_life_days=half_life_days)
    conflict = _conflict_score(state)

    score = (
        weights.distributional * distributional
        + weights.sparsity * sparsity
        + weights.quality * quality
        + weights.recency * recency
        + weights.conflict * conflict
    )
    score = max(0.0, min(1.0, score))

    reasons: list[str] = []
    if sparsity >= SPARSE_THRESHOLD:
        reasons.append("sparse")
    if recency >= STALE_THRESHOLD:
        reasons.append("stale")
    if quality >= LOW_QUALITY_THRESHOLD:
        reasons.append("low_quality")
    if conflict >= CONFLICT_THRESHOLD:
        reasons.append("conflicting")
    if graph_importance >= 0.6 and state.last_validated_at is None:
        reasons.append("missing_performance_on_important_concept")

    return UncertaintyResult(
        concept_id=state.concept_id,
        uncertainty=score,
        reasons=reasons,
        components={
            "distributional": distributional,
            "sparsity": sparsity,
            "quality": quality,
            "recency": recency,
            "conflict": conflict,
        },
    )


def confidence_from_uncertainty(uncertainty: float) -> float:
    """Confidence is simply the complement of uncertainty, kept in [0,1]."""
    return max(0.0, min(1.0, 1.0 - uncertainty))
