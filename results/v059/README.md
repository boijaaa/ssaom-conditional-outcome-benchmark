# Historical project-author v0.5.9 dissociation results

Two original local-run aggregate JSON reports are preserved byte-for-byte.
Both use dataset 7bb4296cc9e8f639ec0b81b7, temperature 0, context 4096,
prediction budget 128, default thinking, seed 17. Both completed 384/384
OK responses. Raw observation ledgers are not bundled.

| Arm | Ministral outcomes | Qwen outcomes |
|---|---:|---:|
| Baseline | 69/96 | 67/96 |
| Probe | 68/96 | 76/96 |
| Truth cue | 74/96 | 93/96 |
| Branch cue | 72/96 | 92/96 |

Both models have all outcomes eligible. Ministral truth-cue arm has
one ineligible applied-rule answer; core metrics remain eligible.
In the probe, truth-pair accuracy is 41/96 vs 45/96, applied rule
64/96 vs 58/96, outcome 68/96 vs 76/96. Both have 72/96 outcomes
consistent with their own reported rule. Six-field exact is 32/96
vs 42/96. With correct truth supplied, truth pair is 95/96 vs 94/96,
applied rule 93/95 vs 96/96, and outcome 74/96 vs 93/96.
Among valid correctly reported rules in that arm, 22/93 Ministral
and 3/96 Qwen outcomes are wrong. With the branch cue, 21/93 and
4/96 outcomes are wrong among correct rule answers.

| Outcome contrast (pp; common 12 complete parents) | Ministral | Qwen |
|---|---:|---:|
| Probe minus baseline | −1.04 | +9.38 |
| Truth cue minus probe | +6.25 | +17.71 |
| Branch cue minus probe | +4.17 | +16.67 |
| Truth cue minus probe, both-negated | +20.83 | +35.42 |
| Truth cue minus probe, direct | −8.33 | 0.00 |

The bootstrap 95% intervals for truth cue minus probe overall are
−1.04 to +13.54 pp and +11.46 to +23.96 pp. For both-negated cases
they are +12.50 to +29.17 and +25.00 to +45.83 pp.
See the source JSON for paired transitions, all intervals and strict
sensitivity. These are prompt interventions, not identified latent
causal stages; truth and rule cues intentionally simplify the task.

All 96 v0.5.9 baseline outcome correctness values match v0.5.8, and
the same exact v0.5.7 subset. Three-run agreement 96/96 per model
(Ministral 69 always right, 27 always wrong; Qwen 67 always right,
29 always wrong). No new model evaluation after v0.5.9.
