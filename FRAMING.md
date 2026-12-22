# SSAOM v0.5.3: Symmetric Framing Ablation

## Motivation

The completed author-supplied v0.5.2 report (see results/v052) shows a large
normal/reversal outcome accuracy gap (45.5% vs 100%), despite counterbalancing
rule order and A/B labels. The normal-condition semantic consistency across
joint option swaps was 51%; the reversal condition was 100%. The earlier
experiment did not isolate asymmetric discourse framing. The exact wording
“Normally” versus “If instead” remains a plausible contributor.

## Intervention

The legacy prompt contains two rule sentences, for example:

    Normally, the briefing material is ready before the simulation material; then the briefing starts first.
    If instead the simulation material is ready before the briefing material, then the simulation starts first.

The symmetric prompt uses:

    If the briefing material is ready before the simulation material, then the briefing starts first.
    If the simulation material is ready before the briefing material, then the simulation starts first.

For each of 400 frozen v0.5.2 prompts:

- Preserve every antecedent, consequent, rule order, current-case fact,
  instruction and answer-option mapping.
- Replace only the asymmetric introducers/connecting punctuation. The rule
  pair is now two ordinary if-then sentences with the same construction.
- Preserve the semantic answers, exact key, domain, family, and baseline case.
- Assign a unique neutral task ID and retain the original task ID in
  `legacy_task_id`. The parser can reconstruct the full original task, and
  validation checks every reconstructed row and the frozen source digest.

“Normal” and “reversal” are inherited analysis labels even for the symmetric
wording. This is a joint framing edit, not a pure single-word manipulation.
It cannot rule out additional lexical, semantic, or domain-template effects.

## Primary comparison

Run the 400 symmetric prompts with the same Ollama model/tag/digest, seed
and generation settings as the legacy run. The shuffled schedule uses the
same underlying case ordering and same per-case generation seed as before.
Use a separate output directory. Do not selectively repair or rerun responses.

The preregistered-style primary descriptive estimand for v0.5.3 is change in
normal-condition outcome accuracy (symmetric minus legacy). Secondary
estimands: reversal-condition accuracy change, narrowing of the condition
gap, order/option consistency changes, and per-cell accuracy deltas.
These are calculated from complete 16-cell matched families (2 wording levels
× 2 current conditions × 2 rule orders × 2 joint choice mappings).
The 2,000-replicate parent-family bootstrap is stratified by domain, maintaining
pairing. We treat the intervals as exploratory and do not adjust for multiple
secondary contrasts. No significance claim follows from a degenerate interval.

Additionally report field-specific prompt-pair transitions across every pair
with two eligible A/B responses (not necessarily all 16 cells eligible):
wrong→correct, correct→wrong, both correct, both wrong. Show eligible counts
so truncation or invalid responses cannot be mistaken for a change in accuracy.

## Predictions and limits

- If removing asymmetric framing increases normal accuracy while retaining
  reversal accuracy, and the gap narrows, the result is consistent with
  a framing contribution to the v0.5.2 asymmetry.
- If accuracy and gap largely persist, this particular framing edit is
  insufficient to explain the observed effect. Residual errors do not prove
  an internal conditional mechanism.
- If both accuracies decline, a reduced gap alone is not evidence of improved
  condition reasoning.
- A/B choices are changed jointly across all fields in both releases. An
  outcome-only permutation and independent/larger template families are
  future controlled interventions.

The legacy and new requests occur in different runs. Matching software-side
configuration and model digest does not eliminate runtime drift. A future
randomized interleaved replication of both wordings would strengthen this
comparison. These 400 prompt pairs are derivatives of only 20 parents, across
two domains. Do not train on this public evaluation set for claims of unseen
performance.

## PowerShell example (in github/)

    python -m ssaom framing-run --directory examples/framing-test-400 --output-dir framing-run-ministral --model ministral-3:8b --max-new 10
    python -m ssaom framing-run --directory examples/framing-test-400 --output-dir framing-run-ministral --model ministral-3:8b
    python -m ssaom framing-report --directory examples/framing-test-400 --run-dir framing-run-ministral --output framing-ministral.md --json-output framing-ministral.json

To use the old v0.5.2 raw ledger, copy the old diagnostic-run-ministral folder
into this github/ folder or point the argument to its original absolute path.
The historical report JSON by itself is insufficient for paired transitions.

    python -m ssaom framing-compare --directory examples/framing-test-400 --run-dir framing-run-ministral --legacy-dir examples/diagnostic-test-400 --legacy-run-dir diagnostic-run-ministral --output framing-comparison.md --json-output framing-comparison.json

The comparison rejects different model digests, seeds, settings, data or
provenance. It can render incomplete comparisons with explicit denominators.
Run one process per output directory. The author-supplied aggregate comparison is bundled in results/v053; the actual raw ledger is not bundled.
For a different model, use a fresh pair of legacy and neutral runs with
identical settings and distinct directories.

## Reproduce dataset

    python -m ssaom framing-build --source-dir examples/diagnostic-test-400 --directory framing-rebuilt

Software MIT; dataset CC BY 4.0; author SSAOM project. Original v0.5.1 and v0.5.2
data are unchanged. v0.5.3 adapts the latter by symmetrizing rule framing.
