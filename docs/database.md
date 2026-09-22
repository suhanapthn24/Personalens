# PersonaLens — Database Design

## PostgreSQL (relational, transactional state)

See `database/init/001_init_schema.sql` for the exact DDL and
`backend/app/models/orm.py` for the matching SQLAlchemy models (kept in
sync by hand for the MVP — see `database/migrations/README.md`).

| Table | Purpose | Key relationships |
|---|---|---|
| `users` | Learner accounts | — |
| `courses` | A course/subject a user is enrolled in | `user_id → users` |
| `concepts` | Canonical concept names per course | `course_id → courses` |
| `documents` | Uploaded files + processing status | `course_id`, `user_id` |
| `chunks` | Processed text chunks, linked to FAISS via `vector_store_id` | `document_id → documents` |
| `learner_concept_state` | Persisted Beta-Bernoulli state (alpha, beta, mastery, uncertainty) | `user_id`, `concept_id` (unique together) |
| `evidence_events` | Append-only evidence log | `user_id`, `concept_id` |
| `assessment_items` | Versioned, stored diagnostic questions | `concept_id` |
| `assessment_responses` | Learner answers + correctness | `item_id → assessment_items` |
| `recommendations` | Snapshot of computed recommendations | `user_id`, `concept_id` |
| `experiments` | RQ1–RQ4 evaluation logging | — |
| `feedback` | User ratings on recommendations/explanations/probes | `user_id` |

Constraints worth noting: `uq_concept_per_course` prevents duplicate
concept names within a course after normalisation; `uq_learner_concept`
enforces exactly one state row per (user, concept) pair, matching the
in-memory `LearnerConceptState` invariant.

## Neo4j (graph structure)

Node labels: `Concept`, `Resource`, `AssessmentItem`, `EvidenceEvent`,
`LearningGoal`. Relationship types: `PREREQUISITE_OF`, `RELATED_TO`,
`COVERED_BY`, `EVIDENCE_FOR`, `TESTS`, `DEPENDS_ON`, `RECOMMENDED_BEFORE`.
Constraints/indexes are created by `neo4j/init/constraints.cypher`
(applied automatically by the seed script). Only `PREREQUISITE_OF` and
`DEPENDS_ON` participate in importance/propagation calculations
(`app/graph/graph_algorithms.py`); `RELATED_TO` is associative and used
only for neighbourhood display in the UI.

## FAISS (vector memory)

Persisted under `FAISS_DATA_DIR` (default `./data/faiss`) as
`index.faiss` + `metadata.json` (the latter maps FAISS row index back to
`chunk_id`, `doc_id`, `text`, `source_type`, `page_or_slide` — i.e.
provenance is never lost, satisfying spec section 8's "never return
anonymous embeddings"). `backend/app/retrieval/vector_store.py` also
ships a dependency-free `NumpyVectorStore` with an identical interface,
used automatically when the `faiss` package isn't installed, so retrieval
logic can be developed/tested without the compiled dependency.

## Why three stores instead of one

A single database could technically hold all of this, but:
- Learner state changes on every evidence event and needs ACID
  transactions and relational joins for the evaluation framework → Postgres.
- Prerequisite reasoning (importance, propagation, path queries) is a
  graph-traversal problem that Postgres recursive CTEs would express far
  more awkwardly than Cypher → Neo4j.
- Semantic similarity search over embeddings needs approximate
  nearest-neighbour indexing that neither of the above provides → FAISS.

This is explained further in `docs/architecture.md`.
