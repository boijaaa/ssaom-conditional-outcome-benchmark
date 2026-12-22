# Historical v0.5.3 comparison: Ministral-3:8B

The author supplied this machine-generated comparison JSON after both local runs.
The file is unchanged; it reports 400/400 eligible responses on both versions,
matched model digest and settings, and all 50 augmented families matched.
The original observation ledgers are not included, so the supplied summary has
not been independently recomputed in this package.

- Legacy outcome: 291/400 (72.75%); symmetric outcome: 395/400 (98.75%).
- Normal outcome: 91/200 (45.5%) → 195/200 (97.5%), +52 pp;
  parent-family bootstrap 95% interval +44.7 to +59.2 pp.
- Reversal outcome: 200/200 in both versions.
- Paired outcome transitions: 107 wrong→correct, 3 correct→wrong,
  288 both correct, 2 both wrong.
- Invariant: 288/400 → 312/400; cause 400/400 in both.
- Exact match: 218/400 → 307/400.
- Normal-condition semantic consistency across joint option swaps 51%→95%;
  across rule order 71%→95%.
- Normal-first/original symmetric cell: 50/50 normal, 50/50 reversal.
  These 100 prompts form the fixed-presentation D reference in v0.5.4 pilot.
  This is a subset, not the full v0.5.3 aggregate.

No v0.5.4 empirical result is present.
