# Historical v0.5.5: model comparison

The author supplied both machine-produced fresh-run JSON aggregates. They
are unchanged. Raw response ledgers are not bundled; neither aggregate
has been independently recomputed here.

Both reports use dataset ID f0948cce389b8cd47d9490ff, 400 completed
generation requests, temperature 0, context size 4096, prediction budget
128, seed 17, and default thinking. The local model digests differ.

| Level | Ministral normal outcome | Qwen normal outcome | Ministral reversal | Qwen reversal |
|---|---:|---:|---:|---:|
| L | 21/50 (42%) | 46/50 (92%) | 50/50 | 47/50 |
| P | 22/49 (44.90%) | 37/50 (74%) | 50/50 | 41/50 |
| I | 50/50 | 50/50 | 50/50 | 48/50 |
| W | 49/50 | 50/50 | 50/50 | 47/50 |

Ministral's P group has one unscorable outcome; its complete-family
contrasts use 49 matched families. Its paired normal I−L effect is +58
percentage points across the 50 eligible prompt pairs, or +59.18 points
in the common four-level complete-family cohort. Qwen's complete-family
normal I−L and W−L effects are both +8 points, cluster bootstrap 95%
interval +1.96 to +14.29 pp. Qwen does not reproduce Ministral's strong
normal/reversal gap in L. Explicit conditional wording improves both
models on the previous test cases, with different effect sizes.

Across 400 planned tasks, invariant accuracies are Ministral 297/400
(74.25%), Qwen 231/400 (57.75%); cause 400/400 for each; outcome
Ministral 342/399 eligible (85.71%), Qwen 366/400 (91.5%). These are
descriptive results, not general model rankings.

v0.5.6 develops new problem families, permitting a new-domain replication.
No v0.5.6 local measurements are included.
