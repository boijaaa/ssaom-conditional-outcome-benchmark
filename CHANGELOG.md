# Changelog

## Unreleased
- Warn in both READMEs that `invariant` can be answered by word overlap in all nine configurations (4,148/4,148) and that `outcome` can be answered by copying in the first five (2,500/2,500). No question, result, score or version number changed.
- Link the one-way, on-paper, two-maps and negation-trace extensions from both READMEs, and turn the extension paths in the Japanese README into links. No data, scores or version number changed.
- Add the separate two-maps extension (`extensions/two-maps`): 168 questions with two notes that may conflict, a runner, reports and raw responses for two models. Neither model averaged the two notes; both usually kept one and dropped the other. The nine frozen configurations, 14 archived reports and version number are unchanged.
- Add the separate on-paper extension (`extensions/on-paper`): one-way round 2 questions answered four ways (288 questions), with a runner, reports and raw responses for two models. It tests trait 5 of the one-way checklist, now marked absent in both models. Update the one-way page accordingly; the checklist is unchanged.
- Add a second run of one-way round 2 for both models (`v2-rerun-*`). 10 and 4 of 528 answers changed; the verdicts did not.
- Correct an overstatement in the one-way README and `OPEN_EDGES`: for opposites in round 3, errors appeared in every option position, but two of the six model-position cells (Qwen3 4B with A, 5/16; Ministral 3 8B with C, 7/16) were below half. No question, response, report, count or version number changed.
- Add the raw pilot and round 2 responses of both models to the one-way extension, so all six reports can now be rebuilt from raw responses. Splitting round 2 by option position leaves its main result unchanged: with negation on both sides, both models were wrong more than half the time in every position. No question, report or version number changed.
- Add the raw round 3 responses of both models to the one-way extension (`extensions/one-way/answers`) with tests that rebuild the two reports from them. Correct the reading of one result: for unrelated words, most of Qwen3 4B's errors follow a lean toward option C, so that finding now stands for Ministral 3 8B only. No question, report or version number changed.
- Add three rounds of questions to the one-way extension (`extensions/one-way`, 64 + 528 + 576), with runners, a generator, a checker, tests and six author-supplied reports for two models. Both models said a negated rule applied to a negated fact about a different word. Traits 1 and 2 of the checklist are marked present; 3–5 are untested. Add this as edge 4 in `OPEN_EDGES.md`. The nine frozen configurations, 14 archived reports and version number are unchanged.
- Add the separate one-way extension page (`extensions/one-way`): a checklist for "hoho logic", fixed before the next run, and pilot counts for two models. The nine frozen configurations, 14 archived reports and version number are unchanged.
- Add the separate negation-trace extension (`extensions/negation-trace`): two Colab notebooks used for the first tests of proposals A and B, and their printed results. The nine frozen configurations, 14 archived reports and version number are unchanged.
- Add `OPEN_EDGES.md` and `OPEN_EDGES.ja.md`: wording effects found so far, including one that shrank on new topics, and untested research questions for people who can inspect weights. Link them from the READMEs. No data, scores or version number changed.
- Record in `OPEN_EDGES.md` first tests on Qwen3 4B: proposal A was not supported, and a simple form of proposal B gave a weak lead that did not reproduce on echo-free. Also record its lean toward option B on negated `interaction_v057` prompts.
- Add the separate echo-free extension (`extensions/echo-free`): 192 questions reworking the default 100, a runner, checks, reports and raw responses for two models, and a raw re-run of the default 100. The nine frozen configurations, 14 archived reports and version number are unchanged.
- Add the separate rule-pull extension (`extensions/rule-pull`): questions, runner and four author-supplied reports. The nine frozen configurations, 14 archived reports and version number are unchanged.
- Document in the rule-pull results that Qwen3 4B's negated-rule accuracy is near chance overall, and its lean toward the no-reply action. Scope the Japanese report's "no further measurement" statement to v1.0.0. No data or scores changed.

## 1.0.0 — 2026-12-23
- Formal distribution package: concise benchmark guide, citation metadata, explicit dataset-license scope, release inventory, and archival upload instructions.
- Preserve all nine frozen task configurations and all 14 aggregate reports byte-for-byte from v0.6.0.
- No new model inference, retraining, gold-label change or empirical finding.

## 0.6.0
- Offline integration of the v0.5.1–v0.5.9 dataset and report archives; exact-anchor replay summary; English and Japanese research reports.

## 0.5.1–0.5.9
See [historical record](HISTORY.md) and [research report](RESEARCH_REPORT.md) for each experiment, version and its limitations.
