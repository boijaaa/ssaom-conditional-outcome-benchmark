# Echo-free extension

A reworked version of the default 100 questions. It is a separate follow-up to v1.0.0: **not** one of the nine frozen configurations, and not included in their row, request or report counts. The original questions are unchanged.

## Why a new set

Reading the default 100 questions again, and running programs that do no reasoning on them, showed three weaknesses:

- **46 of 100 contradict themselves.** They state a change and forbid it in one sentence, for example "the venue team changes the agreed guest count and this condition must remain unchanged".
- **All 100 can be echoed.** The current case repeats one rule condition word for word. A program that finds the same sentence and copies the outcome written after it scores 100/100.
- **Wrong options give themselves away.** The correct invariant always appears in the passage and the wrong one never does.

| Method that does no reasoning | Default 100 | This set |
|---|---:|---:|
| outcome: find the current case's sentence in the rules | 100% | 50% |
| outcome: pick the rule sharing more words with the current case | 50% | 50% |
| outcome: always the usual rule / always the exception | 50% | 50% |
| outcome: always the first-listed rule / always A | 50% | 50% |
| invariant: pick the option mentioned in the passage | 100% | 50% |
| cause: pick the option mentioned in the passage | 80% | 49% |

`check_echofree.py` prints this table.

## What changed

- **48 themes written one by one**, instead of variants of two templates: which of two things comes first (16), a number against a limit (16), and a state worked out from given values, such as an expired pass or a full boat (16).
- **Questions come in pairs that differ only in the values of the current case** (times, dates, numbers, one weekday, one code or the order of three names). The correct outcome flips. Any fixed method that ignores the value gets exactly one of the two.
- **Each kind of mistake looks different in a pair.** Both right: the value and the rules were followed. One right: the answer did not move with the value. None right: the answer moved the wrong way. If a theme is both right with plain rules and none right with "not" rules, the values and the theme are the same, so only the "not" can have reversed it.
- **Every rule is an explicit "if"**, introduced as "Usual rule" or "Exception", which reads naturally in either order.
- **Each theme is asked with plain rules and with "not" rules.** "Not" rules use one ordinary "not" ("if the pass has not expired") rather than "it is not the case that".
- Which side is the exception, which rule comes first, which outcome belongs to which side, and every A/B position are balanced within each group of 16 themes and assigned by a fixed random seed.

48 themes x 2 rule forms x 2 cases = 192 questions. `outcome` is the main measure. `invariant` and `cause` check that the passage was read.

## Results

| Model | Rules | Outcome | Both right | One right | None right |
|---|---|---:|---:|---:|---:|
| Qwen3 4B Instruct 2507 (Q4_K_M) | plain | 82/96 | 34/48 | 14/48 | 0/48 |
| Qwen3 4B Instruct 2507 (Q4_K_M) | not | 66/96 | 22/48 | 22/48 | 4/48 |
| Ministral 3 8B Instruct 2512 (Q4_K_M) | plain | 84/96 | 37/48 | 10/48 | 1/48 |
| Ministral 3 8B Instruct 2512 (Q4_K_M) | not | 75/96 | 29/48 | 17/48 | 2/48 |

Methods that ignore the value get 48/96 and no pair fully right. The last three columns count pairs.

| Outcome by theme group | Qwen plain | Qwen not | Ministral plain | Ministral not |
|---|---:|---:|---:|---:|
| which comes first | 22/32 | 16/32 | 20/32 | 15/32 |
| number against a limit | 32/32 | 31/32 | 32/32 | 32/32 |
| state worked out from values | 28/32 | 19/32 | 32/32 | 28/32 |

- **The reading problem is gone.** Both models answered `invariant` correctly in 192/192. On the default 100 they scored 58 and 74 in the re-run below. `cause` was 188/192 for both.
- **"Not" rules lowered outcome accuracy in both models**: Qwen -16.7 points [-24.0, -9.4], Ministral -9.4 points [-16.7, -2.1]. Brackets are 95% bootstrap intervals over the 48 themes. The themes differ from v0.5.7, so the size cannot be compared with the drops reported there.
- **Skipping the word "not" does not explain most of the drop.** Of the themes fully right with plain rules, "not" reversed 2 of 34 (Qwen) and 1 of 37 (Ministral). More often the answer stopped moving with the value: 10 and 7 themes.
- **A third of the set is too easy for these models.** The number-against-a-limit themes show almost no errors, so the drop comes from the other 32 themes.
- **"Which comes first" is hard even with plain rules.** Errors there may come from comparing the two times, not from applying the rule. This set cannot separate the two.
- Ministral leaned toward the exception with plain rules, +0.21 [+0.10, +0.33]. With "not" rules Qwen leaned toward option A, +0.21 [+0.04, +0.38], and Ministral away from it, -0.19 [-0.35, -0.02]. These are 3 of 12 intervals, not adjusted for looking at several.

The questions and the reading rules in the reports were fixed before either model saw them. The breakdown of themes fully right with plain rules was added after the first 60 answers had been seen.

### Re-run of the default 100

The same setup first repeated the default 100, to see whether it matches the published runs.

| Correct out of 100 | Ministral published | Ministral re-run | Qwen published | Qwen re-run |
|---|---:|---:|---:|---:|
| invariant | 76 | 74 | 57 | 58 |
| cause | 100 | 100 | 100 | 100 |
| outcome | 71 | 73 | 93 | 92 |

The published Qwen numbers are the legacy form of v0.5.5, which has the same 100 prompts.

In the re-run, **every invariant error fell in the 46 contradictory prompts**: Ministral was right on 20/46 of them and Qwen on 4/46, while both were right on 54/54 of the others. The low invariant score on the default set therefore reflects its wording.

### Setup

Ollama 0.40.25 on a 4-core CPU machine; temperature 0, context 4096, prediction budget 128. The weights came from Docker Hub's `ai/` catalog: `ai/qwen3:4b-instruct-2507-q4_K_M` (sha256 `3605803b982c...`) and `ai/ministral-3:8b-instruct-q4_K_M` (sha256 `5dbc3647eb56...`), the latter with the default system message from its own chat template. They may not be the same files as in the v1.0.0 runs.

[answers](answers) holds every raw response, including the re-run. [reports](reports) (in Japanese) can be regenerated from them.

## Not established

- No person has reviewed the wording yet; it was checked by an AI assistant and by the programs here. Human accuracy is unknown, so a drop on "not" rules cannot be called a weakness that people do not share.
- One English passage structure and closed A/B answers. The 48 themes vary the content, not the form.
- The pairs show how an answer was wrong, not what happened inside the model.
- The questions and answers are public, so models trained later may have seen them.

## Run

```bash
python extensions/echo-free/ssaom_echofree.py --model qwen3:4b-instruct-2507-q4_K_M
python extensions/echo-free/ssaom_echofree.py --model ministral-3:8b
```

It needs a local Ollama and nothing else. A stopped run resumes with the same command. Every raw response is kept in `answers.jsonl`.

`build_echofree_tasks.py` regenerates `echofree_tasks.jsonl`. `check_echofree.py` solves all 192 questions again from the question text alone and compares the result with the stored answers.

The files in this directory are covered by the repository's [MIT License](../../LICENSE).
