# Historical author-supplied v0.5.6 generalization results

Two original machine-produced aggregate JSON reports are retained byte
for byte. Both refer to dataset 83f7f60b6e183126d4e48d29 and 400 completed,
successful responses per model (temperature 0, context 4096, budget 128,
seed 17, default thinking). Raw response ledgers were not supplied and
the reports have not been independently recomputed.

| Metric | Ministral-3:8B | Qwen3:4B-Instruct-2507-Q4_K_M |
|---|---:|---:|
| Invariant | 400/400 (100%) | 396/400 (99%) |
| Cause | 392/400 (98%) | 392/400 (98%) |
| Outcome | 378/400 (94.5%) | 362/400 (90.5%) |
| Exact | 370/400 (92.5%) | 356/400 (89%) |

| Syntax | Ministral normal | Ministral reversal | Qwen normal | Qwen reversal |
|---|---:|---:|---:|---:|
| L | 45/50 | 49/50 | 41/50 | 46/50 |
| P | 48/50 | 47/50 | 43/50 | 43/50 |
| I | 48/50 | 46/50 | 46/50 | 48/50 |
| W | 49/50 | 46/50 | 46/50 | 49/50 |

Normal I−L: Ministral +6 pp, bootstrap 95% −2 to +14 pp; Qwen +10 pp,
+2 to +18 pp. Overall I−L: Ministral 0 pp (−5 to +5 pp), Qwen +7 pp
(+2 to +12 pp). All 50 families contributed to both cohorts. A large
Ministral normal-branch improvement from v0.5.5 did not generalize
in magnitude. Qwen showed a similarly sized normal improvement.
The two models' effects are not a formal matched cross-model comparison.
Between-version differences include many scenario and predicate changes,
not just one controlled factor. Higher v0.5.6 invariant scores do not
establish increased model ability because the task content changed.

v0.5.7 investigates scope, syntax, order, and role assignment on a new
balanced set. No new v0.5.7 observations are included.
