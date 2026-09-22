# PersonaLens — Architecture

## Data flow

```mermaid
flowchart TD
    A[User Learning Data: PDFs, notes, slides, quizzes] --> B[Document Processing<br/>clean, chunk, provenance]
    B --> C[Embeddings<br/>sentence-transformers]
    B --> D[Concept Extraction<br/>LLM-assisted, validated]
    C --> E[Vector Memory<br/>FAISS]
    D --> F[Knowledge Graph<br/>Neo4j]
    E --> G[Hybrid Retrieval]
    F --> G
    G --> H[Learner State Model<br/>Beta-Bernoulli mastery]
    H --> I[Uncertainty Engine]
    I --> J[Active Probe Engine<br/>ProbeScore]
    I --> K[Recommendation Engine]
    F --> K
    J --> L[Diagnostic Question<br/>LLM-worded, deterministically graded]
    L -->|new evidence| H
    K --> M[Explainability Layer]
    H --> M
    F --> M
    M --> N[PersonaLens Interface<br/>Dashboard, Graph, Chat, Probe UI]
    N -->|feedback| H
```

## Layer responsibilities

| Layer | Owns | Lives in |
|---|---|---|
| Document processing | Text/metadata extraction, chunking, provenance | `backend/app/ingestion/` |
| Vector memory | Semantic similarity search over chunks | `backend/app/retrieval/` |
| Knowledge graph | Concept structure, prerequisite reasoning | `backend/app/graph/` |
| Learner model | Per-concept mastery as a Beta distribution | `backend/app/ml/learner_model.py` |
| Uncertainty engine | Combines 5 signals into one score + reason codes | `backend/app/ml/uncertainty.py` |
| Active probe engine | Deterministic ProbeScore ranking | `backend/app/probing/` |
| Recommendation engine | Deterministic priority ranking | `backend/app/recommendation/` |
| Explainability | Evidence trace → LLM-phrased explanation | `backend/app/services/explainability_service.py` |
| Chat | Structured context → LLM-phrased answer | `backend/app/services/chat_service.py` |
| LLM abstraction | Vendor-agnostic provider interface | `backend/app/llm/` |
| API | FastAPI routes, one per spec section 30 | `backend/app/api/routes/` |
| Frontend | Next.js pages consuming the API | `frontend/app/` |

## Why the LLM boundary matters

Every module under `app/ml`, `app/graph`, `app/probing`, and
`app/recommendation` has **zero import of `app/llm`**. This is enforced by
directory convention, not just documentation: you can grep for it —

```bash
grep -rl "from app.llm" backend/app/ml backend/app/graph backend/app/probing backend/app/recommendation
# (no output — confirms the LLM never enters the deterministic/probabilistic core)
```

The LLM only appears in `app/ingestion/concept_extraction.py` (extraction,
validated afterwards), `app/services/probe_generation_service.py`
(question *wording*, never concept *selection*), `app/services/
explainability_service.py` and `app/services/chat_service.py` (phrasing
structured facts, never inventing them).

## Storage split: PostgreSQL vs. Neo4j vs. FAISS

- **PostgreSQL** owns frequently-changing, transactional, relationally-queried
  data: users, learner state, evidence events, assessment items/responses,
  recommendations, experiments, feedback.
- **Neo4j** owns graph *structure*: which concepts exist and how they relate
  (PREREQUISITE_OF, RELATED_TO, DEPENDS_ON, etc). It answers structural
  questions (importance, propagation, neighbourhoods) that would be slow
  and awkward as SQL joins.
- **FAISS** owns semantic similarity over document chunks, for retrieval —
  it is not used for anything a relational or graph query could answer, so
  it doesn't duplicate the other two stores.

## What was verified in the authoring environment vs. what runs only on your machine

See the top-level `README.md`, section "What was and wasn't verified in
this environment" for a precise, honest breakdown. In short: the
deterministic/probabilistic core (`app/ml`, `app/graph`, `app/probing`,
`app/recommendation`), ingestion, retrieval, and services were executed
with 61 passing automated tests plus two standalone end-to-end demo
scripts, all in this repository. FastAPI/SQLAlchemy/Neo4j-driver/Next.js
code is complete and syntax-checked but requires your machine's network
access to install dependencies and run for the first time.
