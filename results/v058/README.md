# Historical author-supplied v0.5.8 results

Original aggregate JSON reports are retained byte-for-byte. Both use
dataset 13c491ede86444a2af30d7c7; 480/480 completed OK, temperature 0,
context 4096, prediction budget 128, seed 17, default thinking. Qwen
has one ineligible outcome in the marker panel, outside the scope panel.
No raw response ledger was supplied; these are report-derived observations.

| Metric | Ministral-3:8B | Qwen3:4B-Instruct-2507-Q4_K_M |
|---|---:|---:|
| Invariant, cause (each) | 480/480 | 480/480 |
| Outcome, core exact (eligible) | 377/480 (78.54%) | 336/479 (70.15%) |
| Outcome strict completed | 377/480 | 336/480 (70.00%) |

## Marker panel

Contrasts below use the common 32-cell eligible parent cohort:
12 for Ministral, 11 for Qwen. Effects are percentage points; bootstrap
intervals are exploratory. The marker-panel shared-scope effect is
named normal_negated in the JSON; both sides change together.

| Contrast | Ministral accuracy | Qwen accuracy | Ministral exception choice | Qwen exception choice |
|---|---:|---:|---:|---:|
| Normally on−off | −8.33 | −1.14 | +16.67 | +3.41 |
| Instead on−off | 0.00 | +1.14 | 0.00 | −3.41 |
| Both negated−direct | −33.33 | −45.45 | +4.17 | −4.55 |
| Exception first−normal first | −6.25 | −4.55 | +33.33 | +18.18 |

Qwen's strict-completed marker accuracy effect of Normally is +1.04 pp,
and Instead 0.00 pp; do not overinterpret the small marker effects.
Marker-absent role names are analysis-only. Normal/exception assignment
was fixed within each family.

## Side-negation panel (both markers present)

| Scope | Ministral | Qwen |
|---|---:|---:|
| Direct | 43/48 (89.58%) | 43/48 (89.58%) |
| Normal only | 44/48 (91.67%) | 38/48 (79.17%) |
| Exception only | 37/48 (77.08%) | 36/48 (75.00%) |
| Both negated | 26/48 (54.17%) | 24/48 (50.00%) |

Both models: 12 eligible parent families. Normal-negation ×
exception-negation outcome interaction: −25.00 pp for Ministral
(bootstrap 95% −37.50 to −14.58); −14.58 pp for Qwen (−25.00 to −2.08).
Neither implies a general latent mechanism. Negated wording and
language length change together.

## Exact anchor replay

The 96 direct/both-negated I prompts with both markers present were
identical to the selected v0.5.7 prompts. Matching the supplied
family-by-cell correctness entries yields 96/96 agreement per model:
Ministral 69 both correct, 27 both wrong; Qwen 67 both correct,
29 both wrong. This establishes repeated binary correctness under
the recorded settings, not identical public text or provable
runtime determinism. v0.5.9 regenerates these same 96 prompts as the
baseline arm and tests probe, truth-oracle and branch-oracle variants.
