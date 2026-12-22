# SSAOM v0.5.8 — Branch Salience Isolation Benchmark

## Rationale

The v0.5.7 reports show large negative effects of negated scope in both
models and a stronger role/order interaction in Ministral. In particular,
Ministral chose the exception branch on 41/48 normal cases when the
exception-first presentation and both-negated scope were used (pooled
over L and I). The v0.5.7 experiment cannot distinguish normal-side
from exception-side negation. This release fixes syntax to explicit If
and tests those branch manipulations directly.

## Design

Reuse all 12 v0.5.7 parent families, three contexts and two Boolean
predicate types. Use a deterministic normal truth assignment selected
solely from frozen metadata: one AND and one XOR family per truth
orientation in each domain, balanced correct A/B positions globally
for each field within each factorial cell. Both opposite case facts
are tested. At fixed family/current facts the truth-to-outcome mapping,
answer options, gold and generation seed are unchanged.

The two overlapping panels isolate complementary factors at manageable
generation cost:

| Panel | Axes | Questions |
|---|---|---:|
| Marker | Normally on/off × instead on/off × both direct/both negated × order × current role | 384 |
| Scope | normal direct/negated × exception direct/negated × order × current role; both markers on | 192 |
| Shared | Both markers on, both scopes direct or both negated | 96 |

Union: 480 fresh prompts per model, 40 cells per parent, not a full
cross of all six factors. Both panels use the same 12 parent families.
The 96 shared cells are also exact v0.5.7 I prompts with the selected
truth assignments; these are new generations, never imported response
scores. The normal/exception labels are preassigned analysis labels
when markers are absent. Reversal is not an independent novelty score.

Normal sentence: "Normally, if P, then X." or "If P, then X."
Alternative sentence: "If instead Q, then Y." or "If Q, then Y."
In the marker panel the entire direct vs negated predicate form is
shared across the two branches; in the scope panel only one can be
negated. Negated form is the logically equivalent negation of the
other predicate. Order swaps the exact two sentences. Neither marker
nor negation manipulations establish a pure token-level causal effect
because wording length and discourse pragmatics also change.

## Run and report

From github directory:

```powershell
python -m ssaom salience-run --directory examples/salience-test-480 --output-dir salience-run-ministral --model ministral-3:8b
python -m ssaom salience-report --directory examples/salience-test-480 --run-dir salience-run-ministral --output salience-ministral.md --json-output salience-ministral.json
python -m ssaom salience-run --directory examples/salience-test-480 --output-dir salience-run-qwen --model qwen3:4b-instruct-2507-q4_K_M
python -m ssaom salience-report --directory examples/salience-test-480 --run-dir salience-run-qwen --output salience-qwen.md --json-output salience-qwen.json
```

Resume by rerunning the same command, optionally --max-new 10 for a
smoke collection or --dry-run for a no-inference validation. No old
raw logs necessary. Default settings temperature 0, context 4096,
prediction budget 128, seed 17, default thinking. Run manifests bind
data, model identity and settings. Randomized schedule, matched
fact-case seeds from v0.5.7; runtime nondeterminism not eliminated.

## Metrics and interpretation

Each response contains the three original closed-choice fields,
scored by the existing evaluator. Report eligible and strict completed
outcome accuracy and actual binary exception choice; selected last
rule is descriptive. Exception selection measures a preassigned
branch label, not cognition. Averaging choice across both applicable
branches yields 50% for a perfect model, not 100%.

The marker panel effects compare each marker off to on, shared scope
direct to negated (named normal_negated in that panel), and normal-first
to exception-first. Two-way difference-in-differences and per-marker
configuration effects on order, scope and role are included. N0I0
means neither marker; N1I1 means both. The scope panel compares each
side's negation, their interaction, and one-side-only versus all-direct
and versus each other. N indicates normal-negation, E exception-negation
in this panel (not Normally/Instead). Other axes are averaged within
parent. Positive choice contrasts mean more selection of the preassigned
exception; positive accuracy contrasts mean more correct answers.
'/level' entries are absolute rates, not differences. Except for
explicitly directed contrasts, differences are target minus reference.

Outcome contrasts require the full relevant panel eligible in each
parent. Strict completed sensitivity instead uses the full completed
panel and scores invalid outcomes as incorrect. Exception-selection
contrasts require eligibility; invalid output is not a branch choice.
Cohorts may differ across panels; 2,000 domain-stratified parent-family
bootstrap resamples, exploratory and unadjusted; only 12 clusters.
JSON includes 40 parent-cell outcome and choice indicators per family
for future matched model comparisons. Pooled overall accuracy uses
the 480 unique prompts and is not a balanced full-factorial estimate.

No observations for v0.5.8 are bundled. Independent human review is
pending. Scope effects on marker-absent asymmetric configurations
cannot be estimated in this design. Role assignment is fixed within
family and balanced across families, not independently crossed as in
v0.5.7. Do not infer an internal mechanism or population-general claim.
