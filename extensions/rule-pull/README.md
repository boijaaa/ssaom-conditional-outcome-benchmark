# Rule-pull extension

A separate follow-up to v1.0.0. It is **not** one of the nine frozen configurations and is not included in their row, request or report counts.

## Question

When a model picks the wrong outcome, what is it pulled toward: the rule written as the exception, the rule listed first, the content of an action, or option A?

v0.5.8 already found more exception choices when the exception was listed first. There, which side was called the exception was fixed within each family. Here it is crossed within each theme, together with rule order, A/B position, and which action belongs to high fear.

- 12 new themes, 384 questions per model and rule form.
- Direct rules say "if the fear level is 0.50 or higher". Negated rules say "if it is not the case that the fear level is below 0.50".
- Temperature 0, context 4096, prediction budget 128.

## Results

| Model | Rules | Outcome | Pull toward the exception | Pull toward the first-listed rule |
|---|---|---:|---:|---:|
| Qwen3 4B Instruct 2507 (Q4_K_M) | direct | 328/384 | +0.20 [+0.16, +0.24] | -0.09 [-0.15, -0.04] |
| Qwen3 4B Instruct 2507 (Q4_K_M) | negated | 198/384 | +0.42 [+0.34, +0.50] | -0.05 [-0.10, +0.00] |
| Ministral 3 8B | direct | 384/384 | 0.00 | 0.00 |
| Ministral 3 8B | negated | 318/384 | +0.14 [+0.07, +0.20] | +0.22 [+0.15, +0.29] |

A pull is a mean of +1/-1 choices: 0 is no lean, +1 is always. Brackets are 95% bootstrap intervals over the 12 themes.

- Qwen3 4B leaned toward the exception under both rule forms, in all 12 themes each time.
- Qwen3 4B's 198/384 on negated rules is near chance for a two-option question (52%). Its discrimination score, the same +1/-1 mean for following the stated rule, was +0.03 [-0.01, +0.07]. This average hides a split: it was correct in 145/192 cases when high fear meant the action that brings a reply, and in 53/192 when high fear meant the action that brings no reply. The errors are therefore not uniform guessing.
- In the same run, Qwen3 4B also leaned toward the action that brings no reply: +0.30 [+0.25, +0.36], in all 12 themes. Under direct rules this lean was +0.04 [+0.00, +0.08], and for Ministral 3 8B on negated rules it was -0.01 [-0.11, +0.08].
- Ministral 3 8B made no errors on direct rules. On negated rules it leaned toward the first-listed rule. None of its 8 errors with the normal rule first went to the exception, so +0.14 is not treated as evidence of a separate exception bias.
- The cause question was answered correctly in all 1,536 cases, including when the outcome was wrong.

The direction for Qwen under direct rules and for Ministral under negated rules was predicted before those runs. The other two runs were added afterwards to complete the table.

## Not established

- These are two specific model builds that differ in size and quantization. One English template and one numeric threshold were used.
- Rules starting with "If instead" are slightly unnatural when listed first, which may add errors.
- Three of the four runs had more errors when high fear meant the no-reply action. This was noticed afterwards and needs its own test.
- The cause of Qwen3 4B's lean toward the no-reply action was not isolated. It may come from how those actions are worded rather than from their bringing no reply, and needs a test with different wording.
- Irrelevant sad or angry sentences shifted some answers in an earlier set of 12 themes, but the average shift was about zero in 12 new themes. That data is not included.
- The [reports](reports) (in Japanese) are as produced by the author's local runs. Raw response logs are not included, so the scores cannot be recomputed here.

## Run

```bash
python extensions/rule-pull/ssaom_pull.py --model qwen3:4b-instruct-2507-q4_K_M --scope direct
python extensions/rule-pull/ssaom_pull.py --model qwen3:4b-instruct-2507-q4_K_M --scope negated
```

`build_pull_tasks.py` regenerates `pull_tasks.jsonl`. It reads the fear-update coefficients from a local copy of [hoho-consciousness-engine](https://github.com/boijaaa/hoho-consciousness-engine). The gold answers follow only from the rules stated in each question.

The files in this directory are covered by the repository's [MIT License](../../LICENSE).
