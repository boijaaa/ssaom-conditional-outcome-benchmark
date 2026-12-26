# on-paper: 書き出すと、二重の否定はほどけるか

[English below](#on-paper-does-writing-it-out-untangle-double-negation)

[one-way](../one-way/README.md) のチェック表の特徴5「前提に番号をつけて書き出すと、正解する」を調べた。v1.0.0 の9種類の問題セットには含まれない、別の実験。

## 分かったこと

- **特徴5は、2つのモデルとも「なし」。** 番号つきで書き出させても、正解の「どちらもありうる」は Qwen3 4B で 5/24、Ministral 3 8B で 0/24。先に決めた線は 13/24 以上。
- **ただし、二重の否定で「当てはまる」と間違える崩れは消えた。** どちらも 18/24 → 0/24。残りは「起きない」で止まる。
- **番号のおかげではない。** 問題文に番号をつけて渡すだけでは変わらず(19/24 と 17/24)、「先に考えて」と言うだけでも崩れは 0/24 になった。

## 問題の形

one-way 2回目の24題材をそのまま使い、答えさせ方だけを4通りに変えた。24題材 × 3問 × 4通り = 288問。

| 答えさせ方 | 足した指示 |
|---|---|
| そのまま | なし(2回目と同じ文) |
| 番号をつけて渡す | 問題文の前提に、こちらで番号をつける |
| 先に考えて | "Think it through first." |
| 書き出させる | 前提を全部、番号つきで写してから、番号を使って考える |

## 結果

二重の否定で、ルールに当てはまらない問題(正解は「どちらもありうる」):

| 答えさせ方 | Qwen 起きる | Qwen 起きない | Qwen 正解 | Ministral 起きる | Ministral 起きない | Ministral 正解 |
|---|---:|---:|---:|---:|---:|---:|
| そのまま | 18 | 6 | 0 | 18 | 6 | 0 |
| 番号をつけて渡す | 19 | 5 | 0 | 17 | 7 | 0 |
| 先に考えて | 0 | 15 | 9 | 0 | 19 | 4 |
| 書き出させる | 0 | 18 | 5 | 0 | 24 | 0 |

否定なしで、ルールに当てはまらない問題(正解は「どちらもありうる」):

| 答えさせ方 | Qwen 起きない | Qwen 正解 | Ministral 起きない | Ministral 正解 |
|---|---:|---:|---:|---:|
| そのまま | 24 | 0 | 23 | 0 |
| 番号をつけて渡す | 23 | 0 | 21 | 0 |
| 先に考えて | 4 | **18** | 12 | 10 |
| 書き出させる | 10 | 14 | 22 | 2 |

足して24にならない分は、「起きる」と答えたものか、1,200トークンで切れて答えが読めなかったもの(2つのモデルで3問ずつ)。ルールに当てはまる問題は、どの答えさせ方でも2つとも 24/24 正解。

## どこで転ぶか

書き出させた返事では、ルールの写し間違いは1つもなかった。Ministral は正しく写したあと、使うときにルールを言いかえる。

- 写したルール: "**If** the keeper is not downstairs, the foghorn sounds."
- 次の段: "the foghorn sounds **only if** the keeper is not downstairs."

二重の否定の24問のうち14問で、「なら」(if)が「ときだけ」(only if)に変わっていた。矢印がイコールになるのは、読むときではなく使うときに見える。Qwen でこの言いかえがあったのは24問中1問で、多くは「ルールは当てはまらない。だから起きない」と進む。

## まだ言えないこと

- 「否定なしなら、先に考えるだけで Qwen の 18/24 が正解する」と「if が only if に変わる」は、結果を見てから気づいた。別の題材ではまだ確かめていない。
- 書かれた考えの文章が、答えを決めた本当の道筋だとは限らない。
- 「先に考えて」と「書き出させる」は、指示の長さも違う。
- 小さいモデル2つ(どちらも圧縮版)、英語の1つの型、24題材だけ。

考えさせると正解が増えること自体は、ここで見つかったものではない。

## 動かし方

```bash
python extensions/on-paper/on_paper.py --model qwen3:4b-instruct-2507-q4_K_M
python extensions/on-paper/on_paper.py --model ministral-3:8b
```

手元の Ollama だけで動く。判定の線は `on_paper.py` の最初に、モデルに解かせる前に書いた。`build_on_paper.py` は one-way 2回目の問題から同じ288問を作り直す。[answers](answers) は返事の生データ(書かせた文章も全部入っている)、[reports](reports) はそこから作ったレポート。モデルに渡すのは `prompt` だけ。

このフォルダのファイルには、リポジトリの [MIT License](../../LICENSE) が適用される。

---

# on-paper: does writing it out untangle double negation?

This tests trait 5 of the [one-way](../one-way/README.md) checklist, "gets it right when the premises are numbered and written out". It is separate from the nine frozen configurations of v1.0.0 and not included in their counts.

## Findings

- **Trait 5 is absent in both models.** Even when told to write out numbered premises, the correct answer, "either one is possible", was reached 5/24 times by Qwen3 4B and 0/24 by Ministral 3 8B. The threshold set in advance was 13/24.
- **The double-negation error itself disappeared.** Saying that the rule applies went from 18/24 to 0/24 in both models. The remaining answers stop at "it does not happen".
- **The numbers are not what helps.** Handing over a passage that is already numbered changed little (19/24 and 17/24), and "Think it through first" alone also brought the error to 0/24.

## Question format

The 24 themes of one-way round 2 are reused unchanged. Only the way of answering differs: 24 themes × 3 questions × 4 ways = 288.

| Way of answering | Added instruction |
|---|---|
| as is | none (same text as round 2) |
| numbered for the model | the premises in the passage are numbered |
| think first | "Think it through first." |
| write out | copy every premise as a numbered list, then use the numbers |

## Results

Negation in both the rule and the fact, rule does not apply (correct: either one is possible):

| Way of answering | Qwen happens | Qwen does not | Qwen correct | Ministral happens | Ministral does not | Ministral correct |
|---|---:|---:|---:|---:|---:|---:|
| as is | 18 | 6 | 0 | 18 | 6 | 0 |
| numbered for the model | 19 | 5 | 0 | 17 | 7 | 0 |
| think first | 0 | 15 | 9 | 0 | 19 | 4 |
| write out | 0 | 18 | 5 | 0 | 24 | 0 |

No negation, rule does not apply (correct: either one is possible):

| Way of answering | Qwen does not | Qwen correct | Ministral does not | Ministral correct |
|---|---:|---:|---:|---:|
| as is | 24 | 0 | 23 | 0 |
| numbered for the model | 23 | 0 | 21 | 0 |
| think first | 4 | **18** | 12 | 10 |
| write out | 10 | 14 | 22 | 2 |

Rows that do not add up to 24 include "happens" answers or responses cut off at 1,200 tokens (three per model). When the rule does apply, both models were correct 24/24 times in every condition.

## Where it goes wrong

No written-out response miscopied the rule. Ministral copies it correctly and then rewords it when using it:

- copied rule: "**If** the keeper is not downstairs, the foghorn sounds."
- next step: "the foghorn sounds **only if** the keeper is not downstairs."

In 14 of the 24 double-negation responses, "if" had become "only if". The arrow seems to turn into an equals sign when the rule is used, not when it is read. Qwen made this rewording in 1 of 24. It more often goes from "the rule does not apply" straight to "so it does not happen".

## Not established

- That thinking first lets Qwen answer 18/24 without negation, and that "if" turns into "only if", were noticed after seeing the results. Neither has been checked on other themes.
- The written reasoning is not necessarily the path that produced the answer.
- "Think first" and "write out" also differ in instruction length.
- Two small quantized models, one English template and 24 themes.

That reasoning before answering raises accuracy is not a new finding.

## Run

```bash
python extensions/on-paper/on_paper.py --model qwen3:4b-instruct-2507-q4_K_M
python extensions/on-paper/on_paper.py --model ministral-3:8b
```

Only a local Ollama is needed. The thresholds were written at the top of `on_paper.py` before any model saw the questions. `build_on_paper.py` rebuilds the 288 questions from one-way round 2. [answers](answers) holds the raw responses, including everything the models wrote, and [reports](reports) the reports built from them (in Japanese). Send only `prompt` to a model.

The files in this directory are covered by the repository's [MIT License](../../LICENSE).
