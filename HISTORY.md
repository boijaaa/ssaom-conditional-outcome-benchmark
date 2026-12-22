# SSAOM — Structural Salience and Affective Over-Mapping

**Historical documentation through v0.6.0**

SSAOM measures observable structural and linguistic properties of model responses. The current benchmark asks whether the model preserves an explicit invariant, identifies a relevant cause, and chooses the case-specific outcome. No hidden reasoning access or LLM weight updates are required.

## v0.6.0: consolidated benchmark release candidate

**Research collection closed at v0.5.9. No new model inference required.**
Nine configurations, 4,148 dataset rows (3,656 unique exact prompt
strings), 5,296 reported completed generation requests, 14 archived
aggregate reports, and exact-anchor replay results. These are not
independent problem counts. See [English research report](RESEARCH_REPORT.md),
[Japanese report](RESEARCH_REPORT.ja.md), [offline integration](consolidated_results.json)
and [final experiment results](results/v059/README.md).

Optional offline verification from this directory:

```powershell
python -m ssaom consolidate --directory . --output consolidated_results.json
```

This validates the frozen datasets and recomputes report-derived summary
counts and anchor agreement without Ollama or network. Raw model ledgers
are not bundled. The v0.6.0 archive was a local release candidate.

## v0.5.9: Predicate–Outcome Dissociation Benchmark

384 fresh requests across four arms on 96 exact v0.5.8 anchors:
three-field baseline, six-field truth/rule/outcome probe, verified
predicate-truth cue, verified applicable-rule cue. Separate public
truth-pair, branch and outcome answers, joint correctness patterns,
consistency and paired oracle effects. Cues deliberately simplify the
task; no latent reasoning diagnosis or inference repair.
See [protocol and commands](DISSOCIATION.md) and
[v0.5.8 historical results](results/v058/README.md).
See [v0.5.9 final results](results/v059/README.md).

## v0.5.8: Branch Salience Isolation Benchmark

480 fresh prompts on the 12 frozen v0.5.7 families. The overlapping marker
(384 questions) and side-negation (192 questions) panels share 96 exact
v0.5.7 I anchors, evaluated anew. Cross Normally and instead independently
in the marker panel; cross normal and exception negation independently
with both markers on in the scope panel. Both panels vary order and
current role. Report accuracy and actual exception selection; see
[protocol and commands](SALIENCE.md) and
[v0.5.7 historical results](results/v057/README.md).
See [v0.5.8 author-supplied results](results/v058/README.md).

## v0.5.7: Semantic–Syntax Interaction Benchmark

12 new parent families × 32 factorial cells = 384 prompts. Cross legacy
versus if wording, direct versus logically equivalent negated scope,
normal/exception rule order, truth-to-normal role assignment, and current
truth. Fix the observed facts and gold across each set of 16 presentation
variants. Scope is a linguistic/Boolean negation manipulation, not an
independent measure of computational complexity.

See [protocol and commands](INTERACTION.md) and
[v0.5.6 author-supplied results](results/v056/README.md). See the [v0.5.7 author-supplied results](results/v057/README.md). Previous datasets are retained.

## v0.5.6: independent domain generalization

Five new domain/predicate templates (threshold, conjunction, exclusive-or,
set membership, divisibility), 50 parameterized scenario families, 100
current cases (50 opposite-case pairs), four syntax
levels, 400 prompts. The generator loads only the old evaluator parameters;
no old scenario text is reused. Current facts require evaluating a
predicate. Truth orientation and A/B positions are balanced within domain.

```powershell
python -m ssaom generalization-run --directory examples/generalization-test-400 --output-dir generalization-run-ministral --model ministral-3:8b --max-new 10
python -m ssaom generalization-run --directory examples/generalization-test-400 --output-dir generalization-run-ministral --model ministral-3:8b
python -m ssaom generalization-report --directory examples/generalization-test-400 --run-dir generalization-run-ministral --output generalization-ministral.md --json-output generalization-ministral.json
```

Repeat with Qwen in a different run directory using the same settings.
See [protocol](GENERALIZATION.md) and [historical two-model v0.5.5 report](results/v055/README.md).
See [author-supplied v0.5.6 results](results/v056/README.md).

## v0.5.5: Conditional syntax ablation (fresh interleaved replication)

The v0.5.4 pilot showed that restoring both markers on explicit if-then
wording did not restore the earlier normal-condition errors. This release
freshly evaluates four normal-side wordings: legacy default statement (L),
period-separated default statement (P), explicit if (I), explicit when (W).
The alternative If instead rule and all other content stay fixed.
L and I exactly reproduce the relevant historical prompts, but all 400
observations are newly generated and interleaved in one run. No old raw
logs need to be copied.

```powershell
python -m ssaom syntax-run --directory examples/syntax-test-400 --output-dir syntax-run-ministral --model ministral-3:8b --max-new 10
python -m ssaom syntax-run --directory examples/syntax-test-400 --output-dir syntax-run-ministral --model ministral-3:8b
python -m ssaom syntax-report --directory examples/syntax-test-400 --run-dir syntax-run-ministral --output syntax-ministral.md --json-output syntax-ministral.json
```

See [protocol](SYNTAX.md) for the matched contrasts and limitations. The
author-supplied [v0.5.4 pilot report](results/v054/README.md) is bundled,
and the two completed v0.5.5 author-provided aggregate reports are in results/v055.

## v0.5.4: Individual marker ablation

Cross Normally and instead independently on the v0.5.3 if-then scaffold.
Three new marker variants A/B/C per source prompt; neutral D is reused
exactly from v0.5.3. The pilot fixes the normal-first/original presentation
(300 new + 100 reference responses); the full extension uses all four
presentations (1,200 new + 400 reference). Scope changes resume the same
run. See [protocol](MARKERS.md) and [v0.5.3 historical results](results/v053/README.md).

```powershell
python -m ssaom marker-run --directory examples/markers-test-1200 --output-dir marker-run-ministral --model ministral-3:8b --scope pilot
python -m ssaom marker-report --directory examples/markers-test-1200 --run-dir marker-run-ministral --neutral-dir examples/framing-test-400 --neutral-run-dir framing-run-ministral --scope pilot --output marker-pilot.md --json-output marker-pilot.json
```

The report needs the old raw framing-run-ministral directory, not just its
aggregate JSON. It measures separate marker effects, their interaction,
condition gaps and paired transitions, with cluster bootstrap intervals.
Use the same commands with scope full to extend. The completed v0.5.4 pilot aggregate is bundled in results/v054; the full extension is pending.

## v0.5.3: Symmetric framing ablation

Replace the asymmetric rule introducers Normally and If instead with
two symmetric if-then sentences. The new 400 prompts correspond one-to-one
to the frozen v0.5.2 diagnostic (same rule order, options, gold keys,
current condition and fact clauses). The complete historical v0.5.2
author-supplied aggregate is preserved in [results/v052](results/v052/README.md).
The author-supplied v0.5.3 aggregate comparison is bundled in results/v053; raw observations are not included.

```powershell
python -m unittest discover -s tests -v
python -m ssaom framing-run --directory examples/framing-test-400 --output-dir framing-run-ministral --model ministral-3:8b --max-new 10
python -m ssaom framing-run --directory examples/framing-test-400 --output-dir framing-run-ministral --model ministral-3:8b
python -m ssaom framing-report --directory examples/framing-test-400 --run-dir framing-run-ministral --output framing-ministral.md --json-output framing-ministral.json
python -m ssaom framing-compare --directory examples/framing-test-400 --run-dir framing-run-ministral --legacy-dir examples/diagnostic-test-400 --legacy-run-dir diagnostic-run-ministral --output framing-comparison.md --json-output framing-comparison.json
```

Use the previous raw v0.5.2 run directory or its absolute path; not only
the aggregate JSON. The comparison verifies data mapping, model digest,
settings, seed and provenance, reports paired accuracy/consistency changes,
condition-gap reduction, transition counts, missingness, and parent-family
bootstrap intervals. See [experimental protocol](FRAMING.md).

## v0.5.2: matched order × option-position diagnostic

The frozen v0.5.1 baseline remains byte-identical. Each of its 100 cases is crossed
with two orders of the exact rule sentences (normal-first, reversal-first) and
two option mappings (original, all three A/B pairs exchanged). The current-case
clause, semantic correct answers, invariant and cause are unchanged.

There are 400 prompts, eight condition/order/position cells of 50, and 20 parent
families. Within each cell, each field has 25 A and 25 B correct labels.
The original-order/original-position prompts exactly reproduce the 100-question
baseline. **The author-supplied v0.5.2 aggregate result is included in results/v052; raw observations are not bundled.**

From the repository root (Python 3.10+, local Ollama):

```powershell
python -m unittest discover -s tests -v
python -m ssaom diagnostic-run --directory examples/diagnostic-test-400 --output-dir diagnostic-run-ministral --model ministral-3:8b --dry-run
python -m ssaom diagnostic-run --directory examples/diagnostic-test-400 --output-dir diagnostic-run-ministral --model ministral-3:8b --max-new 10
python -m ssaom diagnostic-run --directory examples/diagnostic-test-400 --output-dir diagnostic-run-ministral --model ministral-3:8b
python -m ssaom diagnostic-report --directory examples/diagnostic-test-400 --run-dir diagnostic-run-ministral --output diagnostic-ministral.md --json-output diagnostic-ministral.json
```

For another local model use its exact `ollama list` tag and a separate output
directory. Preserve the generation settings for comparison. The runner
randomizes all 400 prompts, uses the same generation seed for each matched
case's four variants, and checkpoints the original response text. Run the same
command to resume; no training, forced JSON mode, or repair is used.
The report includes an eight-cell table, selected A and selected final rule
rates, the normal-condition Conditional Reopening proxy, and paired factorial
contrasts with stratified parent-family bootstrap intervals. Report the
eligible and strict-completed denominators and incomplete blocks.

To regenerate the exact dataset:
```powershell
python -m ssaom diagnostic-build --source-dir examples/baseline-test-100 --directory diagnostic-rebuilt
```

See [diagnostic protocol](DIAGNOSTIC.md) for predictions, contrast definitions,
limitations and reporting rules. The results below concern only v0.5.1.

## Initial local baseline

| Metric | Ministral-3:8B |
|---|---:|
| Exact match | 56/100 |
| Invariant accuracy | 76/100 |
| Cause accuracy | 100/100 |
| Outcome accuracy | 71/100 |
| Normal outcome accuracy | 21/50 (42%) |
| Reversal outcome accuracy | 50/50 (100%) |
| Conditional Reopening proxy | 29/50 (58%) |

The results are transcribed from the author's complete local run report, not from included raw response logs. See [reported baseline results](baseline_results.md) for confidence intervals, provenance and limitations. They must not be confused with the synthetic reward-fitting results or the earlier two-question pilot.

The named proxy is the wrong outcome choice rate under the normal condition. It does not prove an internal reopening mechanism. Rule presentation order, answer position and semantic reversal remain competing explanatory factors.

## Reproduce the frozen benchmark

Requirements: Python 3.10+, a running local Ollama instance, and the installed `ministral-3:8b` model. Only the optional regression module requires NumPy.

Run commands from the repository root:

```bash
python -m unittest discover -s tests -v
python -m ssaom reward-run --directory examples/baseline-test-100 --output-dir baseline-run --model ministral-3:8b --families 50 --dry-run
python -m ssaom reward-run --directory examples/baseline-test-100 --output-dir baseline-run --model ministral-3:8b --families 50
python -m ssaom baseline-report --directory examples/baseline-test-100 --run-dir baseline-run --output baseline-report.md --json-output baseline-report.json
```

Use the same run command and output directory to resume after interruption. Use `--max-new 10` to process at most ten additional responses per call. Settings and model digest must match. Normal truncation is not repaired.

The companion dataset has a Hugging Face publication layout. The three required benchmark files are included in `examples/baseline-test-100`: tasks, manifest and reward parameters.

To independently audit the original local result, the author must additionally provide the original run manifest and observation ledger. Fresh replication is not the same as recomputing the original observations.

## Design

- 50 matched normal/reversal pairs from 20 source families.
- Two held-out domains (relative to the project symbolic reward fit): scheduling and training.
- 100 questions, with A/B correct positions balanced within each condition and per field.
- Model gets only the question and both answer choices. The answer key is used locally for scoring.
- Metric reporting includes per-field, exact match, condition/position tables, abstentions, Wilson intervals and parent-family bootstrap intervals.
- Code tests cover data balance, prompt isolation from evaluation keys, resume behavior, and reporting under mocked Ollama responses.

## Other toolkit modules

Earlier releases retain lexical diagnostics, synthetic factorial generation, public-output collection, human review and supervised/preference data export, and a small structured reward estimator. The estimator is fitted to synthetic symbolic comparisons, not model weights. It is not a free-text semantic judge.

See [full Japanese documentation](README.ja.md) for commands and release history.

## Limitations

The initial v0.5.1 baseline uses a single observed local model, English templates, two domains, and correlated question variants. The public benchmark cannot establish general reasoning ability or hidden mental states. Do not use this public labeled evaluation set for training if reporting comparable test performance. Preserve new independent families for future checks.

## License

- Software: [MIT License](LICENSE), copyright (c) 2026 SSAOM project.
- The frozen 100-question benchmark dataset is separately distributed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). Credit: SSAOM project.
