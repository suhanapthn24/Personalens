import unittest
from datetime import datetime, timedelta, timezone

from app.ml.learner_model import EvidenceEvent, EvidenceType, LearnerConceptState
from app.ml.uncertainty import compute_uncertainty, confidence_from_uncertainty


class TestUncertaintyEngine(unittest.TestCase):
    def test_brand_new_concept_is_maximally_uncertain_and_sparse(self):
        state = LearnerConceptState(user_id="u1", concept_id="cnn")
        result = compute_uncertainty(state)
        self.assertGreater(result.uncertainty, 0.8)
        self.assertIn("sparse", result.reasons)

    def test_well_evidenced_recent_performance_is_low_uncertainty(self):
        state = LearnerConceptState(user_id="u1", concept_id="linear_regression")
        now = datetime.now(timezone.utc)
        for _ in range(8):
            state.apply_evidence(
                EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True, timestamp=now)
            )
        result = compute_uncertainty(state, now=now)
        self.assertLess(result.uncertainty, 0.35)
        self.assertNotIn("sparse", result.reasons)
        self.assertNotIn("stale", result.reasons)

    def test_stale_evidence_flagged(self):
        state = LearnerConceptState(user_id="u1", concept_id="naive_bayes")
        old_ts = datetime.now(timezone.utc) - timedelta(days=60)
        for _ in range(8):
            state.apply_evidence(
                EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True, timestamp=old_ts)
            )
        result = compute_uncertainty(state, now=datetime.now(timezone.utc), half_life_days=14)
        self.assertIn("stale", result.reasons)

    def test_low_quality_evidence_flagged_when_only_behaviour(self):
        state = LearnerConceptState(user_id="u1", concept_id="svm")
        for _ in range(10):
            state.apply_evidence(EvidenceEvent(evidence_type=EvidenceType.BEHAVIOUR, correct=None))
        result = compute_uncertainty(state)
        self.assertIn("low_quality", result.reasons)

    def test_conflicting_evidence_flagged(self):
        state = LearnerConceptState(user_id="u1", concept_id="bayes_theorem")
        now = datetime.now(timezone.utc)
        # Learner claims high confidence...
        for _ in range(4):
            state.apply_evidence(
                EvidenceEvent(evidence_type=EvidenceType.SELF_REPORT, correct=True, magnitude=1.0, timestamp=now)
            )
        # ...but performs poorly on diagnostics.
        for _ in range(4):
            state.apply_evidence(
                EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=False, timestamp=now)
            )
        result = compute_uncertainty(state, now=now)
        self.assertIn("conflicting", result.reasons)

    def test_confidence_is_complement_of_uncertainty(self):
        self.assertAlmostEqual(confidence_from_uncertainty(0.3), 0.7)
        self.assertAlmostEqual(confidence_from_uncertainty(1.5), 0.0)
        self.assertAlmostEqual(confidence_from_uncertainty(-0.5), 1.0)

    def test_recency_uncertainty_zero_immediately_after_validation(self):
        state = LearnerConceptState(user_id="u1", concept_id="c1")
        now = datetime.now(timezone.utc)
        for _ in range(6):
            state.apply_evidence(EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True, timestamp=now))
        result = compute_uncertainty(state, now=now)
        self.assertLess(result.components["recency"], 0.05)


if __name__ == "__main__":
    unittest.main()
