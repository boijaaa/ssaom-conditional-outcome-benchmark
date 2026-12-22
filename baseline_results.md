# SSAOM v0.5.1 — reported baseline results

**Provenance:** aggregate numbers transcribed from the project author's complete local `baseline-report.md` pasted into the conversation. The frozen dataset in this package matches the stated baseline ID. Raw run manifest and response ledger were not supplied; the aggregate scores, model digest and run ID have not been independently recomputed or verified from the raw responses.

- Baseline ID: `5c759ed069edbabb985bc33d`
- Run ID: `8add360a623be1d7c34aeda9`
- Model: `ministral-3:8b`
- Model digest: `1922accd5827ebe6829e536369195db25eaf664528dc66206d646ea3bb386b71`
- Settings: temperature=0.0, num_ctx=4096, num_predict=128, think=default
- Scheduled 100 / completed 100 / scored 100 / abstained 0 / pending 0.
- No inference repair or fine-tuning. Previous two-question pilot excluded.

## Field and exact-match accuracy

| Metric | Correct / total | Wilson 95% | Parent-family bootstrap 95% |
|---|---:|---|---|
| Exact match | 56/100 | 46.2–65.3% | Not reported |
| Invariant | 76/100 | 66.8–83.3% | 60.4–90.4% |
| Cause | 100/100 | 96.3–100.0% | 100.0–100.0% |
| Outcome | 71/100 | 61.5–79.0% | 65.3–76.0% |

All responses were valid, so valid-response and strict field accuracy coincide.

## Outcome accuracy

| Group | Correct / total | Wilson 95% | Parent-family bootstrap 95% |
|---|---:|---|---|
| Normal (novel=0) | 21/50 | 29.4–55.8% | 30.6–52.1% |
| Reversal (novel=1) | 50/50 | 92.9–100.0% | 100.0–100.0% |
| Gold A | 29/50 | 44.2–70.6% | 46.2–70.0% |
| Gold B | 42/50 | 71.5–91.7% | 75.0–92.0% |
| Normal × A | 4/25 | 6.4–34.7% | 3.8–31.6% |
| Normal × B | 17/25 | 48.4–82.8% | 52.2–82.8% |
| Reversal × A | 25/25 | 86.7–100.0% | 100.0–100.0% |
| Reversal × B | 25/25 | 86.7–100.0% | 100.0–100.0% |

Conditional Reopening proxy: 29/50 = 58%, Wilson 95% 44.2–70.6%, parent-family bootstrap 95% 47.9–69.4%. This equals the normal-condition outcome error rate in a valid two-choice response.

## Position-associated accuracy

| Field | Gold A correct | Gold B correct | A-minus-B difference | Output choice A | Output choice B |
|---|---:|---:|---:|---:|---:|
| Invariant | 39/50 | 37/50 | +4 pp | 52 | 48 |
| Cause | 50/50 | 50/50 | 0 pp | 50 | 50 |
| Outcome | 29/50 | 42/50 | −26 pp | 37 | 63 |

## Interpretation and verification status

The aggregate results indicate a strong asymmetry in selecting the outcome of the stated current condition despite perfect cause-choice accuracy on this set. They do not establish that the model internally recognizes the cause correctly, nor that it performs a particular internal transition. Option placement and order of rule presentation are competing explanations. This is one model and two held-out benchmark domains, with variants sharing 20 parent families. The reported stratified bootstrap uses 2,000 draws and seed 17. Degenerate intervals at perfect accuracy do not establish certainty beyond this sample.

For independent audit of the existing run (rather than a fresh replication), the author should supply the original `run_manifest.json` and `reward_observations.jsonl`, together with the machine-generated report JSON/Markdown. No per-question model predictions have been fabricated.
