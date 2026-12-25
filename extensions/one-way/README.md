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

- どちらのモデルも「決まらない」を一度も選んでいない。イコールで読んだのか、その選択肢を避けただけかは区別できない。
- 2の数字は、ルールと今回の両方に「ない」がつく問題のもの。「ない」が揃ったからなのか、2つあるだけで崩れたのかは、まだ分かれていない。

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

- Neither model ever chose "either one is possible". Reading the rule as an equals sign and simply avoiding that option cannot be told apart.
- The numbers for trait 2 come from questions where both the rule and the current case contain "not". Whether the matching "not"s or merely having two of them caused the errors is not yet separated.
