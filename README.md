# PersonaLens

**An Uncertainty-Aware, Self-Correcting Personal Learning Digital Twin**

> Observe → Model → Quantify Uncertainty → Probe → Self-Correct → Recommend → Explain → Learn

## ⚠️ Read this first: what was and wasn't verified in this environment

This project was built in a sandboxed environment with **no network access**
and only `numpy`, `pandas`, `scipy`, `scikit-learn`, `python-docx`,
`python-pptx` pre-installed. `pip install fastapi` and `npm install` both
failed there (no network). Rather than fabricate test results for code
that never ran — which the project's own spec explicitly forbids — here is
an exact accounting:

**✅ Executed and verified here, for real, with real output you can reproduce:**
- The entire probabilistic/deterministic core: Beta-Bernoulli mastery model,
  uncertainty engine, ProbeScore active-probing engine, graph
  importance/propagation, recommendation ranking — **61 automated unit
  tests, all passing** (`cd backend && python3 -m unittest discover -s tests -v`).
- Document ingestion (PDF/PPTX/DOCX/TXT extraction + chunking + concept
  extraction) tested against real generated `.docx`/`.pptx` files, including
  error paths (empty file, unsupported type, missing file).
- Vector retrieval, tested with a real (non-FAISS, numpy-based) similarity
  search and persistence round-trip.
- The LLM abstraction layer, tested with the offline mock provider.
- Two end-to-end scripts that run the **entire** Observe→Model→Uncertainty→
  Probe→Self-Correct→Recommend→Explain loop on real objects, no mocks:
  `scripts/demo/run_core_loop_demo.py` and `scripts/seed/seed_demo_data.py`.
- One real bug was found and fixed by this testing (an uncertainty
  normalisation constant) — see `docs/algorithms.md` §3 for the corrected math.

**📝 Written as complete, real code, syntax-verified (`python3 -m py_compile`),
but NOT executed here** (requires `pip install -r requirements.txt` /
`npm install`, both of which need network access you have and this sandbox
didn't): the FastAPI application and all its routes, SQLAlchemy models, the
Neo4j adapter, and the entire Next.js frontend.

**Your first step after cloning should be running the commands in "How to
run" below, and then working through `docs/testing.md`'s integration
checklist** — that is the validation this environment couldn't do for you.
This is a strength, not just a caveat: every algorithmic claim the project
makes (the calibration math, the propagation logic, the ProbeScore ranking)
has already been machine-checked, so what's left to verify on your machine
is wiring, not correctness of the core ideas.

---

## 1. Project overview

PersonaLens is a personal learning digital twin that does more than
remember what a learner has studied. For every concept, it maintains an
explicit **probabilistic** estimate of mastery *and*, separately, its own
**confidence** in that estimate. When confidence is low, it doesn't guess —
it actively selects and asks a diagnostic question, observes the answer,
and updates itself. This is what makes it self-correcting rather than a
better-memory chatbot.

## 2. Research motivation

A learner who repeatedly opens a topic's notes and says "I know this" can
look identical, on the surface, to one who has genuinely mastered it.
Passive personalisation systems conflate these. PersonaLens keeps them
separate (mastery vs. confidence), quantifies *why* it's uncertain (sparse /
stale / low-quality / conflicting evidence), and closes the loop by
choosing its own next diagnostic action.

## 3. Key contribution

Explicit learner-state modelling + calibrated uncertainty + active evidence
acquisition + graph-grounded self-correction + evidence-grounded
explanations, with the LLM strictly confined to extraction, question
wording, and natural-language phrasing — never to mastery, confidence,
uncertainty, graph traversal, or evaluation metrics (see
`docs/architecture.md`, "Why the LLM boundary matters", which you can
verify yourself with one `grep` command).

## 4. Architecture

See `docs/architecture.md` for the full diagram and layer breakdown.

## 5. Technology stack

| Layer | Technology |
|---|---|
| Frontend | Next.js 14, React 18, TypeScript, Tailwind CSS, React Flow |
| Backend API | FastAPI, Pydantic |
| Relational DB | PostgreSQL 16 |
| Graph DB | Neo4j 5 (Community) |
| Vector memory | FAISS (numpy-based fallback included) |
| Embeddings | sentence-transformers / all-MiniLM-L6-v2 |
| ML | NumPy, SciPy, scikit-learn |
| Document parsing | PyMuPDF, python-docx, python-pptx |
| LLM | Pluggable via `LLM_PROVIDER` — mock (offline) or OpenAI-compatible |
| Containerisation | Docker Compose |

## 6. Folder structure

```
personalens/
├── backend/            FastAPI app, ML core, tests
├── frontend/            Next.js app
├── database/             Postgres init SQL + migrations notes
├── neo4j/                  Constraints + seed Cypher
├── data/                     uploads / processed / faiss / demo (gitignored contents)
├── scripts/                    demo/, seed/, evaluation/
├── evaluation/                   metrics/, baselines/, experiments/, results/
├── docs/                          architecture, algorithms, api, database, testing
├── docker-compose.yml
├── .env.example
└── Makefile
```

## 7. Prerequisites

- Docker + Docker Compose (for the full stack)
- Python 3.11+ (for running the backend/tests directly)
- Node.js 20+ (for the frontend)
- An OpenAI-compatible API key (optional — `LLM_PROVIDER=mock` works with none)

## 8. Installation

```bash
git clone https://github.com/suhanapthn24/Personalens personalens
cd personalens
cp .env.example .env
```
Edit `.env` if you have a real LLM key; otherwise leave `LLM_PROVIDER=mock`.

## 9. Environment variables

See `.env.example` — every variable is documented inline. The important
ones: `DATABASE_URL`, `NEO4J_URI`/`NEO4J_USER`/`NEO4J_PASSWORD`,
`LLM_PROVIDER`/`LLM_API_KEY`/`LLM_MODEL`/`LLM_BASE_URL`,
`FAISS_DATA_DIR`, `NEXT_PUBLIC_API_BASE_URL`.

## 10. Database setup

Automatic: `database/init/001_init_schema.sql` is mounted into the Postgres
container and runs on first boot. No manual step required.

## 11. Neo4j setup

Automatic connection via Docker Compose. Constraints + demo graph are
applied by `scripts/seed/seed_demo_data.py` (extend it to also call
`Neo4jGraphService` for a live instance — see that file's docstring).

## 12. FAISS setup

No setup required — `FAISS_DATA_DIR` (default `./data/faiss`) is created
automatically on first write. Falls back to a dependency-free numpy store
if `faiss-cpu` isn't installed.

## 13. Backend setup (without Docker)

```bash
cd backend
python3 -m venv .venv 
source .venv/bin/activate
pip install -r requirements.txt
uvicorn app.main:app --reload --port 8000 --env-file .env
```
Expected output: `Uvicorn running on http://0.0.0.0:8000`. Verify with
`curl http://localhost:8000/health` → `{"status":"ok",...}`.

## 14. Frontend setup (without Docker)

```bash
cd frontend
npm install
npm run dev
```
Open **http://localhost:3000**. Expected: the Dashboard page loads (it will
show "No concepts yet" until you've seeded/uploaded data).

## 15. Running the project (full stack, recommended)

```bash
docker compose up -d --build
```
This starts Postgres, Neo4j, the backend (port 8000), and the frontend
(port 3000). Check status with `docker compose ps` — all four services
should show `healthy` or `running`. View logs with `docker compose logs -f`.

Stop with `docker compose down`. Stop **and wipe all data** with
`docker compose down -v` (or `make reset`).

## 16. Seeding demo data

```bash
python3 scripts/seed/seed_demo_data.py
```
This ingests a bundled Machine Learning notes file through the real
pipeline and prints a full mastery/confidence/uncertainty table — this
alone proves the core loop without needing the API server running. To see
it wired end-to-end including graph propagation and recommendations, run:
```bash
python3 scripts/demo/run_core_loop_demo.py
```

## 17. Running tests

```bash
cd backend
python3 -m unittest discover -s tests -v      # 61 tests, no setup required
# once requirements.txt is installed:
pytest --cov=app tests/
```
```bash
cd evaluation
python3 -m unittest experiments/test_calibration_metrics.py -v
```
```bash
cd frontend
npm run typecheck && npm run lint && npm run build
```
See `docs/testing.md` for the full manual integration checklist.

## 18. API documentation

Full reference with `curl` examples: `docs/api.md`. Interactive Swagger UI
at `http://localhost:8000/docs` once the backend is running.

## 19. Demo walkthrough (for your capstone presentation)

1. `docker compose up -d --build`, then `python3 scripts/seed/seed_demo_data.py`.
2. Open the **Dashboard** — point out that Bayes Theorem shows moderate
   mastery but *low confidence*, while Linear Regression shows both high.
3. Open the **Knowledge Graph** — click Bayes Theorem, show its
   prerequisite (Conditional Probability) and dependent (Naive Bayes).
4. Open **Active Probe** — click "Get next diagnostic question". Explain
   that ProbeScore picked this concept deterministically. Answer the
   question. Point out the **before/after** mastery/confidence/uncertainty
   bars, and the graph-propagation note showing Naive Bayes was nudged.
5. Open **Recommendations** — show the ranking changed as a direct
   consequence of the answer you just gave.
6. Open **Chat** — ask "Why am I weak in Bayes Theorem?" and show the
   response is grounded in the same state just demonstrated.
7. Open **Upload** — upload a new PDF/DOCX of course notes live, and show
   new concepts/chunks appearing.

## 20. Evaluation

`evaluation/metrics/calibration.py` implements Brier score, Expected
Calibration Error, F1/accuracy, and uncertainty-reduction — all unit
tested. `evaluation/baselines/` and `evaluation/experiments/` are scaffolded
for the RQ1–RQ4 comparisons described in `docs/algorithms.md` and the
Blueprint document; populating them with a real user study is explicitly
future work (see below) — do not present synthetic numbers as findings.

## 21. Known limitations (MVP, honestly scoped)

- FastAPI routes are complete but untested with a live server in this
  authoring environment (see `docs/testing.md` "Known gaps").
- `InMemoryStore` (`backend/app/repositories/in_memory_store.py`) is a
  process-local bridge between the tested core and the API layer; wiring
  it through to persistent Postgres/Neo4j writes on every request is the
  next engineering task (the domain objects it holds are already
  storage-agnostic, so this is a repository-layer task, not a redesign).
- Short-answer probe grading uses simple case-insensitive containment
  (`app/services/probe_generation_service.py::evaluate_response`) —
  documented there as an MVP simplification.
- The mock LLM provider's concept-extraction regex is intentionally naive
  (see `docs/testing.md`) — swap in a real `LLM_PROVIDER` for production
  quality.
- No authentication layer (MVP uses a fixed `demo_user`/`ml101`).
- Counterfactual recommendations (section 6 of the Blueprint) are not
  implemented — explicitly listed as supporting/future work there.

## 22. Future work

Expected Information Gain-based probing, Bayesian Knowledge Tracing,
counterfactual "what if you review X" simulation, multi-course support,
authentication, calendar/GitHub integrations, a real user study for
RQ1–RQ4.

## 23. Troubleshooting

| Symptom | Fix |
|---|---|
| `docker compose up` fails on Postgres | Port 5432 already in use — stop local Postgres or change the port mapping in `docker-compose.yml` |
| Backend can't reach Neo4j | Wait for the healthcheck (`docker compose ps`) — Neo4j takes ~15s to accept connections |
| `pip install` fails on `faiss-cpu` | Falls back automatically to `NumpyVectorStore` — safe to ignore for local dev, or use a platform wheel |
| Frontend shows "Could not reach the backend" | Check `NEXT_PUBLIC_API_BASE_URL` in `.env` matches where the backend is actually running |
| `LLM_PROVIDER=openai` calls fail | Check `LLM_API_KEY`/`LLM_BASE_URL`/`LLM_MODEL`; the app degrades gracefully (503, not a crash) per `app/main.py`'s `LLMError` handler |
| Tests fail after editing `app/ml/*` | Re-run `python3 -m unittest discover -s tests -v` — the suite is fast (<1s) and meant to be run on every change |
