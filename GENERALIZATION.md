# SSAOM v0.5.6: Independent Domain Generalization

## Motivation

In v0.5.5, explicit conditional wording (if/when) improved outcome
selection under the normal case in both tested local models, but the
large default-versus-alternative asymmetry occurred only in Ministral.
The source benchmark had 20 parent families, limited to scheduling
and training. Repeated derivatives of those scenarios do not demonstrate
generalization. The next test uses new synthetic domain and predicate
templates rather than adapting past cases.

## New task families

| Domain | Predicate (true vs complement) | Example facts |
|---|---|---|
| manufacturing_inspection | integer >= threshold vs below | width 29 mm vs threshold 30 mm |
| archive_eligibility | both requirements present vs at least one missing | one approval present, one record missing |
| display_routing | exactly one active indicator vs both/neither | one lamp inactive and the other active |
| catalog_classification | code in a specified set vs not in the set | current code B22; allowed B12, B15, B19 |
| ticket_number_routing | integer divisible by k vs not divisible | ticket 13, divisor 2 |

These five names are excluded from the old generated test, validation and
train domain names (scheduling, training, support, laboratory, logistics,
narrative, project). The generator does not read any old task records; it
loads only the existing reward parameter file. Ten parameterized scenarios
per domain yield 50 parent/paired families, each containing two opposite
current cases and four wording variants. The logical forms are related
(e.g. XOR is a special Boolean predicate), not 50 distinct operators.

Structured rules and facts are provided in families.jsonl. The evaluator
determines predicate truth from the facts before choosing the semantic
outcome. Numeric threshold boundaries, both/neither Boolean cases,
membership/nonmembership, and multiples/nonmultiples are explicitly
represented. The current-case text describes the underlying observations
instead of simply repeating a branch sentence.

The normal-side predicate orientation (true vs false) is five each per
domain. The true predicate is not always the preferred/default branch.
Correct A/B labels are independently balanced 5/5 for each field within
domain, current condition and wording level. Paired cases share the
invariant and causal mechanism, with complementary outcome truth and
answer labels. All four syntax levels for a case keep its option order,
facts and meaning-level answer key fixed.

## Wording intervention

| Level | Normal branch |
|---|---|
| L | Normally, P; then X. |
| P | Normally, P. Then X. |
| I | Normally, if P, then X. |
| W | Normally, when P, then X. |

The alternative rule is always If instead Q, then Y. Both P and Q denote
complementary predicates (P here is a logical metavariable, not the
P wording level). Context includes a separate fixed record label
invariant and says only the stated decision facts determine the result.
Cause options include the actual decision criterion and an unrelated
alternative. Outcome choices are both defined routing/display outcomes.

There are 5 domains × 10 scenarios × 2 current conditions × 4 syntax
levels = 400 new prompts. Normal-first order is fixed so it can be
compared with v0.5.5. Prompting uses the identical A/B JSON response
protocol and v0.5.1 symbolic verifier/reward parameters. No answer,
metadata, family ID, or gold label is sent to the model—only prompt text.
No weights are trained or repaired.

## Evaluation

Primary exploratory contrast: normal-condition I−L (explicit if minus
legacy default-statement syntax) on the 50 new paired families. Secondary
contrasts include W−L, P−L, I−P, W−I, W−P, and current-condition interactions.
The analysis requires all eight outcome-eligible cells of a matched family
for complete-family contrasts and reports eligible-pair transitions across
all available matched prompts. Report both raw cell accuracies and family
contrast denominators. Stratify parent-family bootstrap by domain (2,000
replicates); all intervals descriptive/exploratory and not adjusted for
multiple secondary tests. Domain-specific results have only 10 families;
their intervals should not be overinterpreted.

Cross-model, cross-domain replication is evidence of sensitivity to the
specified wording/structure intervention, not evidence of a universal
internal mechanism. Conceptual generalization beyond these templates is
not established by 400 correlated variants. The new templates are
automatically generated and symbolically checked, not independently
human-validated. In particular default-statement and explicit conditional
phrasing may invite different interpretations, punctuation changes more
than a single causal token, and when can carry temporal presuppositions.
Human review and future held-out templates are appropriate before treating
ambiguous legacy prompts as unequivocal logical failures.

## Running both models

PowerShell from github/:

    python -m ssaom generalization-run --directory examples/generalization-test-400 --output-dir generalization-run-ministral --model ministral-3:8b --max-new 10
    python -m ssaom generalization-run --directory examples/generalization-test-400 --output-dir generalization-run-ministral --model ministral-3:8b
    python -m ssaom generalization-report --directory examples/generalization-test-400 --run-dir generalization-run-ministral --output generalization-ministral.md --json-output generalization-ministral.json

    python -m ssaom generalization-run --directory examples/generalization-test-400 --output-dir generalization-run-qwen --model qwen3:4b-instruct-2507-q4_K_M
    python -m ssaom generalization-report --directory examples/generalization-test-400 --run-dir generalization-run-qwen --output generalization-qwen.md --json-output generalization-qwen.json

The same command resumes each separate run. All 400 prompts are new
responses per model, in randomized seed-17 order, fixed matching per-case
seeds, temperature 0, 4096 context, 128 prediction tokens. No prior logs
need copying. Raw ledgers enable re-scoring. No actual v0.5.6 measurements
are included. Use the model tags installed locally.

Rebuild the frozen dataset (design seed 29):

    python -m ssaom generalization-build --reward-dir examples/syntax-test-400 --directory generalization-rebuilt --seed 29

The same seed generates the same artifacts. A different seed changes
orientation/label assignment, not the five template families themselves;
do not count different seeds as independent new problem families.

Code MIT; synthetic dataset CC BY 4.0; author SSAOM project.
