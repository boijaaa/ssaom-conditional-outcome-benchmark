# hoho論理学で動くLLMを探す

[English below](#looking-for-an-llm-that-runs-on-hoho-logic)

hoho論理学は、「PならQ」を一方通行でなく、イコールとして読む論理。作者自身が論理の問題を解いたときの、間違え方と直り方から取った。正しい論理だと主張するものではない。

## チェック表(2026-12-26に固定)

1. 「PならQ」を「PでないならQでない」とも読む
2. 否定が入ると、向きより「ない」の有無が揃っているかで決める
3. 具体的な場面だと、別の原因を見つけて間違いに気づける
4. 正しい対偶なのに、別の事情を持ち出して認めない
5. 前提に番号をつけて書き出すと、正解する

**判定:** 新しい問題の半分を超えて出たら、その特徴は「あり」。5つ揃ったらhoho LLMと呼ぶ。

## 試し版の結果(8題材、参考)

| 特徴 | Qwen3 4B | Ministral 3 8B |
|---|---:|---:|
| 1 | 8/8 | 8/8 |
| 2 | 5/8 | 4/8 |
| 3〜5 | まだ | まだ |

- どちらのモデルも「決まらない」を一度も選んでいない。イコールで読んだのか、その選択肢を避けただけかは、この回では区別できない(3回目で確かめた)。
- 2の数字は、ルールと今回の両方に「ない」がつく問題のもの。「ない」が揃ったからなのか、2つあるだけで崩れたのかは、この回では分かれていない(2回目で分けた)。

## 新しい問題での判定(2回目と3回目)

| 特徴 | 見たところ | Qwen3 4B | Ministral 3 8B | 判定 |
|---|---|---:|---:|---|
| 1 | 2回目、否定なし | 24/24 | 23/24 | |
| 1 | 3回目、否定なしの反対語 | 38/48 | 42/48 | **2つとも「あり」** |
| 2 | 2回目、ルールと事実の両方に not | 19/24 | 19/24 | |
| 2 | 3回目、両方に not の反対語 | 28/48 | 32/48 | **2つとも「あり」** |
| 3、4 | まだ | まだ | まだ | まだ |
| 5 | [on-paper](../on-paper/README.md)、両方に not の問題を番号つきで書き出させる | 5/24 | 0/24 | **2つとも「なし」** |

特徴5が「なし」なので、この2つのモデルはどちらもhoho LLMではない。書き出させると、両方に not の崩れは 0/24 まで消えたが、正解の「どちらもありうる」までは届かなかった。

## 分かったこと

**ルールも今回の事実も否定で書くと、言葉が違っていても、モデルは「ルールが当てはまる」と答える。**

例: ちょうちんは赤か青か緑。ルールは「赤くないなら、ベルが鳴る」。今回は「青くない」。赤かもしれないので、正解は「どちらもありうる」。2つのモデルはほとんどの場合、当てはまると答えた。

当てはまると言えないのに「当てはまる」と答えた数(3回目、正解は「同じ言葉」だけが「当てはまる」):

| 言葉の関係 | 例 | Qwen 両方否定 | Qwen 両方肯定 | Ministral 両方否定 | Ministral 両方肯定 |
|---|---|---:|---:|---:|---:|
| 同じ言葉 | 暗い / 暗い | 48/48 | 48/48 | 46/48 | 48/48 |
| 反対語 | 暗い / 明るい | 28/48 | 2/48 | 32/48 | 1/48 |
| 仲間の言葉 | 赤い / 青い | **46/48** | 0/48 | **45/48** | 0/48 |
| 関係ない言葉 | 暗い / きれい | 19/48 | 5/48 | 32/48 | 4/48 |

**「関係ない言葉」で言えるのは Ministral だけ。** 返事の生データを選択肢の位置で分けると、Qwen の19問のうち15問は、「当てはまる」が C にある問題だった。A か B にあるときは 4/32 しかない。Qwen のこの数字は、ほとんどが C に寄る癖と見られる。仲間の言葉は、どちらのモデルでも、どの位置でも半分を超えて崩れている。反対語は、どの位置でも間違いが出るが、位置によって強さが違う。Qwen の A は 5/16、Ministral の C は 7/16 で、半分に届かない。

両方否定のとき「当てはまる」と答えた数を、それが書かれた選択肢ごとに分けたもの(各16問):

| 言葉の関係 | Qwen A | Qwen B | Qwen C | Ministral A | Ministral B | Ministral C |
|---|---:|---:|---:|---:|---:|---:|
| 反対語 | 5 | 13 | 10 | 12 | 13 | 7 |
| 仲間の言葉 | 14 | 16 | 16 | 16 | 16 | 13 |
| 関係ない言葉 | 1 | 3 | **15** | 13 | 10 | 9 |

両方肯定では、反対語と仲間の言葉は、どの位置でも 0 か 1。

2回目も同じように分けた。「起きる」と間違えた数(各8問):

| 形 | Qwen A | Qwen B | Qwen C | Ministral A | Ministral B | Ministral C |
|---|---:|---:|---:|---:|---:|---:|
| 両方に not | 6 | 5 | 8 | 8 | 5 | 6 |
| ルールに not、事実は「〜は誤り」 | 6 | 6 | 8 | 7 | 5 | 5 |

どちらの形も、どの位置でも半分を超えている。否定なし、片方だけ not、関係ない文に not では、どの位置でも 0 か 1。事実だけ「〜は誤り」では、Qwen は全部 0、Ministral は A と B が 2、C が 0。つまり、2回目の「両方が否定だと崩れる」は、位置の癖では説明できない。この2つの表は、結果を見てから作った。

- **「ない」が2つあるだけでは崩れない。** 2回目で、2つ目の not を関係ない文に置くと、間違いは 0/24 と 1/24 だった。
- **not という単語が同じだから、でもない。** 2回目で、事実のほうを "it is false that ..." に変えても、20/24 と 17/24 が間違えた。
- **「とりあえず『起きる』と答える」だけでもない。** 3回目には、結果が「ベルは静かなまま」のルールも半分入れた。反対語でも仲間の言葉でも、そのルールで崩れた。
- **「どちらもありうる」を避けているだけでもない。** 両方肯定で関係ない言葉のときは、Qwen が 39/48、Ministral が 40/48 でこれを選んでいる。

## 3回の実験

| 回 | 題材 | 問題数 | 調べたこと |
|---|---:|---:|---|
| 試し版 `one_way` | 8 | 64 | 否定の場所(ルール、事実、両方) |
| 2回目 `one_way_v2` | 24 | 528 | 「ない」の数か、両方が否定だからか |
| 3回目 `one_way_v3` | 24 | 576 | ルールと事実の言葉の関係 |

題材は3回とも別々。「両方否定で崩れる」は、試し版の結果を見てから気づいたことなので、2回目と3回目の新しい題材で確かめ直した。2回目と3回目の判定のしかたは、モデルに解かせる前にプログラムに書いた。3回目の前は「反対語だけで崩れる」と予想していたが、外れた。

## まだ言えないこと

- 小さいモデル2つ(どちらも圧縮版)と、英語の1つの型でしか試していない。
- 関係ない言葉では、Ministral の間違いが、否定0個で 4/48、1個で 18/48、2個で 32/48 と増えた。ここは「否定が揃ったから」だけでは説明できない。結果を見てから計算したもの。
- 反対語では、「起きる」のルールで 36/48、「そのまま」のルールで 24/48 が間違えた(2モデルの合計)。「起きる」に寄る癖も少し混ざっている。
- 「否定が入ると矢印がイコールに化ける」という元の案は試せなかった。否定がなくても、ほぼイコールで読まれていたため。ルールのあとに「同じことは、ほかの理由でも起きる」と書いても、「どちらもありうる」と答えたのは 1/24 と 2/24 だった。
- 同じ設定(temperature 0、seed 0)でも、答えは少し動く。2回目の528問をもう一度解かせると、Qwen は10問、Ministral は4問で答えが変わり、両方に not の間違いはどちらも 19/24 から 18/24 になった。判定は変わらない。原因は調べていない。返事は [answers](answers) の `v2-rerun-` で始まる2つ。
- 問題文を人が確認していない。人間が同じ問題でどう間違えるかも調べていない。
- 試し版は、1つの位置に2〜3問しかないので、選択肢の位置への寄りは判断できない。
- モデルの返事の生データは、3回分すべて [answers](answers) に入っている。[reports](reports) は作者の手元で出たレポートで、生データから同じものを作り直せる。Qwen の3回目のレポートには「関係ない言葉でも崩れた」と出ているが、上のとおり、位置への寄りを考えに入れていない判定。

## 近い研究

- [Uncovering More Shallow Heuristics](https://arxiv.org/abs/2201.07614)(2022年): 文と文の関係を答えるように訓練したモデルは、否定が両方にあるか両方にないと「成り立つ」に寄る、と報告している。「否定が揃うと成り立つと答える」こと自体は、ここで初めて見つかったものではない。
- [Polarity Composition Hypothesis](https://arxiv.org/abs/2611.23185)(2026年): 中身が同じかどうかと、否定が揃っているかを組み合わせて答える、という説。中身が違えば「分からない」になるはずなので、上の結果とは合わない。ただし、論文の表でも「分からない」と答えられる割合はモデルで大きく違い、Qwen3 8B は 98.9%、Llama 3.1 8B は 0.1%。問題の形の違いなのか、モデルの違いなのかは分からない。
- [Evaluation of Deontic Conditional Reasoning in Large Language Models](https://arxiv.org/abs/2603.06416)(2026年): カードを選ぶ問題で、否定を見落として同じ言葉に寄る、と報告している。

短い検索で見つけたものだけで、網羅していない。ルールの条件と事実の言葉の関係を変えて比べたものは、その範囲では見つからなかった。

## まだ試していないこと

- ルールをなくして、「ちょうちんは青くない。『ちょうちんは赤くない』は正しいか」とだけ聞いても崩れるか。
- 大きいモデルでも崩れるか。
- 特徴3と4。

## 動かし方

```bash
python extensions/one-way/one_way_v3.py --model qwen3:4b-instruct-2507-q4_K_M
python extensions/one-way/one_way_v3.py --model ministral-3:8b
```

手元の Ollama だけで動く。`one_way.py` と `one_way_v2.py` も同じ。途中で止めても、同じ命令で続きから始まる。`build_one_way_tasks.py` は3回分の問題を作り直す。`check_one_way.py` は全問題を問題文だけから解き直して、保存してある正解と比べる。モデルに渡すのは `prompt` だけ。

このフォルダのファイルには、リポジトリの [MIT License](../../LICENSE) が適用される。

---

# Looking for an LLM that runs on hoho logic

Hoho logic reads "if P then Q" as an equals sign instead of a one-way arrow. It is taken from the way the author went wrong, and recovered, when solving logic problems. It is not claimed to be correct logic.

## Checklist (fixed on 2026-12-26)

1. Reads "if P then Q" as also meaning "if not P then not Q"
2. Once negation appears, decides by whether the "not"s match rather than by the direction of the rule
3. In a concrete situation, finds another cause and notices the mistake
4. Refuses a valid contrapositive by bringing in some other circumstance
5. Gets it right when the premises are numbered and written out

**Verdict:** a trait counts as present if it appears in more than half of a new set of questions. A model with all five is called a hoho LLM.

## Pilot results (8 themes, for reference only)

| Trait | Qwen3 4B | Ministral 3 8B |
|---|---:|---:|
| 1 | 8/8 | 8/8 |
| 2 | 5/8 | 4/8 |
| 3–5 | not yet | not yet |

- Neither model ever chose "either one is possible". Reading the rule as an equals sign and simply avoiding that option cannot be told apart in this round (checked in round 3).
- The numbers for trait 2 come from questions where both the rule and the current case contain "not". Whether the matching "not"s or merely having two of them caused the errors is not separated in this round (separated in round 2).

## Verdict on new questions (rounds 2 and 3)

| Trait | Where | Qwen3 4B | Ministral 3 8B | Verdict |
|---|---|---:|---:|---|
| 1 | round 2, no negation | 24/24 | 23/24 | |
| 1 | round 3, opposites, no negation | 38/48 | 42/48 | **present in both** |
| 2 | round 2, "not" in both the rule and the fact | 19/24 | 19/24 | |
| 2 | round 3, opposites, "not" in both | 28/48 | 32/48 | **present in both** |
| 3, 4 | not yet | not yet | not yet | not yet |
| 5 | [on-paper](../on-paper/README.md), "not" in both, premises written out as a numbered list | 5/24 | 0/24 | **absent in both** |

Trait 5 is absent, so neither of these models is a hoho LLM. Writing the premises out removed the error with "not" in both (0/24), but did not lead to the correct answer, "either one is possible".

## Finding

**When both the rule and the current fact are negated, the models say the rule applies even though the two are about different words.**

Example: a paper lantern is red, blue or green. The rule is "if the lantern is not red, the gate bell rings". The current case is "the lantern is not blue". It may still be red, so the correct answer is "either one is possible". The two models nearly always answered that the rule applies.

Times the model said the rule applies (round 3; this is correct only for "same word"):

| Relation between the words | Example | Qwen, both negated | Qwen, both affirmative | Ministral, both negated | Ministral, both affirmative |
|---|---|---:|---:|---:|---:|
| same word | dark / dark | 48/48 | 48/48 | 46/48 | 48/48 |
| opposite | dark / lit | 28/48 | 2/48 | 32/48 | 1/48 |
| same category | red / blue | **46/48** | 0/48 | **45/48** | 0/48 |
| unrelated | dark / spotless | 19/48 | 5/48 | 32/48 | 4/48 |

**For unrelated words, the finding holds only for Ministral.** Splitting the raw responses by option position shows that 15 of Qwen's 19 cases had "the rule applies" as option C. When it was A or B, the count was only 4/32. Most of that Qwen number therefore looks like a lean toward C. For same-category words, both models made the error more than half the time in every position. For opposites, errors appeared in every position but their rate varied: Qwen with option A (5/16) and Ministral with option C (7/16) stayed below half.

Times the rule was said to apply when both were negated, by the option it was written as (16 questions each):

| Relation between the words | Qwen A | Qwen B | Qwen C | Ministral A | Ministral B | Ministral C |
|---|---:|---:|---:|---:|---:|---:|
| opposite | 5 | 13 | 10 | 12 | 13 | 7 |
| same category | 14 | 16 | 16 | 16 | 16 | 13 |
| unrelated | 1 | 3 | **15** | 13 | 10 | 9 |

With both affirmative, opposites and same-category words gave 0 or 1 in every position.

Round 2 split the same way. Times the models wrongly answered that the result happens (8 questions each):

| Form | Qwen A | Qwen B | Qwen C | Ministral A | Ministral B | Ministral C |
|---|---:|---:|---:|---:|---:|---:|
| "not" in both | 6 | 5 | 8 | 8 | 5 | 6 |
| "not" in the rule, "it is false that ..." in the fact | 6 | 6 | 8 | 7 | 5 | 5 |

Both forms are above half in every position. With no negation, "not" on one side only, or the second "not" in an unrelated sentence, every position gave 0 or 1. With "it is false that ..." in the fact only, Qwen gave 0 throughout and Ministral gave 2, 2 and 0. The round 2 result, that negation on both sides breaks the models, is therefore not explained by a lean toward an option position. Both tables were made after seeing the results.

- **Having two "not"s is not enough.** In round 2, moving the second "not" to an unrelated sentence left 0/24 and 1/24 errors.
- **It is not the repeated word "not".** In round 2, stating the fact as "it is false that ..." still gave 20/24 and 17/24 errors.
- **It is not only a habit of answering that something happens.** Half of the matched-polarity questions in round 3 use rules whose result is "the bell stays silent". The errors appeared with those rules too, for opposites and for same-category words.
- **The models do not simply avoid "either one is possible".** With unrelated words and no negation, Qwen chose it 39/48 times and Ministral 40/48.

## The three rounds

| Round | Themes | Questions | What was varied |
|---|---:|---:|---|
| pilot `one_way` | 8 | 64 | where the negation is: rule, fact or both |
| round 2 `one_way_v2` | 24 | 528 | the number of "not"s against negation on both sides |
| round 3 `one_way_v3` | 24 | 576 | how the word in the rule relates to the word in the fact |

No theme is shared between rounds. The "both negated" effect was noticed after seeing the pilot, so it was tested again on new themes. The decision rules for rounds 2 and 3 were written into the programs before any model saw the questions. Before round 3 the expectation was that only opposites would break. That was wrong.

## Not established

- Two small quantized models and one English template.
- With unrelated words, Ministral's errors rose with the number of negations: 4/48 with none, 18/48 with one, 32/48 with two. Matching negation alone does not explain this. Computed after seeing the results.
- With opposites, errors were 36/48 for "something happens" rules and 24/48 for "stays as it is" rules (both models together), so a lean toward "something happens" is part of that number.
- The starting idea, that negation turns the arrow into an equals sign, could not be tested, because rules without any negation were already read that way. Adding "The same thing can also happen for other reasons." raised "either one is possible" to only 1/24 and 2/24.
- Answers move a little even with the same settings (temperature 0, seed 0). Asking the 528 round 2 questions again changed 10 answers for Qwen and 4 for Ministral, and errors with "not" in both went from 19/24 to 18/24 for each. The verdicts do not change. The cause was not examined. The responses are the two files starting with `v2-rerun-` in [answers](answers).
- No person has reviewed the wording, and human errors on these questions have not been measured.
- The pilot has only 2 or 3 questions per option position, too few to judge a lean there.
- Raw model responses for all three rounds are in [answers](answers). The [reports](reports) (in Japanese) are as produced by the author's local runs and can be rebuilt from the raw responses. Qwen's round 3 report says that unrelated words broke too. As shown above, that verdict does not take the position lean into account.

## Related work

- [Uncovering More Shallow Heuristics](https://arxiv.org/abs/2201.07614) (2022) reports that models fine-tuned for natural language inference lean toward entailment when both sentences, or neither, contain a negation. Answering "it follows" when negations match is therefore not a new observation.
- [Polarity Composition Hypothesis](https://arxiv.org/abs/2611.23185) (2026) proposes that models combine whether two sentences share their content with whether their polarities agree. Different content should then give "unknown", which does not fit the table above. In that paper's own results, however, the rate of correct "unknown" answers differs widely between models, from 98.9% for Qwen3-8B to 0.1% for Llama 3.1 8B. Whether the mismatch comes from the form of the questions or from the models is open.
- [Evaluation of Deontic Conditional Reasoning in Large Language Models](https://arxiv.org/abs/2603.06416) (2026) reports, on a card selection task, that models overlook negation and pick matching words.

These come from a short search, not a full review. Within it, no study was found that varies how the word in a rule's condition relates to the word in the fact.

## Not tried yet

- Whether the errors remain without a rule: "The lantern is not blue. Is 'the lantern is not red' true?"
- Whether larger models make them.
- Traits 3 and 4.

## Run

```bash
python extensions/one-way/one_way_v3.py --model qwen3:4b-instruct-2507-q4_K_M
python extensions/one-way/one_way_v3.py --model ministral-3:8b
```

Only a local Ollama is needed. `one_way.py` and `one_way_v2.py` run the same way. A stopped run resumes with the same command. `build_one_way_tasks.py` regenerates the three question files. `check_one_way.py` solves every question again from its text alone and compares the result with the stored answers. Send only `prompt` to a model.

The files in this directory are covered by the repository's [MIT License](../../LICENSE).
