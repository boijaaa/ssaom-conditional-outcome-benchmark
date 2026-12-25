# Negation-trace extension

Two notebooks that look inside Qwen3 4B for the place where negated rules go wrong. They are the first small tests of proposals A and B in [OPEN_EDGES.md](../../OPEN_EDGES.md), where the results and their limits are explained. This is **not** one of the nine frozen configurations, and nothing here is included in their row, request or report counts.

| Notebook | Question | Result |
|---|---|---|
| [negation_edge_search.ipynb](negation_edge_search.ipynb) | Does stopping the later layers from looking back repair negated rules? | No. [Output](results/edge-search-v1.txt) |
| [negation_graft_search.ipynb](negation_graft_search.ipynb) | Where does copying the model's state from the direct prompt repair the negated one? | Weak lead at the current case; not reproduced on echo-free. [Output](results/graft-search-v2.txt) |

The notebooks and outputs are in Japanese. 「ふつう」 is direct or plain rules and 「否定」 is negated rules.

## Run

Open a notebook in Google Colab, choose a T4 GPU as the runtime type, and run all cells:

- [Open the edge search](https://colab.research.google.com/github/boijaaa/ssaom-conditional-outcome-benchmark/blob/main/extensions/negation-trace/negation_edge_search.ipynb)
- [Open the graft search](https://colab.research.google.com/github/boijaaa/ssaom-conditional-outcome-benchmark/blob/main/extensions/negation-trace/negation_graft_search.ipynb)

They download the model and the questions themselves. The questions come from a fixed commit of this repository and are checked by hash. No weights are changed.

## How the tests were set up

- **Model:** `Qwen/Qwen3-4B-Instruct-2507`, float16, transformers 5.24.1, torch 2.14.1. The model revision was not pinned, so a later run may download different files.
- **Search and confirmation were separated.** Six of the 12 `interaction_v057` families were used to search. The other six and echo-free were used to confirm.
- **The rules for choosing a layer and for the verdict were written before either notebook was run.** The verdict printed in the output is that rule applied mechanically. The second one passed its 50% threshold with 52%, and the verdict line does not mention that echo-free failed to reproduce it.
- **`invariant` and `cause` were filled in** with the correct answers, and the choice was read from the scores of A and B for `outcome`.
- **Each notebook checks its own calculation** against the model's ordinary output and stops if they disagree. The largest differences, in the score gap between A and B, were 0.062 and 0.219.

## Not established

- One model and one run of each notebook.
- Answers to individual questions were not saved. The [results](results) folder holds the summaries exactly as printed.
- The notebooks were written by an AI assistant (Claude) and have not been reviewed by a person who works on model internals.

The files in this directory are covered by the repository's [MIT License](../../LICENSE).
