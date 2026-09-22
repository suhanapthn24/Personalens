import unittest
from datetime import datetime, timedelta, timezone

from app.ml.learner_model import (
    EvidenceEvent,
    EvidenceType,
    LearnerConceptState,
    PRIOR_ALPHA,
    PRIOR_BETA,
)


class TestLearnerModel(unittest.TestCase):
    def test_prior_is_uniform(self):
        state = LearnerConceptState(user_id="u1", concept_id="bayes_theorem")
        self.assertEqual(state.alpha, PRIOR_ALPHA)
        self.assertEqual(state.beta, PRIOR_BETA)
        self.assertAlmostEqual(state.mastery, 0.5)

    def test_correct_evidence_increases_alpha_and_mastery(self):
        state = LearnerConceptState(user_id="u1", concept_id="bayes_theorem")
        before_mastery = state.mastery
        state.apply_evidence(
            EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True)
        )
        self.assertGreater(state.alpha, PRIOR_ALPHA)
        self.assertEqual(state.beta, PRIOR_BETA)
        self.assertGreater(state.mastery, before_mastery)

    def test_incorrect_evidence_increases_beta_and_lowers_mastery(self):
        state = LearnerConceptState(user_id="u1", concept_id="bayes_theorem")
        before_mastery = state.mastery
        state.apply_evidence(
            EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=False)
        )
        self.assertGreater(state.beta, PRIOR_BETA)
        self.assertEqual(state.alpha, PRIOR_ALPHA)
        self.assertLess(state.mastery, before_mastery)

    def test_performance_evidence_weighted_more_than_behaviour(self):
        """Same 'correct' signal, different evidence type, must move mastery by different amounts."""
        state_perf = LearnerConceptState(user_id="u1", concept_id="c1")
        state_perf.apply_evidence(EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True))

        state_behav = LearnerConceptState(user_id="u1", concept_id="c1")
        state_behav.apply_evidence(EvidenceEvent(evidence_type=EvidenceType.BEHAVIOUR, correct=True))

        self.assertGreater(state_perf.mastery, state_behav.mastery)

    def test_exposure_only_evidence_does_not_move_mean_much(self):
        state = LearnerConceptState(user_id="u1", concept_id="c1")
        before = state.mastery
        state.apply_evidence(
            EvidenceEvent(evidence_type=EvidenceType.BEHAVIOUR, correct=None, magnitude=1.0)
        )
        # exposure-only evidence adds equally to alpha and beta -> mean unchanged
        self.assertAlmostEqual(state.mastery, before, places=6)
        # but effective evidence count (concentration) must have grown
        self.assertGreater(state.effective_evidence_count, 0)

    def test_variance_shrinks_as_evidence_accumulates(self):
        state = LearnerConceptState(user_id="u1", concept_id="c1")
        var0 = state.mastery_variance
        for _ in range(10):
            state.apply_evidence(EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True))
        var1 = state.mastery_variance
        self.assertLess(var1, var0)

    def test_last_validated_only_updates_on_performance_evidence(self):
        state = LearnerConceptState(user_id="u1", concept_id="c1")
        self.assertIsNone(state.last_validated_at)
        state.apply_evidence(EvidenceEvent(evidence_type=EvidenceType.BEHAVIOUR, correct=None))
        self.assertIsNone(state.last_validated_at)
        ts = datetime.now(timezone.utc)
        state.apply_evidence(EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True, timestamp=ts))
        self.assertEqual(state.last_validated_at, ts)

    def test_high_mastery_low_confidence_scenario_from_spec(self):
        """
        Reproduce the exact motivating example from the docs: a learner who
        engages heavily (behaviour) with Bayes Theorem but has almost no
        performance evidence should show moderate/high mastery with high
        variance (i.e. low confidence), not a confidently high mastery.
        """
        state = LearnerConceptState(user_id="u1", concept_id="bayes_theorem")
        for _ in range(6):
            state.apply_evidence(
                EvidenceEvent(evidence_type=EvidenceType.BEHAVIOUR, correct=None, magnitude=1.0)
            )
        state.apply_evidence(
            EvidenceEvent(evidence_type=EvidenceType.SELF_REPORT, correct=True, magnitude=0.9)
        )
        # No PERFORMANCE evidence at all.
        self.assertIsNone(state.last_validated_at)
        self.assertGreater(state.mastery, 0.5)  # nudged up by self-report
        # variance should still be substantial relative to a well-evidenced concept
        self.assertGreater(state.mastery_variance, 0.03)


if __name__ == "__main__":
    unittest.main()
