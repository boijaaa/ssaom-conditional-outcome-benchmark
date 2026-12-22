# SSAOM v0.5.4: Individual Marker Ablation

## Motivation

In the completed local v0.5.3 comparison (author supplied, results/v053),
normal-condition outcome accuracy increased 45.5%→97.5% when the asymmetric
wording was replaced with symmetric if-then rules. Reversal remained at 100%.
That rewrite also normalized punctuation. It cannot distinguish effects of
the two markers, individually or jointly.

## Intervention and wording

Use exactly the symmetric v0.5.3 scaffold. Cross two binary factors:
normally-marker (N) and instead-marker (I).

| Framing cell | N | I | Normal-side rule | Reversal-side rule |
|---|---:|---:|---|---|
| A | 1 | 1 | Normally, if P, then X. | If instead Q, then Y. |
| B | 1 | 0 | Normally, if P, then X. | If Q, then Y. |
| C | 0 | 1 | If P, then X. | If instead Q, then Y. |
| D | 0 | 0 | If P, then X. | If Q, then Y. |

The cell letters are metadata, not answer labels. D is exactly the neutral
v0.5.3 prompt. A is **not** v0.5.2: its if-then scaffold is standardized.
The normal-side lowercase "if" is part of adding the marker and capitalization
change. Otherwise all fact clauses, option texts, answer keys, current case,
rule order, option mapping and reward model are held fixed. Prompts are
reversibly transformed and hashed against the frozen source.

## Two execution scopes

**Pilot (default):** fixed normal-first/original choice mapping. Generate
A/B/C for the 100 original cases (=300 new prompts); reuse the corresponding
100 D responses, not the aggregate of all 400 v0.5.3 prompts. Each marker
cell has 50 normal and 50 reversal cases, balanced A/B correct labels in each
condition. All 50 augmented paired families and 20 parent families represented.
This presentation subset was chosen after v0.5.3 aggregates were observed;
its accuracy differences are exploratory, and it cannot estimate presentation
order × marker interactions.

**Full extension:** add the remaining 900 A/B/C prompts in the same run.
1,200 new prompts plus all 400 D references; crosses both rule orders and
both original/swapped choice mappings. Same settings, seed and ledger.
The randomized schedule always places the 300 pilot rows first. The runner
stops at that boundary when scope=pilot, even on resume. Use scope=full
to extend; no pilot replay. A new run is required for different settings/models.

## Estimands

For each current condition let a,b,c,d denote outcome correctness under
A/B/C/D (average across presentations in full scope). Estimate paired:

- Normally main effect: (a+b-c-d)/2.
- Instead main effect: (a+c-b-d)/2.
- Marker interaction: a-b-c+d.
- Normally-only relative to D: b-d.
- Instead-only relative to D: c-d.
- Both relative to D: a-d.
- Effect of instead given normally: a-b.
- Effect of normally given instead: a-c.

Negative denotes lower accuracy. Estimate overall and condition interactions,
and especially the normal-condition contrasts. Group by matched augmented
family, requiring both current conditions and all marker levels (8 prompts
per pilot family, 32 per full family); bootstrap parent families within domain
(2,000 resamples). All planned, completed and eligible counts are visible.
For direct D→A/B/C comparisons, report field-specific eligible transitions:
wrong→correct, correct→wrong, both correct, both wrong. These prompt-pair
denominators may differ from the complete-family cohort. Secondary contrasts
are exploratory, not multiplicity-adjusted; no universal internal-mechanism
conclusion follows.

Potential patterns: B alone reduces accuracy (normally contribution),
C alone reduces accuracy (instead contribution), both separately have an
effect, or only A produces the large failure (joint effect). The exact wording
and scaffold matter and the comparison cannot identify a single token's
general causal effect. D was generated earlier and runtime drift is not
excluded by identity checks; interleave all levels in a new replication to
address it. Prioritize another model and independent scenario families before
a broad generalization claim.

## Run (PowerShell in github/)

    python -m ssaom marker-run --directory examples/markers-test-1200 --output-dir marker-run-ministral --model ministral-3:8b --scope pilot --max-new 10
    python -m ssaom marker-run --directory examples/markers-test-1200 --output-dir marker-run-ministral --model ministral-3:8b --scope pilot

Copy the v0.5.3 **framing-run-ministral** folder into this github directory
(or pass its actual absolute path). This contains run_manifest.json and
diagnostic_observations.jsonl. The supplied aggregate JSON cannot reconstruct
per-prompt matched transitions.

    python -m ssaom marker-report --directory examples/markers-test-1200 --run-dir marker-run-ministral --neutral-dir examples/framing-test-400 --neutral-run-dir framing-run-ministral --scope pilot --output marker-pilot.md --json-output marker-pilot.json

Optional extension (900 more queries after a completed pilot):

    python -m ssaom marker-run --directory examples/markers-test-1200 --output-dir marker-run-ministral --model ministral-3:8b --scope full
    python -m ssaom marker-report --directory examples/markers-test-1200 --run-dir marker-run-ministral --neutral-dir examples/framing-test-400 --neutral-run-dir framing-run-ministral --scope full --output marker-full.md --json-output marker-full.json

The report refuses mismatched model metadata, settings, seed, provenance or
dataset. It supports incomplete runs with explicit denominators. Keep one
writer per run directory. No model weights are updated. The author-supplied pilot summary is now available in results/v054; the full extension is pending.

Regenerate the dataset:

    python -m ssaom marker-build --source-dir examples/framing-test-400 --directory markers-rebuilt

Software MIT; dataset CC BY 4.0; author SSAOM project. v0.5.4 is an adaptation of
v0.5.3, adding markers. The prior releases remain byte-identical.
