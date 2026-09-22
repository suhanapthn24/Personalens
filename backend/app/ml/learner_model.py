"""
Learner mastery model — Beta-Bernoulli implementation.

WHY BETA-BERNOULLI:
A learner's mastery of a concept is not a fact we observe directly; it is a
latent probability that we estimate from noisy evidence (quiz answers,
self-report, behaviour). The Beta distribution is the natural conjugate
prior for a Bernoulli process (right/wrong), which means:

  1. mastery_mean = alpha / (alpha + beta) gives a point estimate in [0, 1].
  2. The *shape* of the distribution (how peaked vs. spread out it is)
     gives us a principled measure of how sure we are about that estimate,
     independent of the mean. Two learners can both have mastery_mean=0.7,
     but one with alpha=7, beta=3 (10 observations) is much better known
     than one with alpha=0.7, beta=0.3 (effectively 1 observation).
  3. Updates are trivial and online: correct evidence adds to alpha,
     incorrect evidence adds to beta, weighted by how much we trust the
     evidence source (see EvidenceWeight below). No retraining required.

This directly implements the MASTERY != CONFIDENCE distinction that is
central to the project: mastery_mean answers "how good is the learner",
while the distribution's concentration (alpha + beta, or equivalently the
variance) feeds the uncertainty engine's answer to "how much do we trust
that number".
"""
from __future__ import annotations

from dataclasses import dataclass, field
from datetime import datetime, timezone
from enum import Enum


class EvidenceType(str, Enum):
    PERFORMANCE = "performance"      # quiz / graded task / diagnostic probe
    BEHAVIOUR = "behaviour"          # opened doc, time spent, revisits
    SELF_REPORT = "self_report"      # "I know this", confidence rating
    CONTENT = "content"              # notes / annotations authored by learner
    STRUCTURAL = "structural"        # inferred from prerequisite graph


# Default evidence weights. These scale how many "pseudo-observations" a
# single evidence event contributes to alpha/beta. Performance evidence is
# weighted highest because it is the only evidence type that directly and
# unambiguously demonstrates competence; behaviour is weakest because
# opening a document proves exposure, not understanding.
#
# These are DEFAULTS ONLY -- they are illustrative starting points chosen
# to satisfy the ordering constraint described in the spec
# (performance > self_report > behaviour). They are not derived from any
# experiment and must be treated as configurable, not as measured results.
DEFAULT_EVIDENCE_WEIGHTS: dict[EvidenceType, float] = {
    EvidenceType.PERFORMANCE: 1.0,
    EvidenceType.SELF_REPORT: 0.4,
    EvidenceType.CONTENT: 0.3,
    EvidenceType.BEHAVIOUR: 0.2,
    EvidenceType.STRUCTURAL: 0.15,
}

# Prior pseudo-counts before any evidence is seen. alpha0 == beta0 == 1.0
# is the uniform (maximally uncertain) prior: mastery_mean = 0.5 with the
# widest possible spread. A new concept starts "unknown", not "known".
PRIOR_ALPHA = 1.0
PRIOR_BETA = 1.0


@dataclass
class EvidenceEvent:
    """A single piece of evidence about a learner's mastery of one concept."""

    evidence_type: EvidenceType
    correct: bool | None   # True/False for graded evidence; None for non-gradable signals (e.g. "opened doc")
    magnitude: float = 1.0  # e.g. self-report confidence in [0,1], or 1.0 for a single quiz answer
    quality: float = 1.0    # source-quality multiplier in [0,1] (e.g. was this validated against source material)
    timestamp: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    source_id: str | None = None  # provenance: chunk_id / probe_id / doc_id


@dataclass
class LearnerConceptState:
    """The digital-twin state for one (user, concept) pair."""

    user_id: str
    concept_id: str
    alpha: float = PRIOR_ALPHA
    beta: float = PRIOR_BETA
    last_validated_at: datetime | None = None  # last time PERFORMANCE evidence was seen
    evidence_count: int = 0
    evidence_events: list[EvidenceEvent] = field(default_factory=list)

    @property
    def mastery(self) -> float:
        """Posterior mean of the Beta distribution: E[theta] = alpha / (alpha + beta)."""
        return self.alpha / (self.alpha + self.beta)

    @property
    def mastery_variance(self) -> float:
        """
        Variance of the Beta distribution.

        Var[theta] = (alpha * beta) / ((alpha + beta)^2 * (alpha + beta + 1))

        Used by the uncertainty engine: a high-variance posterior means the
        mastery estimate could plausibly be quite different from its mean,
        i.e. we should not act on it with full confidence yet.
        """
        a, b = self.alpha, self.beta
        return (a * b) / (((a + b) ** 2) * (a + b + 1))

    @property
    def effective_evidence_count(self) -> float:
        """
        Total pseudo-observations beyond the prior: (alpha + beta) - (alpha0 + beta0).

        This is the quantity that actually drives concentration of the
        posterior. It is distinct from raw evidence_count because weighted
        low-quality evidence contributes less than one full "observation".
        """
        return (self.alpha + self.beta) - (PRIOR_ALPHA + PRIOR_BETA)

    def apply_evidence(
        self,
        event: EvidenceEvent,
        weights: dict[EvidenceType, float] | None = None,
    ) -> None:
        """
        Update alpha/beta from a new evidence event.

        contribution = weight(evidence_type) * magnitude * quality

        Correct evidence adds `contribution` to alpha (pushes mastery up,
        and also increases confidence because alpha+beta grows).
        Incorrect evidence adds `contribution` to beta (pushes mastery
        down, and also increases confidence).
        Non-gradable evidence (correct is None -- e.g. "opened the
        document") contributes a small amount to BOTH alpha and beta,
        split evenly: it slightly sharpens the posterior around its
        current mean (we treat mere exposure as very weak evidence that
        doesn't move the mean) without pretending to know whether the
        learner actually understood the material.
        """
        weights = weights or DEFAULT_EVIDENCE_WEIGHTS
        w = weights.get(event.evidence_type, 0.1)
        contribution = max(0.0, w * event.magnitude * event.quality)

        if event.correct is True:
            self.alpha += contribution
        elif event.correct is False:
            self.beta += contribution
        else:
            # Exposure-only evidence: nudge concentration without moving the mean.
            self.alpha += contribution / 2
            self.beta += contribution / 2

        self.evidence_count += 1
        self.evidence_events.append(event)

        if event.evidence_type == EvidenceType.PERFORMANCE:
            self.last_validated_at = event.timestamp

    def to_dict(self) -> dict:
        return {
            "user_id": self.user_id,
            "concept_id": self.concept_id,
            "alpha": round(self.alpha, 4),
            "beta": round(self.beta, 4),
            "mastery": round(self.mastery, 4),
            "mastery_variance": round(self.mastery_variance, 6),
            "effective_evidence_count": round(self.effective_evidence_count, 3),
            "evidence_count": self.evidence_count,
            "last_validated_at": self.last_validated_at.isoformat() if self.last_validated_at else None,
        }
