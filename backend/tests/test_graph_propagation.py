import unittest

from app.graph.graph_algorithms import (
    ConceptGraph,
    graph_importance,
    propagate_evidence_effect,
)


def build_ml_demo_graph() -> ConceptGraph:
    """
    Conditional Probability -> Bayes Theorem -> Naive Bayes
                                              -> (unrelated) SVM
    """
    g = ConceptGraph()
    g.add_relation("conditional_probability", "PREREQUISITE_OF", "bayes_theorem")
    g.add_relation("bayes_theorem", "PREREQUISITE_OF", "naive_bayes")
    g.add_concept("svm")
    g.add_concept("neural_networks")
    g.add_relation("linear_regression", "PREREQUISITE_OF", "logistic_regression")
    return g


class TestGraphImportance(unittest.TestCase):
    def test_prerequisite_with_downstream_dependents_more_important_than_leaf(self):
        g = build_ml_demo_graph()
        importance_bayes = graph_importance(g, "bayes_theorem")
        importance_svm = graph_importance(g, "svm")
        self.assertGreater(importance_bayes, importance_svm)

    def test_importance_in_bounds(self):
        g = build_ml_demo_graph()
        for node in g.nodes:
            score = graph_importance(g, node)
            self.assertGreaterEqual(score, 0.0)
            self.assertLessEqual(score, 1.0)

    def test_unknown_concept_has_zero_importance(self):
        g = build_ml_demo_graph()
        self.assertEqual(graph_importance(g, "does_not_exist"), 0.0)


class TestGraphPropagation(unittest.TestCase):
    def test_propagation_reaches_direct_downstream_concept(self):
        g = build_ml_demo_graph()
        effects = propagate_evidence_effect(g, "bayes_theorem", max_hops=2)
        touched = {e.concept_id for e in effects}
        self.assertIn("naive_bayes", touched)

    def test_propagation_does_not_touch_unrelated_concepts(self):
        g = build_ml_demo_graph()
        effects = propagate_evidence_effect(g, "bayes_theorem", max_hops=2)
        touched = {e.concept_id for e in effects}
        self.assertNotIn("svm", touched)
        self.assertNotIn("logistic_regression", touched)

    def test_propagation_decays_with_distance(self):
        g = ConceptGraph()
        g.add_relation("a", "PREREQUISITE_OF", "b")
        g.add_relation("b", "PREREQUISITE_OF", "c")
        effects = propagate_evidence_effect(g, "a", max_hops=2, decay_per_hop=0.5)
        by_id = {e.concept_id: e.decay_applied for e in effects}
        self.assertAlmostEqual(by_id["b"], 0.5)
        self.assertAlmostEqual(by_id["c"], 0.25)
        self.assertGreater(by_id["b"], by_id["c"])

    def test_propagation_respects_max_hops(self):
        g = ConceptGraph()
        g.add_relation("a", "PREREQUISITE_OF", "b")
        g.add_relation("b", "PREREQUISITE_OF", "c")
        g.add_relation("c", "PREREQUISITE_OF", "d")
        effects = propagate_evidence_effect(g, "a", max_hops=1)
        touched = {e.concept_id for e in effects}
        self.assertEqual(touched, {"b"})

    def test_propagation_from_isolated_concept_is_empty(self):
        g = build_ml_demo_graph()
        effects = propagate_evidence_effect(g, "svm", max_hops=2)
        self.assertEqual(effects, [])


if __name__ == "__main__":
    unittest.main()
