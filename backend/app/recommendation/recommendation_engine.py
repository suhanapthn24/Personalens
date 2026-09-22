"""
Recommendation Engine.

Produces a ranked list of study actions from learner state + graph
structure, entirely in deterministic application code (no LLM in the
ranking loop -- the LLM is only used afterwards, by the explainability
layer, to phrase the *reason* for a recommendation in natural language).

Recommendation priority combines:
  - risk: how likely the learner is to struggle on this concept, derived
    from (1 - mastery) weighted by how confident we are in that mastery
    estimate (low confidence attenuates how strongly we act on a low
    mastery score, since it might be wrong)
  - uncertainty: independently boosts priority, because reducing
    uncertainty is valuable even when the point-estimate mastery looks OK
  - importance: structurally important concepts (many downstream
    dependents) are prioritised
  - recency/staleness: concepts without recent validation are nudged up
"""
from __future__ import annotations

from dataclasses import dataclass


@dataclass
class RecommendationInput:
    concept_id: str
    mastery: float
    confidence: float
    uncertainty: float
    importance: float
    evidence_quality: float


@dataclass
class Recommendation:
    concept_id: str
    action: str
    priority: float
    predicted_risk: float
    reasons: list[str]

    def to_dict(self) -> dict:
        return {
            "concept_id": self.concept_id,
            "action": self.action,
            "priority": round(self.priority, 4),
            "predicted_risk": round(self.predicted_risk, 4),
            "reasons": self.reasons,
        }


# Weights controlling how much each factor contributes to priority.
# Configurable so the evaluation framework can run ablations (RQ3): e.g.
# zero out `w_uncertainty` to simulate a "mastery-only, uncertainty-blind"
# baseline recommender for comparison.
DEFAULT_WEIGHTS = {
    "w_risk": 0.40,
    "w_uncertainty": 0.25,
    "w_importance": 0.25,
    "w_staleness": 0.10,
}


def compute_recommendations(
    inputs: list[RecommendationInput],
    weights: dict[str, float] | None = None,
    top_k: int | None = None,
) -> list[Recommendation]:
    weights = weights or DEFAULT_WEIGHTS
    results: list[Recommendation] = []

    for item in inputs:
        # Risk: probability the learner is under-prepared, attenuated by
        # confidence -- if we're not confident in the mastery estimate we
        # don't want it to dominate the risk score on its own.
        risk = (1.0 - item.mastery) * (0.5 + 0.5 * item.confidence)

        priority = (
            weights["w_risk"] * risk
            + weights["w_uncertainty"] * item.uncertainty
            + weights["w_importance"] * item.importance
            + weights["w_staleness"] * (1.0 - item.evidence_quality)
        )

        reasons = []
        if item.uncertainty >= 0.55:
            reasons.append("uncertainty is high for this concept")
        if item.importance >= 0.5:
            reasons.append("it is structurally important (many concepts depend on it)")
        if item.mastery < 0.5:
            reasons.append("current mastery estimate is low")
        if item.evidence_quality < 0.5:
            reasons.append("supporting evidence is weak or stale")
        if not reasons:
            reasons.append("maintaining coverage of a lower-priority concept")

        action = "Diagnostic review" if item.uncertainty >= 0.55 else "Practice review"

        results.append(
            Recommendation(
                concept_id=item.concept_id,
                action=f"{action}: {item.concept_id}",
                priority=max(0.0, min(1.0, priority)),
                predicted_risk=max(0.0, min(1.0, risk)),
                reasons=reasons,
            )
        )

    ranked = sorted(results, key=lambda r: (-r.priority, r.concept_id))
    return ranked[:top_k] if top_k else ranked
