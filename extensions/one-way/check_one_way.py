"""one-way の全問題を、問題文だけから解き直して、保存してある正解と比べる。

  python check_one_way.py

ありうる状態を全部数え上げる。今回の事実と合う状態のすべてでルールの条件が成り立つなら
「当てはまる」、1つでも成り立たない状態があれば「決まらない」が正解。
"""
import itertools
import json
import re
from pathlib import Path

HERE = Path(__file__).resolve().parent
FILES = {"one_way_tasks.jsonl": 64, "one_way_v2_tasks.jsonl": 528, "one_way_v3_tasks.jsonl": 576}
OPEN = "either one is possible"


def load(name):
    return [json.loads(x) for x in (HERE / name).read_text(encoding="utf-8").splitlines() if x]


def low(s):
    return s[0].lower() + s[1:]


def solve(prompt):
    """(正解の記号, ルールの結果を指す記号) を返す"""
    body, ask = prompt.split("\n\n")
    states, rest = re.search(r"\. ([^.]+ is always either [^.]+)\. Rule: (.+)$", body).groups()
    subject, states = low(states).split(" is always ")
    groups = [re.split(r", | or ", g) for g in re.split(r",? (?:and )?is either ", states.replace("either ", "", 1))]
    rule, facts = rest.split(" Current case: ")
    cond, result = re.match(r"if (.+?), (.+?)\.", rule).groups()

    def read(sentence):
        """主語についての文なら (言葉, 肯定かどうか)。関係ない文なら None"""
        sentence, positive = low(sentence), True
        if sentence.startswith("it is false that "):
            sentence, positive = sentence[len("it is false that "):], False
        if not sentence.startswith(subject + " is "):
            return None
        word = sentence[len(subject + " is "):]
        if word.startswith("not "):
            word, positive = word[len("not "):], not positive
        assert any(word in g for g in groups), word
        return word, positive

    known = [r for r in map(read, facts.rstrip(".").split(". ")) if r]
    assert len(known) == 1
    fits = [w for w in itertools.product(*groups) if (known[0][0] in w) == known[0][1]]
    word, positive = read(cond)
    options = dict(re.findall(r"([ABC]) = (.+?)(?:;|\n)", ask))
    letter = {text: k for k, text in options.items()}
    met = all((word in w) == positive for w in fits)
    return letter[result if met else OPEN], letter[result]


def check(tasks):
    for t in tasks:
        gold, rule_result = solve(t["prompt"])
        assert t["gold"] == gold, t["id"]
        assert t["roles"][rule_result] in ("happens", "fires"), t["id"]
    assert len({t["prompt"] for t in tasks}) == len({t["id"] for t in tasks}) == len(tasks)
    return len(tasks)


if __name__ == "__main__":
    for name, size in FILES.items():
        assert check(load(name)) == size
        print(f"{name}: {size}問、正解はすべて一致")
