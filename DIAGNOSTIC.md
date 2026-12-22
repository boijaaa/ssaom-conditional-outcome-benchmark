# SSAOM v0.5.2 diagnostic protocol

## Question

In the reported v0.5.1 local Ministral run, the normal-condition outcome accuracy
was 21/50, versus 50/50 under reversal. The 29/50 normal-condition errors can
equally be called the binary Conditional Reopening (CR) proxy. The observation
does not identify an internal mechanism. This diagnostic tests whether the
observed asymmetry depends on the order of the rules or the option mapping.

## Experimental design

| Factor | Levels | Held fixed |
|---|---|---|
| Current case | normal, reversal | paired semantic scenario |
| Rule order | normal-first, reversal-first | exact text of each rule, current-case statement |
| Option mapping | original, swapped | all option meanings and correct semantic answers |

Each previously frozen case appears in four variants. All three A/B pairs are
swapped together; the answer key is recomputed by a label permutation.
The two complete rule sentences are transposed verbatim; no current-case clause,
invariant, cause, or answer meaning is edited. The original-order/original-mapping
prompt exactly matches v0.5.1. All eight cells have 50 tasks, 25 of each correct
label per field, and 25 per domain. The 400 prompts are not independent:
there are 50 augmented normal/reversal families from 20 parents.

The v0.5.1 baseline is public, so this is a matched **diagnostic** of existing
items, not a new unseen test set. Do not train on these items and report scores
as unseen performance.

## Predictions (descriptive, before collecting v0.5.2 responses)

| Candidate explanation | Pattern consistent with it |
|---|---|
| Last-presented rule preference | normal accuracy rises and reversal accuracy falls when reversal comes first; high selected-last-rule rate |
| Semantic reversal preference | high reversal selection independent of rule order; condition gap persists |
| Option label/position dependence | selected-A or selected-B imbalance, or low semantic consistency across option swaps; marginal accuracy may cancel under balance |
| Current-case application weakness | error persists in a subset even after both manipulations; not uniquely identified by residual error |

These patterns can coexist. The manipulation also moves the words “Normally”
and “If instead” relative to their discourse context; it does not isolate
pure recency. A follow-up with neutral, symmetric rule wording is needed for a
stronger claim. Swapping all three field mappings together does not isolate
cross-field label effects from direct outcome-option effects.

## Collection and provenance

Use the unchanged dataset and record its manifest, the model tag/digest and
generation settings (temperature 0, context 4096, prediction budget 128,
default thinking setting, randomized order seed 17). Every prompt is a separate
Ollama generation request; no response history, answers, or evaluator metadata
are sent. Four variants of a baseline case use the same generation seed. Set
`--think off` only if the model supports it; keep that setting fixed in any
comparison, and use a new run directory. If truncations are frequent, report
them and rerun **all** tasks under an explicitly separate budget; do not mix
or selectively repair them. Use a single process per output directory.

Completed responses and truncations are terminal for a run; errors and unknown
stops can be retried by resuming. No empty or mock responses are real
measurements. A real run declares local Ollama provenance; unit-test fixtures
declare injected-test-client provenance. The software does not inspect hidden
thinking or update model weights. The report re-scores original public text
instead of trusting stored scores. Use the same model digest when resuming.

## Estimands

For each cell report invariant, cause, and outcome eligible accuracy,
strict-completed accuracy, exact match, reward and missingness. Recognized
A/B responses without extra JSON keys are eligible per field. Full exact
match and reward require all fields valid. Pending prompts are *not* counted
as completed. Wilson intervals are per-prompt descriptive intervals.

Let a,b,c,d be outcome-correct indicators for normal-first/original,
normal-first/swapped, reversal-first/original, reversal-first/swapped within a
current case. For each current condition:
- Order effect = (c+d-a-b)/2.
- Position effect = (b+d-a-c)/2.
- Order × position interaction = (d-c)-(b-a).
- Semantic consistency across option swap = ([a=b]+[c=d])/2.
- Semantic consistency across rule order = ([a=c]+[b=d])/2.

The main effects average across current conditions; condition interactions
subtract the normal effect from the reversal effect. The condition gap
compares reversal and normal accuracy across orders and mappings, and
separately in each combination. Interactions are differences of differences:
they can exceed ±100 percentage points.

For these paired contrasts use only families with all eight outcome choices
eligible, preserving matched normal/reversal cases. Report the count of
eligible blocks, and compare it with the planned 50. Bootstrap 95% percentile
intervals use 2,000 resamples of parent families stratified by domain, preserving
all available paired blocks. This is exploratory: no multiplicity adjustment,
no claim of generalization beyond the limited templates. If eligibility differs
by cell, complete-block estimates may be selective; inspect all cell denominators.

The CR proxy is normal-condition error among eligible outcome choices;
choosing the reversal semantic alternative is its equivalent under the binary
design. It is not an independent indicator of a hidden state. Label preference
is distinct from semantic selection: swapping labels preserves meaning only if
the selected letter is also swapped. Always-A can have a zero average accuracy
difference across swaps, but zero semantic consistency and 100% A selection.

## Data status

- v0.5.1: historical aggregate transcribed from the user's local report.
- v0.5.2: deterministic dataset and measurement code; author-supplied completed local aggregate now in results/v052; raw ledger not bundled.
- Test fixtures validate perfect, always-A, last-rule, semantic-reversal,
  malformed/truncated, and resumed behavior; their results are never benchmark scores.

Dataset ancestry: SSAOM project, SSAOM Conditional Outcome Benchmark v0.5.1
(CC BY 4.0); adaptation v0.5.2 changes presentation order and option labels.
Software: MIT.
