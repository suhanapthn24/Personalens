import unittest

from app.recommendation.recommendation_engine import (
    RecommendationInput,
    compute_recommendations,
)


class TestRecommendationEngine(unittest.TestCase):
    def test_low_mastery_high_importance_ranks_above_high_mastery_low_importance(self):
        weak_important = RecommendationInput(
            concept_id="bayes_theorem", mastery=0.3, confidence=0.7,
            uncertainty=0.6, importance=0.9, evidence_quality=0.5,
        )
        strong_unimportant = RecommendationInput(
            concept_id="svm", mastery=0.95, confidence=0.9,
            uncertainty=0.1, importance=0.1, evidence_quality=0.9,
        )
        ranked = compute_recommendations([weak_important, strong_unimportant])
        self.assertEqual(ranked[0].concept_id, "bayes_theorem")

    def test_priority_and_risk_bounded_0_1(self):
        item = RecommendationInput(
            concept_id="c1", mastery=0.0, confidence=1.0, uncertainty=1.0,
            importance=1.0, evidence_quality=0.0,
        )
        rec = compute_recommendations([item])[0]
        self.assertLessEqual(rec.priority, 1.0)
        self.assertGreaterEqual(rec.priority, 0.0)
        self.assertLessEqual(rec.predicted_risk, 1.0)

    def test_top_k_limits_results(self):
        items = [
            RecommendationInput(concept_id=f"c{i}", mastery=0.5, confidence=0.5,
                                 uncertainty=0.5, importance=0.5, evidence_quality=0.5)
            for i in range(10)
        ]
        ranked = compute_recommendations(items, top_k=3)
        self.assertEqual(len(ranked), 3)

    def test_high_confidence_low_mastery_still_flagged_as_risk_reason(self):
        item = RecommendationInput(
            concept_id="naive_bayes", mastery=0.3, confidence=0.9,
            uncertainty=0.2, importance=0.3, evidence_quality=0.9,
        )
        rec = compute_recommendations([item])[0]
        self.assertIn("current mastery estimate is low", rec.reasons)

    def test_recommendations_recompute_after_state_change(self):
        """
        Demonstrates the required 'new evidence -> changed recommendation'
        behaviour at the recommendation-engine level: raising mastery and
        lowering uncertainty for a concept must lower its priority.
        """
        before = RecommendationInput(
            concept_id="bayes_theorem", mastery=0.55, confidence=0.3,
            uncertainty=0.8, importance=0.8, evidence_quality=0.3,
        )
        after = RecommendationInput(
            concept_id="bayes_theorem", mastery=0.72, confidence=0.75,
            uncertainty=0.25, importance=0.8, evidence_quality=0.8,
        )
        rec_before = compute_recommendations([before])[0]
        rec_after = compute_recommendations([after])[0]
        self.assertGreater(rec_before.priority, rec_after.priority)


if __name__ == "__main__":
    unittest.main()
