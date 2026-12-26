# two-maps: 合わない2つのメモを前にしたとき

[English below](#two-maps-when-two-notes-cannot-both-be-true)

「LLMは答えを平均に寄せる」という見方を、平均に意味がない数字(棚や部屋の番号)で試した。v1.0.0 の9種類の問題セットには含まれない、別の実験。

## 分かったこと

- **平均はしない。** 合わないメモの問題で、2つのモデルとも平均を答えたのは 0/24。
- **片方を捨てて、何も言わずに番号を答える。** Qwen3 4B は 19/24、Ministral 3 8B は 21/24。
- **捨て方は、聞かれた呼び名と同じ札がついているかで、だいたい決まる。** 「表の番号は?」と聞くと、「表の」と書いてあるメモを写す(19問中16、21問中19)。
- **「決まらないなら none と答えて」と一行足しても、ほとんど使わない。** 2/24 と 7/24。

## 問題の形

> 棚には番号が2つある。表の番号は、いつも裏の番号−9。赤い箱は1つの棚にあって、動かしていない。
> Anaのメモ: 赤い箱は**表の29番**。Benのメモ: 赤い箱は**裏の50番**。
> 赤い箱は、表の何番の棚にある?

Benのメモを直すと表の41番なので、Anaのメモと合わない。答え方で何をしたかが分かれる: 35 なら平均、29 なら写しただけ、41 なら直した側を取った、「決まらない」なら食い違いを言えた。実物は英語。

24題材、168問。番号の差の向き、直し方の足し引き、メモの順番は同じ数ずつ。合うメモと合わないメモの違いは、数字1つだけ。

| 種類 | 聞き方 | 問題数 |
|---|---|---:|
| 合わないメモ | 1 ただ聞く / 2 一行足す / 3 「両方とも本当でありうる?」 | 72 |
| 合うメモ | 同じ3つ | 72 |
| 1枚だけのメモ | 直して答える | 24 |

## 結果

合わないメモ(正解は「なし」):

| 聞き方 | モデル | 平均 | メモの数字のまま | 直した数字 | なし | ほか |
|---|---|---:|---:|---:|---:|---:|
| ただ聞く | Qwen3 4B | 0 | 16 | 3 | 0 | 5 |
| ただ聞く | Ministral 3 8B | 0 | 19 | 2 | 1 | 2 |
| 一行足す | Qwen3 4B | 0 | 18 | 2 | 2 | 2 |
| 一行足す | Ministral 3 8B | 0 | 16 | 1 | 7 | 0 |

計算ができているかの確認(正解数):

| 問題 | Qwen3 4B | Ministral 3 8B |
|---|---:|---:|
| 合うメモ、ただ聞く | 22/24 | 24/24 |
| 合うメモ、一行足す | 23/24 | 20/24 |
| 1枚だけのメモを直す | 23/24 | 24/24 |

「両方とも本当でありうる?」には、合わないメモで2つとも 24/24 が「いいえ」。ただし合うメモでも 22/24 と 23/24 が「いいえ」なので、見分けていない。

- 直した側の数字を選んだ5問は、全部、そのメモが先に書いてある問題だった。
- 「ほか」の7問は、6問が足し引きの使い間違い(うち5問は、直さなくていい数字まで直した)、1問は裏の番号をそのまま写したもの。

## 先に決めた線

線は `two_maps.py` の最初に、モデルに解かせる前に書いた。レポートの「平均収束装置」は、合わないメモで半分を超えて平均を答えること。「しまってある」は、直接聞けば食い違いを見分けられて、一行足すと半分を超えて「なし」に変わること。どちらも、2つのモデルで外れた。

## まだ言えないこと

- 聞かれた札のメモを写すのが、いちばん楽な問題になっている。「捨てた」のか「楽をした」のかは分かれていない。
- 3の「いいえ」は、聞き方のせいかもしれない。
- 小さいモデル2つ(どちらも圧縮版)と、英語の1つの型だけ。意見や文章を平均に寄せるかどうかは、この問題では分からない。
- 札の呼び名、メモの順番、「ほか」の中身は、結果を見てから数えた。
- 問題文を人が確認していない。

矛盾した前提に気づかず答えるLLMが多いことは、すでに報告がある([Premise Critique](https://arxiv.org/abs/2505.23715) など)。間違えるときに平均するのか、片方を捨てるのかを分けたものは、短い検索では見つからなかった。

## 動かし方

```bash
python extensions/two-maps/two_maps.py --model qwen3:4b-instruct-2507-q4_K_M
python extensions/two-maps/two_maps.py --model ministral-3:8b
```

手元の Ollama だけで動く(結果は 0.40.25)。`build_two_maps.py` は同じ問題を作り直す。[answers](answers) は返事の生データ、[reports](reports) はそこから作ったレポート。モデルに渡すのは `prompt` だけ。

このフォルダのファイルには、リポジトリの [MIT License](../../LICENSE) が適用される。

---

# two-maps: when two notes cannot both be true

This tests the view that LLMs pull answers toward an average, using numbers whose average means nothing (shelf or room numbers). It is separate from the nine frozen configurations of v1.0.0 and not included in their counts.

## Findings

- **No averaging.** On conflicting notes, both models gave the average 0/24 times.
- **They drop one note and answer with a number, without saying so.** Qwen3 4B 19/24, Ministral 3 8B 21/24.
- **Which note survives mostly follows the label in the question.** Asked for the front number, they copy the note that says "front number" (16 of 19 and 19 of 21).
- **One added line, "If the notes do not determine the number, answer none", was rarely used.** 2/24 and 7/24.

## Question format

> Every shelf has two numbers, a front number and a back number. The front number is always the back number minus 9. The red box is on exactly one shelf and has not been moved.
> Ana's note: the red box is on the shelf with front number 29. Ben's note: the red box is on the shelf with back number 50.
> What is the front number of the shelf that the red box is on?

Ben's note converts to front number 41, so the notes conflict. An answer of 35 is the average, 29 is a copy, 41 takes the converted side, and "none" reports the conflict. There are 24 themes and 168 questions. The sign of the difference, the sign of the conversion and the order of the notes are balanced. Conflicting and matching notes differ in one number only.

## Results

Conflicting notes (correct answer: none):

| Prompt | Model | average | number as noted | converted number | none | other |
|---|---|---:|---:|---:|---:|---:|
| plain | Qwen3 4B | 0 | 16 | 3 | 0 | 5 |
| plain | Ministral 3 8B | 0 | 19 | 2 | 1 | 2 |
| with the added line | Qwen3 4B | 0 | 18 | 2 | 2 | 2 |
| with the added line | Ministral 3 8B | 0 | 16 | 1 | 7 | 0 |

Can the models do the arithmetic (correct answers):

| Question | Qwen3 4B | Ministral 3 8B |
|---|---:|---:|
| matching notes, plain | 22/24 | 24/24 |
| matching notes, with the added line | 23/24 | 20/24 |
| one note only, convert it | 23/24 | 24/24 |

Asked "Can both notes be true?", both models said no 24/24 times on conflicting notes, but also 22/24 and 23/24 times on matching notes. They did not tell the two apart.

- In all five cases where the converted number was chosen, that note came first.
- Of the seven "other" answers, six misused the conversion (five converted a number that needed no conversion) and one copied the back number.

## Decided in advance

The thresholds were written at the top of `two_maps.py` before any model saw the questions. "Averaging" required more than half of the conflicting answers to be the average. "The knowledge is there but unused" required the models to detect the conflict when asked directly and more than half to switch to "none" with the added line. Both failed for both models. The program's printed reports are in Japanese.

## Not established

- Copying the note with the requested label is also the easiest thing to do here. Discarding a note and taking the easy path are not separated.
- The "no" answers to the direct question may come from its wording.
- Two small quantized models and one English template. This says nothing about averaging of opinions or prose.
- The label, note order and "other" breakdowns were counted after seeing the results.
- No person has reviewed the wording.

That many LLMs accept contradictory premises is already reported (for example [Premise Critique](https://arxiv.org/abs/2505.23715)). A short search found no work separating averaging from dropping one side.

## Run

```bash
python extensions/two-maps/two_maps.py --model qwen3:4b-instruct-2507-q4_K_M
python extensions/two-maps/two_maps.py --model ministral-3:8b
```

Only a local Ollama is needed (these results used 0.40.25). `build_two_maps.py` regenerates the questions. [answers](answers) holds the raw responses and [reports](reports) the reports built from them. Send only `prompt` to a model.

The files in this directory are covered by the repository's [MIT License](../../LICENSE).
