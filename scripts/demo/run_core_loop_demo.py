#!/usr/bin/env python3
"""
End-to-end demonstration of the PersonaLens core loop, using the ACTUAL
learner model / uncertainty engine / probe engine / graph algorithms /
recommendation engine (no mocks, no hard-coded output) -- this is the
scenario described in the Blueprint's "Example End-to-End User Flow" and
the Implementation Plan's Section 38.

Run with:  python3 scripts/demo/run_core_loop_demo.py
(from the backend/ directory, or with backend/ on PYTHONPATH)

It does NOT require FastAPI, PostgreSQL, Neo4j, or an LLM API key -- it
exercises only the deterministic/probabilistic core, which is the part of
the system the spec insists must never be delegated to the LLM.
"""
import sys
import os
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

from app.ml.learner_model import EvidenceEvent, EvidenceType, LearnerConceptState  # noqa: E402
from app.ml.uncertainty import compute_uncertainty, confidence_from_uncertainty  # noqa: E402
from app.graph.graph_algorithms import ConceptGraph, graph_importance, propagate_evidence_effect  # noqa: E402
from app.probing.probe_engine import ProbeCandidate, default_relevance, select_next_probe  # noqa: E402
from app.recommendation.recommendation_engine import RecommendationInput, compute_recommendations  # noqa: E402


def line(title: str = "") -> None:
    print("\n" + "=" * 78)
    if title:
        print(title)
        print("=" * 78)


def build_demo_graph() -> ConceptGraph:
    g = ConceptGraph()
    g.add_relation("probability", "PREREQUISITE_OF", "conditional_probability")
    g.add_relation("conditional_probability", "PREREQUISITE_OF", "bayes_theorem")
    g.add_relation("bayes_theorem", "PREREQUISITE_OF", "naive_bayes")
    g.add_relation("linear_regression", "RELATED_TO", "logistic_regression")
    g.add_concept("decision_trees")
    g.add_concept("svm")
    g.add_concept("neural_networks")
    return g


def print_state(label: str, state: LearnerConceptState, uncertainty_result) -> None:
    conf = confidence_from_uncertainty(uncertainty_result.uncertainty)
    print(f"[{label}] {state.concept_id}")
    print(f"    mastery     = {state.mastery:.3f}")
    print(f"    confidence  = {conf:.3f}")
    print(f"    uncertainty = {uncertainty_result.uncertainty:.3f}  reasons={uncertainty_result.reasons}")
    print(f"    evidence_count={state.evidence_count}  last_validated={state.last_validated_at}")


def main() -> None:
    now = datetime.now(timezone.utc)
    graph = build_demo_graph()

    line("STEP 1-7: Course uploaded, concepts extracted, graph + learner state initialised")
    concepts = ["probability", "conditional_probability", "bayes_theorem", "naive_bayes", "svm"]
    for c in concepts:
        print(f"  concept initialised: {c}  (graph_importance={graph_importance(graph, c):.3f})")

    states: dict[str, LearnerConceptState] = {c: LearnerConceptState(user_id="demo_user", concept_id=c) for c in concepts}

    line("STEP 8-9: Learner engages heavily with Bayes Theorem notes but has NOT taken a quiz on it")
    for _ in range(6):
        states["bayes_theorem"].apply_evidence(
            EvidenceEvent(evidence_type=EvidenceType.BEHAVIOUR, correct=None, timestamp=now)
        )
    states["bayes_theorem"].apply_evidence(
        EvidenceEvent(evidence_type=EvidenceType.SELF_REPORT, correct=True, magnitude=0.85, timestamp=now)
    )
    # A little real performance history on the prerequisite, so it isn't equally uncertain.
    for _ in range(5):
        states["conditional_probability"].apply_evidence(
            EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True, timestamp=now - timedelta(days=2))
        )
    for c in ("bayes_theorem", "conditional_probability"):
        ur = compute_uncertainty(states[c], graph_importance=graph_importance(graph, c), now=now)
        print_state("BEFORE PROBE", states[c], ur)

    line("STEP 10-12: Uncertainty engine + ProbeScore selects which concept to probe next")
    candidates = []
    for c, state in states.items():
        ur = compute_uncertainty(state, graph_importance=graph_importance(graph, c), now=now)
        importance = graph_importance(graph, c)
        relevance = default_relevance(c, active_goal_concepts={"bayes_theorem", "naive_bayes"}, last_interacted_at=now, now=now)
        candidates.append(ProbeCandidate(concept_id=c, uncertainty=ur.uncertainty, importance=importance, relevance=relevance, reasons=ur.reasons))
        print(f"  {c:28s} uncertainty={ur.uncertainty:.3f} importance={importance:.3f} relevance={relevance:.3f} probe_score={candidates[-1].score:.4f}")

    chosen = select_next_probe(candidates)
    print(f"\n  >>> SELECTED FOR ACTIVE PROBING: {chosen.concept_id}  (probe_score={chosen.score:.4f})")
    assert chosen.concept_id == "bayes_theorem", "Expected Bayes Theorem to be selected, per the spec's motivating example"

    line("STEP 13-14: Diagnostic question presented and answered (learner gets it WRONG this time)")
    print('  Q: "According to Bayes\' Theorem, P(A|B) is proportional to which product?"')
    print("  Learner answers incorrectly.")

    line("STEP 15-18: Answer evaluated deterministically, Beta state updated, confidence/uncertainty recomputed")
    before_ur = compute_uncertainty(states["bayes_theorem"], graph_importance=graph_importance(graph, "bayes_theorem"), now=now)
    before_mastery, before_conf = states["bayes_theorem"].mastery, confidence_from_uncertainty(before_ur.uncertainty)

    states["bayes_theorem"].apply_evidence(
        EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=False, timestamp=now, source_id="probe_001")
    )

    after_ur = compute_uncertainty(states["bayes_theorem"], graph_importance=graph_importance(graph, "bayes_theorem"), now=now)
    after_mastery, after_conf = states["bayes_theorem"].mastery, confidence_from_uncertainty(after_ur.uncertainty)

    print(f"  BEFORE: mastery={before_mastery:.3f}  confidence={before_conf:.3f}  uncertainty={before_ur.uncertainty:.3f}")
    print(f"  AFTER:  mastery={after_mastery:.3f}  confidence={after_conf:.3f}  uncertainty={after_ur.uncertainty:.3f}")
    assert after_mastery < before_mastery, "Wrong answer must decrease mastery"
    assert after_conf > before_conf, "Direct performance evidence must increase confidence, even though the answer was wrong"
    print("  CONFIRMED: mastery dropped AND confidence rose (we now have direct, if unfavourable, evidence).")

    line("STEP 19: Graph propagation -- downstream concept (Naive Bayes) is weakly affected")
    effects = propagate_evidence_effect(graph, "bayes_theorem", max_hops=2)
    for e in effects:
        print(f"  propagated effect -> {e.concept_id}  via {e.relation_path}  weight={e.decay_applied:.3f}")

    line("STEP 20-21: Recommendation engine recomputes priorities using the UPDATED state")
    rec_inputs = []
    for c, state in states.items():
        ur = compute_uncertainty(state, graph_importance=graph_importance(graph, c), now=now)
        rec_inputs.append(
            RecommendationInput(
                concept_id=c,
                mastery=state.mastery,
                confidence=confidence_from_uncertainty(ur.uncertainty),
                uncertainty=ur.uncertainty,
                importance=graph_importance(graph, c),
                evidence_quality=1.0 - ur.components["quality"],
            )
        )
    recommendations = compute_recommendations(rec_inputs, top_k=3)
    for r in recommendations:
        print(f"  #{recommendations.index(r)+1}  {r.action:35s} priority={r.priority:.3f}  risk={r.predicted_risk:.3f}  reasons={r.reasons}")

    line("STEP 22: Evidence-grounded explanation (what the explainability layer would render)")
    top = recommendations[0]
    print(f'  "{top.action} was prioritised because: ' + "; ".join(top.reasons) + '."')
    print(f"  Supporting evidence trace: probe_001 (incorrect), self_report x1, behaviour x6, "
          f"graph path bayes_theorem -PREREQUISITE_OF-> naive_bayes")

    line("DEMO COMPLETE -- full Observe -> Model -> Quantify Uncertainty -> Probe -> Self-Correct -> "
         "Recommend -> Explain loop executed successfully on real engine code.")


if __name__ == "__main__":
    main()
