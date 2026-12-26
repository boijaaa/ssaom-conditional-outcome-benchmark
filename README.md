# SSAOM Conditional Outcome Benchmark

**v1.0.0 · Controlled evaluation of conditional outcome selection**

SSAOM (Structural Salience and Affective Over-Mapping) is an exploratory benchmark for measuring whether a language model retains explicitly stated constraints, identifies the relevant deciding variable, and selects the outcome implied by the current condition. Matched prompt variants vary conditional framing, discourse markers, rule order and logically equivalent negation.

The benchmark measures **observable answers**, not hidden reasoning, emotion, intelligence or an internal causal mechanism.

**Dataset:** [Hugging Face — boijaaa/ssaom-conditional-outcome-benchmark-v1](https://huggingface.co/datasets/boijaaa/ssaom-conditional-outcome-benchmark-v1)

> **Can you inspect or edit model weights?** This benchmark finds places where only the wording changed but the answer broke. It cannot say where in the weights they come from. The strongest candidates, the ones that did not hold up, and untested research questions are in [OPEN_EDGES.md](OPEN_EDGES.md). Please take any of them.

## What is included

- 9 frozen evaluation configurations: 4,148 dataset rows and 3,656 distinct exact prompt strings.
- 14 archived aggregate reports covering 5,296 reported completed local generation requests from two quantized model configurations.
- Python generators, schema-aware scorers, resumable local Ollama runners, offline integration, and unit tests.
- [Research report (English)](RESEARCH_REPORT.md) · [研究報告書 (日本語)](RESEARCH_REPORT.ja.md) · [Full Japanese guide](README.ja.md) · [Historical protocols and commands](HISTORY.md)

These are related prompt variants and repeated anchors, not 4,148 independent reasoning problems. The full marker extension was not evaluated. The original response ledgers are not included.

## Choose a configuration

| Configuration | Rows | Design |
|---|---:|---|
| default | 100 | Normal/reversal baseline |
| diagnostic_v052 | 400 | Rule order and option position |
| framing_v053 | 400 | Symmetric conditional wording |
| markers_v054 | 1,200 | Marker ablation (300 newly evaluated in pilot) |
| syntax_v055 | 400 | Four syntax forms |
| generalization_v056 | 400 | New domains and predicate types |
| interaction_v057 | 384 | Crossed syntax, negation, order and truth |
| salience_v058 | 480 | Marker and side-negation panels |
| dissociation_v059 | 384 | Truth/branch probes and assisted conditions |

See [configuration map and scoring guide](BENCHMARK.md) for the exact local paths, evaluation conventions and assisted arms.

> **Before reading the scores: some fields can be answered without understanding the passage.**
> - **`invariant`, all nine configurations (4,148/4,148 rows):** picking the option that shares more words with the passage is always correct.
> - **`outcome`, `default` through `syntax_v055` (2,500/2,500 rows):** finding the current case's sentence in the rules and copying the outcome written after it is always correct.
>
> A high score on these does not show understanding. To compare models, use `outcome` in `generalization_v056` through `dissociation_v059` (1,648 rows, where that sentence never appears in the rules) or the separate [echo-free](extensions/echo-free/README.md) set. In `dissociation_v059`, keep the arms that supply hints separate. Other shortcuts have not been ruled out.

## Quick start

Python 3.10 or later. Run from the repository root.

```bash
python -m ssaom consolidate --directory . --output consolidated_results.json
python -m unittest discover -s tests -v
```

This is an **offline** verification of the archived dataset manifests and report-derived counts; no model inference is required. The optional fitting module requires NumPy. To run a fresh benchmark with your own model, use the protocol commands in [HISTORY.md](HISTORY.md).

The companion dataset is organized into the nine configurations above. Send only each row's `prompt` to the model; use `gold_answers` and `response_schema` (where supplied) only for local scoring. Do not include the answer key in the model input.

## Selected reported findings

| Matched contrast | Ministral-3:8B | Qwen3:4B Instruct |
|---|---:|---:|
| Original normal cases, legacy → explicit if (v055) | 21/50 → 50/50 | 46/50 → 50/50 |
| New-domain normal cases, legacy → explicit if (v056) | 45/50 → 48/50 | 41/50 → 46/50 |
| Direct → logically equivalent negated scope (v057) | −32.81 pp | −36.46 pp |
| Negated-case probe → externally supplied truth (v059) | 26/48 → 36/48 | 29/48 → 46/48 |

The original large wording effect did not generalize uniformly. Correct intermediate cues improve some conditions but do not establish the cause of a model's hidden computation. The cue arms intentionally simplify the task and must be reported separately. The two local model configurations are not a general leaderboard.

## Extension: rule-pull

A separate 384-question follow-up, outside the nine frozen configurations and their counts, crosses which side is written as the exception with rule order and A/B position. Qwen3 4B leaned toward the exception under direct (+0.20) and negated (+0.42) rules, in all 12 themes each time. Its negated-rule accuracy was near chance overall (198/384), and it also leaned toward the action that brings no reply (+0.30, cause not isolated). Ministral 3 8B made no errors on direct rules and leaned toward the first-listed rule on negated ones (+0.22). See [extensions/rule-pull](extensions/rule-pull/README.md) for the full table and limitations.

## Extension: echo-free

A reworked version of the default 100 questions, outside the nine frozen configurations and their counts. In the default set, 46 prompts state a change and forbid it in the same sentence, and every current case repeats a rule condition word for word, so copying alone solves all 100. The 192 new questions (48 themes) remove both problems. In a re-run of the default 100, every invariant error fell in those 46 prompts; on the new set both models answered `invariant` correctly in 192/192. Rules with an ordinary "not" lowered outcome accuracy from 82 to 66 of 96 (Qwen3 4B) and from 84 to 75 of 96 (Ministral 3 8B). Raw responses are included. See [extensions/echo-free](extensions/echo-free/README.md).

## Extensions: negation and one-way rules

Four smaller follow-ups on the same two models (negation-trace uses Qwen3 4B only), outside the nine frozen configurations and their counts. Each page lists its limits.

| Extension | Question | Result |
|---|---|---|
| [one-way](extensions/one-way/README.md) | Is "if P then Q" read as an equals sign, and what does negation change? | With negation in both the rule and the fact, the models say the rule applies even when the words differ ("not red" / "not blue"): 46/48 and 45/48, against 0/48 without negation. |
| [on-paper](extensions/on-paper/README.md) | Does writing out numbered premises repair this? | The error disappears (18/24 → 0/24 in both), but the correct answer is reached only 5/24 and 0/24 times. |
| [two-maps](extensions/two-maps/README.md) | Given two notes that cannot both be true, do the models average them? | No (0/24 in both). They usually keep one note and drop the other without saying so (19/24 and 21/24). |
| [negation-trace](extensions/negation-trace/README.md) | Where inside Qwen3 4B do negated rules go wrong? | Not located. One weak lead did not reproduce on echo-free. |

Counts are given as Qwen3 4B, then Ministral 3 8B.

## Limitations and intended use

- Public, synthetic English tasks with correlated families and variants; unsuitable as secret held-out test data.
- Known-answer symbolic grading, not neural reward-model training.
- No independent human wording-equivalence review; some contrasts have only 12 parent families.
- Exploratory, unadjusted intervals; report per-configuration/arm denominators. Avoid pooling all tests or ranking models from unequal conditions.
- One transcribed and thirteen machine-generated author-supplied aggregates; the offline integration does not independently recompute raw responses.
- No measurements of affective language or private thinking summaries in these closed-choice evaluations.

## Citation and licenses

Please cite **SSAOM project (2026), SSAOM Conditional Outcome Benchmark, v1.0.0**. See [CITATION.cff](CITATION.cff) and [CITATION.md](CITATION.md). Software: [MIT](LICENSE). The nine frozen benchmark datasets: [CC BY 4.0](DATASET_LICENSE.md). See the [change log](CHANGELOG.md) for version provenance.
