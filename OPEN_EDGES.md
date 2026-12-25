# Open edges

[日本語版](OPEN_EDGES.ja.md)

An *edge* here is a place where a model's answer breaks although only the wording changed. This benchmark finds edges by looking at answers from outside. It cannot say where in the weights they come from.

**If you can inspect or edit weights, please take any of these.** No permission is needed; please cite the benchmark ([CITATION.md](CITATION.md)). Results that show an edge is not real, or that an idea below does not work, are just as useful.

## The edges

| # | Edge | Seen in | Status |
|---|---|---|---|
| 1 | Writing a rule as a negation lowers accuracy | Ministral 3 8B, Qwen3 4B | Same direction in three question sets |
| 2 | When a negated rule is misread, the two models lean different ways | Ministral 3 8B, Qwen3 4B | One question set |
| 3 | Leaving out "if" lowers accuracy | Mainly Ministral 3 8B | **Shrank on new topics.** Do not start here |

### 1. Negated rules

Correct outcomes, direct or plain rules → negated rules:

| Question set | Negation used | Ministral 3 8B | Qwen3 4B |
|---|---|---:|---:|
| `interaction_v057` | "it is not the case that ..." | 172/192 → 109/192 | 163/192 → 93/192 |
| [rule-pull](extensions/rule-pull/README.md) | "it is not the case that ..." | 384/384 → 318/384 | 328/384 → 198/384 |
| [echo-free](extensions/echo-free/README.md) | one ordinary "not" | 84/96 → 75/96 | 82/96 → 66/96 |

The sets differ in topics and design, so the sizes of the drops cannot be compared with each other.

In echo-free, the answer was rarely reversed outright. More often it stopped following the value given in the current case. Skipping the word "not" therefore does not explain most of that drop.

### 2. Which way the answer leans

In rule-pull, Qwen3 4B leaned toward the rule written as the exception (+0.42 with negated rules, +0.20 with direct rules). Ministral 3 8B leaned toward the rule listed first (+0.22 with negated rules, none with direct rules). 0 is no lean and 1 is always.

### 3. The missing "if"

| Normal cases, no "if" → "if" | Ministral 3 8B | Qwen3 4B |
|---|---:|---:|
| `syntax_v055` (original topics) | 21/50 → 50/50 | 46/50 → 50/50 |
| `generalization_v056` (new topics) | 45/50 → 48/50 | 41/50 → 46/50 |

Ministral's 29-question gain became 3 on new topics. The original topics are the `default` 100 questions, which have known flaws (see [echo-free](extensions/echo-free/README.md)). The edge is listed so that nobody spends time locating an effect that may belong to the first 50 questions.

## Questions to answer

**These are proposals. A has had one small test, on one model; B, C and D are untested.**

**A. Is edge 1 the known late-layer shortcut?**
Zhou et al., [How Language Models Process Negation](https://arxiv.org/abs/2605.03052) (2026, [code](https://github.com/Ja1Zhou/LM_Negation)), report that attention in later layers pushes the un-negated answer, and that restricting it raises accuracy on negated prompts. Their prompts are of the form "An animal that is not an amphibian is a ...". As far as we can tell from the paper, it does not test choosing between stated rules.
*Test:* apply their intervention to matched direct and negated prompts from `interaction_v057`. If the same shortcut is responsible, negated accuracy should rise while direct accuracy holds.

*Result so far (2026-12-26, Qwen3 4B Instruct 2507, unquantized float16): not supported.* Negated accuracy did not rise. The edge itself was present: 163/192 direct and 86/192 negated, so quantization is not needed to produce it.

The last token before the outcome answer was restricted to the first token and itself, from one layer to the end. The search used half of the `interaction_v057` families (96 direct and 96 negated prompts):

| Restricted from | Direct | Negated |
|---|---:|---:|
| nothing | 83% | 47% |
| layer 26 of 36 to the end | 85% | 44% |
| layer 25 to the end | 58% | 51% |
| layer 24 to the end | 50% | 52% |

- The rule fixed in advance found no useful starting layer. It fell back to restricting only the last layer, which changed negated accuracy by -1.0 points on the other families and -1.0 on echo-free.
- Direct accuracy survives when layers 26 to 36 cannot look back, and is lost when layers 24 and 25 cannot either. This suggests that the last token collects its answer by about layer 25, and that on negated prompts the answer it collects is already wrong. The table was read after the run and has not been confirmed on other questions.
- Only the last token was restricted. Nothing was tested about how earlier tokens read the rules.
- `invariant` and `cause` were filled in with the correct answers, so that only `outcome` was measured.
- This does not contradict the paper, whose prompts are different.

**B. Can the matched prompts point to the parts responsible?**
Score how much each head, layer or weight matters on negated prompts and on the matching direct prompts, and keep those that matter only for the negated ones. Then change them.
*Check:* change the same number of randomly chosen parts as well. If that helps equally, the location found means nothing.

**C. Is it the negation or the length?**
In all three sets the negated rules are also longer. A direct rule padded to the same length would separate the two. This needs no access to weights.

**D. Was the lean in edge 2 there before post-training?**
Compare base and instruction-tuned versions of the same model. Base models may not return the requested JSON, so comparing the probabilities of A and B may work better.

## Before you start

- **Search on one set, confirm on another.** For example, search on `interaction_v057` and confirm on echo-free. Always report the plain or direct prompts too, to show that nothing else broke.
- **Avoid the `default` set for this.** Copying a sentence is enough to solve its outcome question. See [echo-free](extensions/echo-free/README.md).
- **Send only `prompt` to the model.** The answers are in `gold_answers` (`gold` in echo-free and rule-pull).
- **Families are related.** `interaction_v057` has 12 parent families, not 384 independent problems.
- **No person has reviewed the wording**, and human accuracy is unknown.

| Set | File | Matched by |
|---|---|---|
| `interaction_v057` | `examples/interaction-test-384/tasks_test.jsonl` | `baseline_task_id`, `normal_truth`, `rule_order` and `syntax_cell`; compare `scope` (192 pairs) |
| echo-free | `extensions/echo-free/echofree_tasks.jsonl` | `theme` and `applies`; compare `form` (96 pairs) |
| rule-pull | `extensions/rule-pull/pull_tasks.jsonl` | `family`, `high_act`, `exc`, `order`, `loud_letter` and `level`; compare `scope` (384 pairs) |

The v0.5.7 runs used Ollama `ministral-3:8b` (digest `1922accd5827`) and `qwen3:4b-instruct-2507-q4_K_M` (digest `0edcdef34593`), both quantized. Check that an edge also appears in the build you use before looking for its location.

If you try one of these, an issue on this repository is welcome, including for failed attempts.
