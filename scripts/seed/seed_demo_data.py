#!/usr/bin/env python3
"""
Seed realistic demo data for the Machine Learning course scenario described
in section 37 of the spec, using the REAL ingestion/embedding/graph/
learner-model code -- not hard-coded fixture JSON.

Usage (from repo root):
    python3 scripts/seed/seed_demo_data.py

This populates:
  - backend/data/faiss (or ./data/faiss) with real chunk embeddings from
    the bundled demo notes in data/demo/ml_notes.txt
  - an in-memory ConceptGraph + LearnerConceptState set matching the
    scenario ("Bayes Theorem: high engagement, low confidence")
  - prints a summary so you can see exactly what was created

When running against the full Docker stack, the backend API's InMemoryStore
is process-local (see app/repositories/in_memory_store.py); for a
persistent demo across backend restarts, extend this script to also write
through the SQLAlchemy session and Neo4jGraphService using the same
domain objects constructed here (the objects themselves are
storage-agnostic by design -- see docs/architecture.md).
"""
import os
import sys
from datetime import datetime, timedelta, timezone

sys.path.insert(0, os.path.join(os.path.dirname(__file__), "..", "..", "backend"))

from app.graph.graph_algorithms import ConceptGraph, graph_importance  # noqa: E402
from app.ingestion.chunking import chunk_text  # noqa: E402
from app.ml.learner_model import EvidenceEvent, EvidenceType, LearnerConceptState  # noqa: E402
from app.ml.uncertainty import compute_uncertainty  # noqa: E402
from app.retrieval.embeddings import EmbeddingService  # noqa: E402
from app.retrieval.vector_store import get_vector_store  # noqa: E402

DEMO_NOTES = """
Probability theory provides the mathematical foundation for machine learning.
Conditional Probability describes the probability of an event given that another
event has already occurred, and is written P(A|B).

Bayes Theorem relates the conditional probability P(A|B) to P(B|A), and is the
foundation for a family of classifiers. Bayes Theorem states that
P(A|B) = P(B|A) * P(A) / P(B).

The Naive Bayes classifier applies Bayes Theorem under a simplifying
independence assumption between features, making it fast and effective for
text classification tasks such as spam filtering.

Linear Regression models a continuous target variable as a linear combination
of input features, minimising squared error.

Logistic Regression extends linear modelling to binary classification by
applying a sigmoid function to produce probabilities.

Decision Trees split the feature space recursively based on information gain
or Gini impurity, producing an interpretable model.

Support Vector Machines (SVM) find the maximum-margin hyperplane that
separates classes, and can use kernel functions for non-linear boundaries.

Neural Networks compose layers of weighted, non-linear transformations and
are trained via backpropagation and gradient descent.
"""


def build_course_graph() -> ConceptGraph:
    g = ConceptGraph()
    g.add_relation("probability", "PREREQUISITE_OF", "conditional_probability")
    g.add_relation("conditional_probability", "PREREQUISITE_OF", "bayes_theorem")
    g.add_relation("bayes_theorem", "PREREQUISITE_OF", "naive_bayes")
    g.add_relation("linear_regression", "RELATED_TO", "logistic_regression")
    g.add_relation("decision_trees", "RELATED_TO", "svm")
    g.add_concept("neural_networks")
    return g


def main() -> None:
    print("=" * 70)
    print("PersonaLens demo data seeding")
    print("=" * 70)

    data_dir = os.path.join(os.path.dirname(__file__), "..", "..", "data")
    demo_dir = os.path.join(data_dir, "demo")
    os.makedirs(demo_dir, exist_ok=True)
    notes_path = os.path.join(demo_dir, "ml_notes.txt")
    with open(notes_path, "w") as f:
        f.write(DEMO_NOTES)
    print(f"[1/5] Wrote demo course notes -> {notes_path}")

    # --- Real ingestion: chunk + embed + index ---
    chunks = chunk_text(DEMO_NOTES, doc_id="ml_notes_v1", user_id="demo_user", source_type="txt")
    embedder = EmbeddingService(allow_fallback=True)  # set allow_fallback=False in production
    faiss_dir = os.path.join(data_dir, "faiss", "demo")
    store = get_vector_store(faiss_dir, dim=384)
    for c in chunks:
        store.add(c.chunk_id, embedder.encode(c.text), c.to_dict())
    store.persist()
    print(f"[2/5] Ingested {len(chunks)} chunks into vector store at {faiss_dir}")

    # --- Real graph construction ---
    graph = build_course_graph()
    print(f"[3/5] Built knowledge graph with {len(graph.nodes)} concepts")

    # --- Real learner-state initialisation matching the spec's motivating scenario ---
    now = datetime.now(timezone.utc)
    states: dict[str, LearnerConceptState] = {c: LearnerConceptState(user_id="demo_user", concept_id=c) for c in graph.nodes}

    # Bayes Theorem: heavy engagement, no performance evidence (the headline scenario)
    for _ in range(6):
        states["bayes_theorem"].apply_evidence(EvidenceEvent(evidence_type=EvidenceType.BEHAVIOUR, correct=None, timestamp=now))
    states["bayes_theorem"].apply_evidence(EvidenceEvent(evidence_type=EvidenceType.SELF_REPORT, correct=True, magnitude=0.85, timestamp=now))

    # Conditional Probability: solid recent performance evidence
    for _ in range(5):
        states["conditional_probability"].apply_evidence(
            EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True, timestamp=now - timedelta(days=1))
        )

    # Linear Regression: well-evidenced and strong
    for _ in range(8):
        states["linear_regression"].apply_evidence(EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True, timestamp=now))

    # SVM: stale evidence (30 days old)
    for _ in range(4):
        states["svm"].apply_evidence(EvidenceEvent(evidence_type=EvidenceType.PERFORMANCE, correct=True, timestamp=now - timedelta(days=30)))

    print("[4/5] Initialised learner state for demo_user across all concepts")

    print("[5/5] Summary (mastery / confidence / uncertainty / reasons):")
    print("-" * 70)
    for concept_id, state in sorted(states.items()):
        importance = graph_importance(graph, concept_id)
        ur = compute_uncertainty(state, graph_importance=importance, now=now)
        conf = 1.0 - ur.uncertainty
        print(f"  {concept_id:26s} mastery={state.mastery:.2f}  confidence={conf:.2f}  "
              f"uncertainty={ur.uncertainty:.2f}  reasons={ur.reasons}")
    print("-" * 70)
    print("Seeding complete. Run scripts/demo/run_core_loop_demo.py to see the full")
    print("Observe -> Model -> Uncertainty -> Probe -> Self-Correct -> Recommend loop.")


if __name__ == "__main__":
    main()
