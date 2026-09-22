"""
Active Probe Engine.

Implements ProbeScore(c) = Uncertainty(c) x Importance(c) x Relevance(c)
as specified in both reference documents. Concept selection is entirely
deterministic application code -- the LLM is never asked "which concept
should we probe"; it is only used downstream to word the question once a
concept has already been chosen (see app/llm/*).

Relevance(c) is a configurable function of: whether the concept is part of
the learner's currently active study goal, how recently the learner
interacted with it, and (optionally) proximity to a deadline. A simple,
transparent default is provided; callers can supply their own relevance
function for experimentation (this is exactly the kind of ablation the
evaluation framework in RQ3 needs to be able to swap out).
"""
from __future__ import annotations

from dataclasses import dataclass
from datetime import datetime, timezone
from typing import Callable, Iterable


@dataclass
class ProbeCandidate:
    concept_id: str
    uncertainty: float           # 0..1, from the uncertainty engine
    importance: float            # 0..1, from graph_algorithms.graph_importance
    relevance: float             # 0..1
    reasons: list[str]

    @property
    def score(self) -> float:
        return self.uncertainty * self.importance_floor() * self.relevance_floor()

    def importance_floor(self, floor: float = 0.05) -> float:
        # A concept with zero measured importance (e.g. an isolated leaf
        # node with no downstream dependents) should still be probeable --
        # otherwise leaf concepts could never be selected even when wildly
        # uncertain. We use a small floor rather than letting importance=0
        # zero out the whole product.
        return max(floor, self.importance)

    def relevance_floor(self, floor: float = 0.1) -> float:
        return max(floor, self.relevance)

    def to_dict(self) -> dict:
        return {
            "concept_id": self.concept_id,
            "uncertainty": round(self.uncertainty, 4),
            "importance": round(self.importance, 4),
            "relevance": round(self.relevance, 4),
            "probe_score": round(self.score, 4),
            "reasons": self.reasons,
        }


def default_relevance(
    concept_id: str,
    active_goal_concepts: set[str] | None,
    last_interacted_at: datetime | None,
    now: datetime | None = None,
    interaction_half_life_days: float = 7.0,
) -> float:
    """
    relevance = 0.6 * goal_membership + 0.4 * recency_of_interaction

    - goal_membership: 1.0 if the concept is part of the learner's
      currently active study goal/course focus, else 0.3 (still somewhat
      relevant -- everything in the enrolled course has baseline relevance).
    - recency_of_interaction: exponential decay so concepts the learner
      touched recently (opened notes, asked a question) are more relevant
      to probe right now than ones untouched for weeks.
    """
    now = now or datetime.now(timezone.utc)
    goal_component = 1.0 if (active_goal_concepts and concept_id in active_goal_concepts) else 0.3

    if last_interacted_at is None:
        recency_component = 0.2
    else:
        last = last_interacted_at
        if last.tzinfo is None:
            last = last.replace(tzinfo=timezone.utc)
        days_since = max(0.0, (now - last).total_seconds() / 86400.0)
        recency_component = 0.5 ** (days_since / interaction_half_life_days)

    return max(0.0, min(1.0, 0.6 * goal_component + 0.4 * recency_component))


def rank_probe_candidates(candidates: Iterable[ProbeCandidate]) -> list[ProbeCandidate]:
    """Deterministic ranking by ProbeScore, descending. Ties broken by concept_id for reproducibility."""
    return sorted(candidates, key=lambda c: (-c.score, c.concept_id))


def select_next_probe(candidates: Iterable[ProbeCandidate]) -> ProbeCandidate | None:
    ranked = rank_probe_candidates(candidates)
    return ranked[0] if ranked else None
