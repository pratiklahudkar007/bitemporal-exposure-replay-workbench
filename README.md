# Bitemporal Exposure Replay Workbench

**AI-assisted independent synthetic technical demonstration.** How can an auditor reproduce a limit-monitoring decision when source records were corrected after the reporting cutoff?

This full-stack local workbench models both business-effective time and system-knowledge time, reconstructs a historical exposure/limit snapshot with SQL window functions, compares a later same-date restatement, and demonstrates why a latest-only snapshot is invalid for historical evidence. The interactive reviewer can set all three cutoffs, filter differences, trace exact version IDs, and export a review file.

## Run

Python 3.12 recommended. Install dependencies once; no network or API keys needed during execution.

```bash
python -m venv .venv
# Activate the environment first
python -m pip install -r requirements.txt
python replay.py
python -m unittest -v
python app.py
```

Open http://127.0.0.1:8024, API docs at /docs.

## Architecture

- `replay.py`: seeded synthetic version stream, in-memory SQLite with constrained schema, `ROW_NUMBER()` point-in-time query, pure Python reference oracle, replay and restatement metrics.
- `app.py`: validated cutoff comparisons, review queue, version evidence timeline, CSV and benchmark endpoints.
- `index.html`, CSS and JS: responsive local reviewer with independent effective/knowledge/restatement controls, transition table, evidence drilldown.
- `benchmark_results.json`: measured replay output for five dates; `test_replay.py`: SQL vs independent Python oracle and cutoff/HTTP invariants.

## Semantics

The synthetic dataset contains 180 fictional accounts and 2,310 versions of two separate state attributes (EXPOSURE and LIMIT). Each effective date supersedes earlier business state along one attribute, and later observations of the same effective date may correct its value. Dates are integers offset from January 1, 2026. Known time is when a version was recorded into this modeled store; it is not proof of what an actual analyst saw.

For cutoff E and K, include only rows with effective <= E and recorded <= K. Within each account/attribute, order by effective descending, recorded descending, sequence descending, then choose one. A correction to an *older* effective state does not erase a newer effective state. Values missing at the cutoff are explicitly INCOMPLETE. Review breach only if exposure > limit; equality is within limit. This is a toy rule, not a real credit policy.

Compare:
1. **As known**: state effective E available at K.
2. **Restated**: same E but knowledge cutoff R ≥ K; this may legitimately differ. R=100 is an observation cutoff, not a guarantee every generated version has arrived, and not ground truth.
3. **Latest overwrite (intentionally invalid for history)**: effective R and known R. When used as historical evidence it may introduce future-effective facts.

The benchmark labels later-known data and future-effective data explicitly. No historical state or decisions are altered. The SQL and Python implementations agree across six as-of scenarios; temporal eligibility and tie-breaking tested.

## Measured synthetic results

At day 45 (effective and knowledge date February 15), restated using day 100 (April 11):

| Method | Review breach | Within limit | Incomplete |
|---|---:|---:|---:|
| As known | 65 | 115 | 0 |
| Restated same effective date | 66 | 114 | 0 |
| Latest overwrite, invalid | 57 | 123 | 0 |

The net difference of one review breach hides 23 underlying status changes: 12 moved into breach and 11 moved out. 101 accounts use at least one later-recorded version in the restatement; 101 headroom values change among 180 complete comparable pairs. Signed change in fictional headroom is +$664,140; absolute change $2,202,256. Neither is realized loss. Latest-overwrite changes 62 statuses relative to as-known and uses future-effective facts in all 180 accounts. At early cutoffs missing original evidence is exposed, not imputed.

Across five modeled historical cutoffs (10,25,45,65,85), same-date restatement status changes are 21,19,23,20,23 and latest-overwrite differences are 57,70,62,53,23 respectively. Synthetic scenario results describe consequences of the defined correction process; no claim of real audit or risk-model accuracy.

## APIs

```text
GET /api/summary?day=45&known=45&restated=100
GET /api/queue?filter=CHANGED&limit=20
GET /api/account/AC-001?day=45&known=45&restated=100
GET /api/export?filter=FUTURE_KNOWLEDGE
GET /api/benchmark
```

## Boundaries

Read-only synthetic simulator: no client data, external APIs, persistent production history, actual credit decision, approval or financial advice. Real implementation needs immutable source event IDs, timezone and as-of availability contracts, version completeness, explicit valid intervals/deletions, entitlement controls, reconciled FX and balances, versioned model and policy, signed decision journals and reviewer evaluation. Here both attributes are in one currency and there is one effective state per attribute; no tombstones or correction of interval boundaries. Cutoffs intentionally accept only E <= K <= R to model retrospective review. API/static and JS syntax checked; independent interactive browser QA not verified.

Public technical demo without a license grant. Dependencies are independently licensed; no third-party data/assets included.
