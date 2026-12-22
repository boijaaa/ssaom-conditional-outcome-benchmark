# SSAOM: Conditional Outcome Selection Under Linguistic Framing

**Consolidated exploratory research report — v1.0.0, 2026-12-23**

## Abstract

SSAOM Conditional Outcome Benchmark is a synthetic, controlled
closed-choice instrument for evaluating invariant retention, identification
of relevant conditions, and case-specific outcome selection. Local
evaluations on Ministral-3:8B and Qwen3:4B-Instruct-2507-Q4_K_M show that
logically matched prompts can yield different outcome choices under
changes in framing, scope, discourse markers and rule order. Large
syntax effects in the original case set do not generalize uniformly
to other cases. In a 12-family design, logically equivalent negated
expressions substantially reduced outcome accuracy for both models.
Correct externally supplied truth values improved negated-case
performance, more strongly for Qwen; Ministral also retained incorrect
outcomes despite correctly reported rules. Ninety-six exact prompt
anchors per model had identical binary correctness across three runs.
These results characterize observable, model- and task-specific
behavior, not hidden causal mechanisms or a general measure of
intelligence. The original affective-over-mapping motivation is broader
than this benchmark; affect, praise and private thinking summaries
are not measured by these closed-choice results.

## 1. Scope and provenance

The release package contains nine dataset configurations, 4,148 task
rows and 3,656 distinct exact prompt strings. These totals include
related variants, repeated anchors and the unevaluated extension of
the marker design. They are not counts of independent problems.
The project author ran models locally; one baseline report is a
transcribed aggregate, the other thirteen are machine-generated
aggregates. There are no bundled original raw model-response ledgers.
The offline integration checks dataset manifests, report identities,
counts, hashes and report-derived anchor consistency. It cannot
independently establish that all original responses were collected or
recompute all metrics from text. No new model calls were made for
v0.6.0 or v1.0.0 and no LLM weights were trained.

Reported fresh completed requests total **5,296**: 3,248 Ministral
and 2,048 Qwen. Count the v0.5.3 symmetric run only (legacy counts
already present in v0.5.2) and the v0.5.4 A/B/C pilot only (D reused
from v0.5.3). Do not add reference responses a second time. Exact
prompt repetitions across fresh runs are counted as new generation
requests, not independent problems. All other scope/arm-specific
denominators are retained in source reports. Both model digests are
identified in the JSON. The matched experiments used temperature 0,
context 4096, budget 128, seed 17 and default thinking.

## 2. Evaluation

The benchmark uses binary choices for three fields: invariant
(unchanged record/constraint), cause (relevant deciding variable),
and outcome (rule-implied result). Cause is variable identification,
not a test of whether a predicate is true. v0.5.9 additionally requests
the truth of each physical rule and the applied rule index. Accuracy
is based on typed, structured public outputs; invalid/missing values
are separately tracked, with eligible and strict-completed metrics.
The original equal-weight symbolic reward is a known-answer verifier,
not a neural reward model learned from human preference data.
Rules and gold choices are generated with explicit symbolic semantics;
independent human semantic review remains pending. Normal and reversal
refer to the applicable labeled branch, not objective event novelty.
The conditional reopening label is a normal-condition binary outcome
error proxy, not a directly observed internal reopening event.

## 3. Findings by experiment

| Release | Question | Reported comparison |
|---|---|---|
| 0.5.1–0.5.2 | Baseline and order/option swaps | Ministral v052 normal outcome 91/200 vs reversal 200/200. |
| 0.5.3 | Symmetric explicit framing | Normal 91/200 → 195/200 (+52 pp); reversal remains 200/200. |
| 0.5.4 | Normally/Instead on explicit rules | 299/300 new A/B/C outcomes; 100 reused neutral references correct. |
| 0.5.5 | Four syntax renderings | Normal legacy→if: Ministral 21/50→50/50; Qwen 46/50→50/50. |
| 0.5.6 | New domains and predicates | Legacy→if normal effect +6 pp vs +10 pp (Ministral vs Qwen); original large Ministral effect does not generalize in magnitude. |
| 0.5.7 | Negation, syntax, role and order | Both-direct→both-negated: −32.81 pp vs −36.46 pp. |
| 0.5.8 | Branch-specific marker and negation | Both-negation interaction −25.00 pp vs −14.58 pp; exception choice changes with Normally and order. |
| 0.5.9 | Added truth/rule responses and checked cues | Negated outcome improvement with truth cue +20.83 pp vs +35.42 pp relative to probe. |

See individual protocols and original reports in results/v052–v059.
The interventions are not all equivalent token edits: scope, sentence
segmentation, length and discourse pragmatics may covary. Neither
marker nor explicit conditional syntax universally improves outcome
selection. In the v0.5.7 complete 12-parent cohort the if effect
was −7.81 pp for Ministral and +3.13 pp for Qwen.
In v0.5.8 the complete marker-parent cohort (12 vs 11) shows that
Normally increases measured exception selection +16.67 and +3.41 pp,
and Instead +0.00 and −3.41 pp. Exception-first presentation increases
exception choice +33.33 and +18.18 pp. Role labels are preassigned
analysis labels when both markers are absent; role and rule position
are not assumed to be equivalent to cognitive salience.

### Side-negation outcomes, both markers on (v0.5.8)

| Scope | Ministral | Qwen |
|---|---:|---:|
| Direct | 43/48 | 43/48 |
| Normal only | 44/48 | 38/48 |
| Exception only | 37/48 | 36/48 |
| Both negated | 26/48 | 24/48 |

The difference-in-differences for adding both negations is −25.00 pp
(95% parent bootstrap −37.50 to −14.58) and −14.58 pp (−25.00 to −2.08).
Both intervals are exploratory and not adjusted for multiple tests.

## 4. Final predicate–outcome dissociation

The final experiment used 96 exact frozen prompts, each collected in
four arms: original baseline, additional truth/branch response fields
(probe), verified truth cue, and verified applicable-rule cue. Cues are
externally provided correct intermediate answers; they intentionally
simplify the task and differ in wording/length, not interventions on
hidden cognition.

| Arm | Ministral outcome | Qwen outcome |
|---|---:|---:|
| Baseline | 69/96 (71.88%) | 67/96 (69.79%) |
| Probe | 68/96 (70.83%) | 76/96 (79.17%) |
| Truth cue | 74/96 (77.08%) | 93/96 (96.88%) |
| Branch cue | 72/96 (75.00%) | 92/96 (95.83%) |

In the probe, correct truth pairs: 41/96 and 45/96; correct applied
rules: 64/96 and 58/96; correct outcomes: 68/96 and 76/96. Correct
outcomes can coexist with incorrect reported intermediate
judgments: 35/55 and 33/51 outcomes were correct among incorrect
truth pairs. Both models followed their reported rule in 72/96 cases.
These are concurrent observable answers; do not infer temporal order
or hidden reasoning from their disagreements.

| Truth cue condition | Ministral direct | Ministral negated | Qwen direct | Qwen negated |
|---|---:|---:|---:|---:|
| Probe | 42/48 | 26/48 | 47/48 | 29/48 |
| Truth cue | 38/48 | 36/48 | 47/48 | 46/48 |
| Branch cue | 39/48 | 33/48 | 48/48 | 44/48 |

Negated truth cue minus probe +20.83 pp (95% parent bootstrap
+12.50 to +29.17) and +35.42 pp (+25.00 to +45.83). Direct
cases are not improved by the truth cue in this design.
Overall truth cue minus probe +6.25 pp (−1.04 to +13.54)
and +17.71 pp (+11.46 to +23.96). For Ministral, 22/93 outcomes
are wrong despite correct reported rule in the truth-cue arm; Qwen
3/96. This supports distinguishing predicate reports, selected
rule reports and final outcomes as separate metrics, not claiming
a proven causal pathway or model-level capacity diagnosis.

## 5. Repeated prompt agreement

The same 96 I prompts, facts, order, marker/scope and answer mapping
were used in v0.5.7, the v0.5.8 shared anchor panel and v0.5.9
baseline. Matching author-supplied case correctness records shows
96/96 agreement across all three runs for each model: Ministral
69 always correct, 27 always wrong; Qwen 67 always correct,
29 always wrong. This indicates reproducible binary outcome errors
on these prompts/settings; no claim of identical response text,
general deterministic inference or independence across repeats.

## 6. Limitations and conclusion

- Synthetic cases, two model configurations, limited scenario and
  predicate coverage, and related families prevent population claims.
- Prompt semantics are defined by the generator. Independently judged
  linguistic equivalence, ambiguity, and difficulty are not established.
- Most later paired intervals use 12 parent families, domain-stratified
  bootstrap resampling; exploratory and unadjusted for multiple contrasts.
  Prompt-wise Wilson intervals are descriptive and ignore repeated-family
  dependence. Do not average variants/arms into a single leaderboard score.
- Raw response ledgers unavailable; aggregate audit and frozen dataset
  validation are not independent replication or peer review.
- No claim of novelty over published literature is made here; this
  report documents the conducted experiments, not a systematic related
  work review. No measures of internal thought or affect.
- The v0.5.4 extension remains unevaluated; no follow-up run required
  for release. Reviewed and unreviewed datasets are not conflated.

**Conclusion:** SSAOM provides a controlled diagnostic instrument for
observable sensitivity to conditional framing, especially dissociation
among predicate reports, branch reports and outputs. The useful unit
is a matched contrast and its error pattern, not a global model ranking.
This experiment series is closed at v0.5.9. v0.6.0 consolidated artifacts; v1.0.0 packages the same evidence, results and limitations for distribution and citation; further inference is not required for users
to inspect or publish this package.
