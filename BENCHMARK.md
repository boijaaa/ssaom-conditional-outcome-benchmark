# Using the benchmark

## Frozen configurations and paths

All configurations use the test split; dataset identifiers and SHA-256 hashes are in [consolidated_results.json](consolidated_results.json). The data are public and labeled; avoid training on them if reporting comparable test performance.

| Hugging Face config | Local folder under examples | Protocol |
|---|---|---|
| default | baseline-test-100 | [Historical baseline](HISTORY.md) |
| diagnostic_v052 | diagnostic-test-400 | [Diagnostic](DIAGNOSTIC.md) |
| framing_v053 | framing-test-400 | [Framing](FRAMING.md) |
| markers_v054 | markers-test-1200 | [Markers](MARKERS.md) |
| syntax_v055 | syntax-test-400 | [Syntax](SYNTAX.md) |
| generalization_v056 | generalization-test-400 | [Generalization](GENERALIZATION.md) |
| interaction_v057 | interaction-test-384 | [Interaction](INTERACTION.md) |
| salience_v058 | salience-test-480 | [Salience](SALIENCE.md) |
| dissociation_v059 | dissociation-test-384 | [Dissociation](DISSOCIATION.md) |

Each folder contains `tasks_test.jsonl` and the corresponding manifest and reward parameters. Use the exact row schema and protocol for the selected configuration. Compare results only on matched prompts and settings.

## Minimal local inspection (no model)

```python
import json
from pathlib import Path

path = Path("examples/diagnostic-test-400/tasks_test.jsonl")
row = json.loads(path.read_text(encoding="utf-8").splitlines()[0])
print(row["prompt"])
# Only for the evaluator, NOT the model:
print(row["gold_answers"])
```

The three core answers are A/B choices: `invariant`, `cause`, and `outcome`. Exact match requires all three. Per-field and exact-match denominators must distinguish eligible responses from all completed responses; do not silently drop invalid answers. Use the protocol's scorer rather than guessing answer extraction. The baseline reward is the arithmetic mean of the three correct/incorrect indicators.

The v059 probe and assisted prompts also request two Boolean truth values and the physical rule index. Use their typed response schemas. Report baseline, probe, truth cue, and branch cue as separate arms. The last two intentionally provide correct intermediate information. The v054 full extension contains unevaluated cases.

## Reporting

Record the dataset configuration and manifest identifier, model name and exact revision/digest, decoding settings, input/output budget, invalid/abstained counts, scoring method and family-level uncertainty where available. Report per-field and exact-match accuracy, condition and position breakdowns; give counts as well as rates. Respect correlated variants and repeated anchors. One overall number across all nine datasets is not a recommended score.

## Reproduction

The original report archive is author-supplied. Run the offline consolidation command to check report identities and dataset manifests. Original raw response ledgers were not supplied. Fresh independent model runs are optional and are distinct from auditing the original raw observations.
