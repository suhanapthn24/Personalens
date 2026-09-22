import unittest
from datetime import datetime, timedelta, timezone

from app.probing.probe_engine import (
    ProbeCandidate,
    default_relevance,
    rank_probe_candidates,
    select_next_probe,
)


class TestProbeEngine(unittest.TestCase):
    def test_probe_score_is_product_of_three_factors(self):
        c = ProbeCandidate(concept_id="bayes_theorem", uncertainty=0.8, importance=0.6, relevance=0.5, reasons=[])
        self.assertAlmostEqual(c.score, 0.8 * 0.6 * 0.5, places=6)

    def test_higher_uncertainty_wins_when_other_factors_equal(self):
        low = ProbeCandidate(concept_id="a", uncertainty=0.2, importance=0.5, relevance=0.5, reasons=[])
        high = ProbeCandidate(concept_id="b", uncertainty=0.9, importance=0.5, relevance=0.5, reasons=[])
        ranked = rank_probe_candidates([low, high])
        self.assertEqual(ranked[0].concept_id, "b")

    def test_selection_is_deterministic_for_same_input(self):
        candidates = [
            ProbeCandidate(concept_id="bayes_theorem", uncertainty=0.81, importance=0.7, relevance=0.6, reasons=["sparse"]),
            ProbeCandidate(concept_id="naive_bayes", uncertainty=0.4, importance=0.9, relevance=0.5, reasons=[]),
            ProbeCandidate(concept_id="svm", uncertainty=0.3, importance=0.2, relevance=0.9, reasons=[]),
        ]
        first = select_next_probe(candidates)
        second = select_next_probe(list(reversed(candidates)))
        self.assertEqual(first.concept_id, second.concept_id)
        self.assertEqual(first.concept_id, "bayes_theorem")

    def test_leaf_concept_with_zero_importance_can_still_be_selected(self):
        # importance_floor prevents importance=0 from zeroing the whole score
        leaf = ProbeCandidate(concept_id="leaf", uncertainty=0.9, importance=0.0, relevance=0.8, reasons=[])
        self.assertGreater(leaf.score, 0.0)

    def test_empty_candidate_list_returns_none(self):
        self.assertIsNone(select_next_probe([]))

    def test_relevance_higher_for_active_goal_and_recent_interaction(self):
        now = datetime.now(timezone.utc)
        r_goal_recent = default_relevance("c1", {"c1"}, now - timedelta(hours=1), now=now)
        r_no_goal_stale = default_relevance("c1", {"c2"}, now - timedelta(days=60), now=now)
        self.assertGreater(r_goal_recent, r_no_goal_stale)

    def test_relevance_bounded_0_1(self):
        now = datetime.now(timezone.utc)
        r = default_relevance("c1", {"c1"}, now, now=now)
        self.assertLessEqual(r, 1.0)
        self.assertGreaterEqual(r, 0.0)


if __name__ == "__main__":
    unittest.main()
