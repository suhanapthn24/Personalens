import unittest

from app.llm.mock_provider import MockLLMProvider
from app.services.probe_generation_service import GeneratedProbe, evaluate_response
from app.services.explainability_service import build_evidence_trace, explain
from app.services.chat_service import ChatContext, answer_chat


class TestProbeEvaluation(unittest.TestCase):
    def test_multiple_choice_exact_match_required(self):
        probe = GeneratedProbe(
            concept_id="bayes_theorem", question="Q?", options=["A", "B", "C"],
            answer_key="B", difficulty=0.5, source_chunk_ids=["c1"],
        )
        self.assertTrue(evaluate_response(probe, "B"))
        self.assertTrue(evaluate_response(probe, " b "))
        self.assertFalse(evaluate_response(probe, "A"))

    def test_short_answer_containment(self):
        probe = GeneratedProbe(
            concept_id="bayes_theorem", question="Q?", options=None,
            answer_key="posterior", difficulty=0.5, source_chunk_ids=["c1"],
        )
        self.assertTrue(evaluate_response(probe, "It is called the posterior probability"))
        self.assertFalse(evaluate_response(probe, "prior probability"))


class TestExplainability(unittest.TestCase):
    def test_explanation_uses_mock_llm_and_is_nonempty(self):
        trace = build_evidence_trace(
            concept_id="bayes_theorem",
            reasons=["sparse", "stale"],
            evidence_summary=["6 behaviour events", "0 performance events"],
            graph_paths=["bayes_theorem -PREREQUISITE_OF-> naive_bayes"],
        )
        text = explain(trace, MockLLMProvider())
        self.assertTrue(len(text) > 0)


class TestChatGrounding(unittest.TestCase):
    def test_chat_context_includes_learner_state_and_recommendations(self):
        ctx = ChatContext(
            learner_states=[{"concept_id": "bayes_theorem", "mastery": 0.55, "confidence": 0.3,
                              "uncertainty": 0.7, "reasons": ["sparse"]}],
            recommendations=[{"action": "Diagnostic review: bayes_theorem", "priority": 0.8,
                               "reasons": ["uncertainty is high"]}],
            retrieved_chunks=[{"doc_id": "doc1", "text": "Bayes theorem content..."}],
        )
        block = ctx.to_prompt_block()
        self.assertIn("bayes_theorem", block)
        self.assertIn("Diagnostic review", block)

    def test_answer_chat_returns_text(self):
        ctx = ChatContext(learner_states=[], recommendations=[], retrieved_chunks=[])
        response = answer_chat("What should I study today?", ctx, MockLLMProvider())
        self.assertTrue(len(response) > 0)


if __name__ == "__main__":
    unittest.main()
