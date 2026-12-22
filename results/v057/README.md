# Historical author-supplied v0.5.7 interaction results

Both original aggregate JSON reports are retained byte-for-byte. They
refer to dataset b9684e44a5cab853b8ad040e, both complete (384/384 successful
responses), temperature 0, context 4096, prediction budget 128, seed 17,
default thinking. Raw response ledgers were not supplied. Aggregate
results, including family-cell correctness, are author-provided.

| Metric | Ministral-3:8B | Qwen3:4B-Instruct-2507-Q4_K_M |
|---|---:|---:|
| Invariant | 384/384 | 384/384 |
| Cause | 384/384 | 384/384 |
| Outcome and exact | 281/384 (73.18%) | 256/384 (66.67%) |
| Direct scope outcome | 172/192 (89.58%) | 163/192 (84.90%) |
| Negated scope outcome | 109/192 (56.77%) | 93/192 (48.44%) |
| Normal outcome | 107/192 | 118/192 |
| Reversal outcome | 174/192 | 138/192 |

All 12 parent families qualify for outcome contrasts.

| Outcome contrast (pp) | Ministral | Qwen |
|---|---:|---:|
| I−L | −7.81 | +3.13 |
| Negated−direct | −32.81 | −36.46 |
| Exception-first−normal-first | −5.73 | −1.04 |
| Reversal−normal | +34.90 | +10.42 |
| Syntax × scope | −11.46 | −4.17 |
| Order × role | +48.96 | +18.75 |

Negated-scope outcome accuracy, pooled over I and L:

| Rule order / applicable branch | Ministral | Qwen |
|---|---:|---:|
| Normal first / normal | 24/48 | 24/48 |
| Normal first / reversal | 30/48 | 23/48 |
| Exception first / normal | 7/48 | 19/48 |
| Exception first / reversal | 48/48 | 27/48 |

The Ministral exception-first negated normal error rate
41/48 is a binary exception-selection proxy. Marker wording, rule order
and negated scope may interact; it is not evidence of a specific hidden
reasoning state. The v0.5.7 scope intervention changed both branch
predicates and wording length. Bootstrap intervals are exploratory with
12 parent families; report raw JSON for all intervals. v0.5.8 separates
marker and side-negation effects while reusing the same families.

## Frozen v0.5.8 anchor subset

The new design selects 96 exact I prompts by the metadata-only
normal-truth assignment. Historical outcomes below are derived from
the supplied family-cell records (not raw model responses).

| Scope / order / applicable branch | Ministral | Qwen |
|---|---:|---:|
| Direct / exception first / normal | 7/12 | 9/12 |
| Direct / exception first / reversal | 12/12 | 11/12 |
| Direct / normal first / normal | 12/12 | 12/12 |
| Direct / normal first / reversal | 12/12 | 11/12 |
| Negated / exception first / normal | 1/12 | 4/12 |
| Negated / exception first / reversal | 12/12 | 6/12 |
| Negated / normal first / normal | 6/12 | 9/12 |
| Negated / normal first / reversal | 7/12 | 5/12 |
| All | 69/96 | 67/96 |

Compare against the matching v0.5.8 scope cells (not the pooled new
480-prompt score) for fresh-run reproducibility.
