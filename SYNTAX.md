# SSAOM v0.5.5: Conditional Syntax Ablation

## Motivation

The v0.5.2 fixed-presentation cell gave 21/50 normal outcome answers
correct. v0.5.4 A gave 50/50, even after restoring both discourse markers.
In A the normal rule is made explicitly conditional. This suggests the
earlier joint edit changed more than the markers; the normal-side default
statement and explicit conditional may have different semantic readings.

The v0.5.5 experiment freshly evaluates all variants in one randomized
run. It reuses the exact L and I prompts, not their old generation results.
There is no need to copy earlier run directories. Historical results are
bundled as author-supplied aggregate files, not raw observations.

## Four levels

The alternative rule remains exactly:

    If instead Q, then Y.

Only the normal-side wording changes:

| Level | Wording | Function |
|---|---|---|
| L | Normally, P; then X. | Exact legacy v0.5.2 normal-first/original control |
| P | Normally, P. Then X. | Default statement with changed sentence boundary |
| I | Normally, if P, then X. | Exact v0.5.4 A pilot control, explicit if |
| W | Normally, when P, then X. | Explicit when with otherwise identical scaffold |

P changes sentence segmentation and capitalization as well as punctuation.
I changes grammatical structure and punctuation relative to L. I vs W
changes if vs when, which may carry different semantic/pragmatic
presuppositions; it is not a comparison of synonymous isolated tokens.
The default statement is not guaranteed to be semantically equivalent to
the explicitly conditional sentence. This experiment measures sensitivity
to these wording/structure interventions.

The 100 source cases are the normal-first/original-option subset of the
frozen v0.5.3 dataset: 50 normal and 50 reversal, 50 augmented family pairs,
20 parent families. A/B true label balance is preserved per field and
condition. Every case is evaluated under all four levels (400 new prompts).
Every prompt reconstructs the source exactly. Antecedents/consequents,
alternative rule, current-case statement, all other text, options and
answer keys are unchanged. Original order and option mapping are fixed,
intentionally not re-expanded here.

## Estimands and predictions

Primary exploratory contrast: normal outcome accuracy I−L in the fresh
run. The historical v0.5.2→v0.5.4 comparison motivates, not replaces, this
fresh replication. Secondary contrasts:

- P−L: change associated with period/sentence segmentation.
- I−P: explicitly conditional version vs segmented default.
- W−L, W−P: alternative explicit condition wording.
- W−I: change from if to when on identical scaffold.

For each contrast also report reversal and overall outcome accuracy and
normal/reversal condition interaction. Positive target-minus-reference
accuracy delta means improvement. Each matched family must have all eight
eligible outcome choices (4 wordings × 2 current conditions), then resample
parent families stratified by domain (2,000 replicates). The 20 parent
families are not 400 independent problems. Intervals are exploratory and
not multiplicity-adjusted. All condition means, invariant/cause/accuracy,
eligible denominators and paired transitions are separately reported.

Interpretation:
- If I and W improve while P remains near L, evidence favors explicit
  conditional framing relative to these default-statement controls.
- If P improves too, sentence segmentation contributes; the specific if
  wording is not necessary for improvement.
- If only I improves, investigate specific lexical/semantic differences.
- If L is already high in the fresh run, the historical effect did not
  reproduce in this run; investigate runtime or other replication factors.

Reversal accuracy is a control; a narrowed gap caused by degraded reversal
accuracy is not an improvement. The design does not establish hidden model
states, general reasoning ability, or exact single-token causal mechanisms.
This is an exploratory experiment on already observed families. Further
counterbalanced presentation, new templates, and independent models are
required for broader claims.

## Run on local Ollama (PowerShell in github/)

    python -m ssaom syntax-run --directory examples/syntax-test-400 --output-dir syntax-run-ministral --model ministral-3:8b --max-new 10
    python -m ssaom syntax-run --directory examples/syntax-test-400 --output-dir syntax-run-ministral --model ministral-3:8b
    python -m ssaom syntax-report --directory examples/syntax-test-400 --run-dir syntax-run-ministral --output syntax-ministral.md --json-output syntax-ministral.json

All 400 new prompts are interleaved by a seed-17 randomized schedule.
Each case's four variants use the same generation seed. Temperature 0,
num_ctx 4096, num_predict 128, default thinking setting. Each prompt is a
separate generation request. Same settings/model/digest/output directory
on resume. Do not selectively repair truncation. The run manifest and
original observation ledger support re-scoring. No prior run logs required.
For another local model, choose its actual Ollama tag and a distinct run
directory. Run a single writer per directory.

To rebuild the deterministic dataset:

    python -m ssaom syntax-build --source-dir examples/framing-test-400 --directory syntax-rebuilt

The two author-supplied v0.5.5 aggregate reports are bundled in results/v055; raw ledgers are not included. Code MIT; data CC BY 4.0;
author SSAOM project. New tasks adapt the v0.5.3 source and reproduce the
specified historical L/I prompts.
