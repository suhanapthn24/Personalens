# PersonaLens — Algorithms

All formulas below are implemented in `backend/app/ml/`, `backend/app/graph/`,
`backend/app/probing/`, `backend/app/recommendation/`, and covered by the
tests in `backend/tests/`. Every one of these implementations was executed
and its tests pass in this repository (see README "Validation Results").

## 1. Beta-Bernoulli mastery model
**File:** `app/ml/learner_model.py`

For concept *c* and learner *u*, maintain `alpha`, `beta` (initialised to
1.0, 1.0 — the uniform/maximally-uncertain prior).

```
mastery(c) = alpha / (alpha + beta)                       range: [0, 1]
variance(c) = (alpha * beta) / ((alpha+beta)^2 * (alpha+beta+1))
```

On a new evidence event with `evidence_type`, `correct ∈ {True, False, None}`,
`magnitude ∈ [0,1]`, `quality ∈ [0,1]`:

```
contribution = weight(evidence_type) * magnitude * quality
correct=True  -> alpha += contribution
correct=False -> beta  += contribution
correct=None  -> alpha += contribution/2 ; beta += contribution/2   (exposure-only)
```

**Why:** the Beta distribution is the conjugate prior for a Bernoulli
process, so updates are closed-form and online (no retraining). `mastery`
answers "how good"; `variance` (fed into the uncertainty engine) answers
"how sure" — this is the MASTERY ≠ CONFIDENCE distinction.

## 2. Evidence weighting
**File:** `app/ml/learner_model.py::DEFAULT_EVIDENCE_WEIGHTS`

```
performance   : 1.00
self_report   : 0.40
content       : 0.30
behaviour     : 0.20
structural    : 0.15
```
Illustrative defaults satisfying `performance > self_report > behaviour`
(spec requirement), fully configurable, never hard-coded elsewhere in the
codebase — every call site reads this dict (or an injected override).

## 3. Uncertainty engine
**File:** `app/ml/uncertainty.py`

Five independent sub-scores, each normalised to [0,1], combined by
weighted average (weights sum to 1.0, configurable via `UncertaintyWeights`):

| Signal | Formula | Weight (default) |
|---|---|---|
| distributional | `variance(c) / variance(Beta(1,1))` | 0.30 |
| sparsity | `half_saturation / (half_saturation + effective_evidence_count)` | 0.20 |
| quality | `1 - mean(observed weight*quality / max possible weight)` | 0.15 |
| recency | `1 - 0.5 ^ (days_since_last_performance / half_life_days)` | 0.20 |
| conflict | `abs(implied_mastery(performance) - implied_mastery(self_report+behaviour))` | 0.15 |

```
uncertainty(c) = Σ weight_i * signal_i(c)                 range: [0, 1]
confidence(c)  = 1 - uncertainty(c)
```

Reason codes (`sparse`, `stale`, `low_quality`, `conflicting`,
`missing_performance_on_important_concept`) are emitted whenever the
corresponding sub-score crosses a threshold (0.55 for the first three,
0.35 for conflict) — this is deliberately NOT a single if/else on evidence
count, per the spec's explicit prohibition.

**Recency decay** uses a continuous half-life, not a step function:
`RECENCY_HALF_LIFE_DAYS` (default 14) is configurable per deployment.

## 4. ProbeScore (active probing)
**File:** `app/probing/probe_engine.py`

```
ProbeScore(c) = Uncertainty(c) x Importance(c) x Relevance(c)
```
`Importance` and `Relevance` are floored (0.05 and 0.1 respectively) so a
leaf concept with zero measured importance, or a concept outside the
active goal, can still be selected when uncertainty is extreme — otherwise
the product could zero out concepts that genuinely need attention.
Selection (`select_next_probe`) is a deterministic `argmax`, never an LLM
call — see `docs/architecture.md` "Why the LLM boundary matters".

## 5. Graph importance
**File:** `app/graph/graph_algorithms.py::graph_importance`

```
importance(c) = 0.5 * norm(direct_out_degree(c)) + 0.5 * norm(|downstream_closure(c)|)
```
Both terms normalised against the graph's own maximum, so the score is
comparable within one course without an absolute scale.

## 6. Graph propagation
**File:** `app/graph/graph_algorithms.py::propagate_evidence_effect`

BFS from the evidenced concept along `PREREQUISITE_OF` / `DEPENDS_ON`
edges only (never `RELATED_TO`, which is associative not causal), bounded
by `max_hops` (default 2), with per-hop multiplicative decay
(`decay_per_hop`, default 0.5). Returns an explicit list of
`(concept_id, relation_path, decayed_weight)` — this list IS the
explanation shown to the user; propagation never touches nodes outside
this bounded walk, satisfying the "do not blindly update every graph
node" requirement.

## 7. Recommendation scoring
**File:** `app/recommendation/recommendation_engine.py`

```
risk(c) = (1 - mastery(c)) * (0.5 + 0.5 * confidence(c))
priority(c) = w_risk*risk(c) + w_uncertainty*uncertainty(c)
            + w_importance*importance(c) + w_staleness*(1 - evidence_quality(c))
```
Default weights: risk 0.40, uncertainty 0.25, importance 0.25, staleness
0.10 — configurable, enabling ablations for RQ3 (e.g. zero out
`w_uncertainty` to simulate an uncertainty-blind baseline).

## 8. Confidence vs. mastery (why kept separate)
`mastery` and `confidence` are never combined into one number anywhere in
the codebase. The dashboard renders them as two separate progress bars
(`frontend/components/MetricBar.tsx`), and every API schema
(`ConceptStateOut`) carries both fields independently.
