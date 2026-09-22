# PersonaLens — Testing

## What is actually verified, and how

This project was authored in a sandboxed environment with **no network
access** and only `numpy`, `pandas`, `scipy`, `scikit-learn`,
`python-docx`, `python-pptx` pre-installed (no `fastapi`, `sqlalchemy`,
`neo4j`, `faiss`, `sentence-transformers`, `pytest`). That shaped what
could be executed there vs. what you will run for the first time on your
machine. See the top-level `README.md` for the full breakdown.

## Running the backend core test suite (works today, zero setup)

```bash
cd backend
python3 -m unittest discover -s tests -v
```
61 tests, all passing as of the last run in this repository, covering:
`app/ml/learner_model.py`, `app/ml/uncertainty.py`,
`app/probing/probe_engine.py`, `app/graph/graph_algorithms.py`,
`app/recommendation/recommendation_engine.py`, `app/ingestion/*`,
`app/retrieval/*`, `app/services/*`, plus `evaluation/metrics/calibration.py`.

Once `pip install -r requirements.txt` succeeds (needs network), you can
instead run:
```bash
pytest --cov=app tests/
```

## End-to-end demo scripts (no server required)

```bash
python3 scripts/demo/run_core_loop_demo.py     # full Observe->...->Explain loop
python3 scripts/seed/seed_demo_data.py         # populates the ML demo scenario
```
Both run against the real `app.ml` / `app.graph` / `app.probing` /
`app.recommendation` / `app.ingestion` / `app.retrieval` code, not mocks.

## Backend API tests (requires `pip install -r requirements.txt`)

```bash
cd backend
uvicorn app.main:app --reload &
curl http://localhost:8000/health
# then run the curl examples in docs/api.md, or:
pytest tests/ -k api
```

## Frontend (requires `npm install`, needs network)

```bash
cd frontend
npm install
npm run typecheck   # tsc --noEmit
npm run lint
npm run build        # verifies the production build compiles
npm run dev           # http://localhost:3000
```

## Full-stack integration test checklist

Run this manually after `docker compose up -d` (see root README):

- [ ] `docker compose ps` shows postgres, neo4j, backend, frontend all healthy/running
- [ ] `curl http://localhost:8000/health` returns `{"status":"ok",...}`
- [ ] `psql` (or any client) can connect to Postgres and `\dt` lists all 11 tables
- [ ] Neo4j browser at http://localhost:7474 logs in and shows `Concept` nodes after seeding
- [ ] FAISS index files appear under `./data/faiss/`
- [ ] `python3 scripts/seed/seed_demo_data.py` completes without error
- [ ] Uploading a document via the frontend Upload page returns a non-zero chunk/concept count
- [ ] The Dashboard page lists concepts with distinct mastery/confidence/uncertainty bars
- [ ] The Active Probe page returns a question and shows before/after state on submit
- [ ] The Recommendations page changes ranking after a probe is submitted
- [ ] The Chat page returns a grounded response mentioning actual concept names
- [ ] Feedback submission returns 201

## Known gaps in test coverage (honest accounting)

- FastAPI route handlers themselves (`app/api/routes/*.py`) are complete,
  syntax-checked code but have **not** been exercised with `TestClient`
  in this environment (FastAPI wasn't installable offline). Add
  `tests/test_api_*.py` using `fastapi.testclient.TestClient` as your
  first task once dependencies are installed — the route logic is thin
  (it mostly composes already-tested `app.ml`/`app.graph`/`app.probing`
  functions), so risk is low, but it is untested, not zero-risk.
- SQLAlchemy models have not been round-tripped against a live Postgres.
- The Neo4j adapter has not been exercised against a live Neo4j instance.
- The frontend has not been `npm run build`-verified.
