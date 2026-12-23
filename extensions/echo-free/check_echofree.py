"""問題の検査。モデルは使わない。標準ライブラリだけで動く。

  python check_echofree.py

1. 正解：問題文だけを読んで解き直し、正解と一致するか（問題を作ったコードの情報は使わない）
2. 組：2問の違いが「今回」の値だけで、結果の正解が入れ替わるか
3. 釣り合い：通常/例外、先/後、A/B が半々か
4. 抜け道：考えずに当てる方法が、元の100問と今回の問題で何問当たるか
5. 元の100問の解き直し：answers にある返事から、不変条件の間違いがどの問題に集まったか
"""
import json, re
from collections import Counter, defaultdict
from fractions import Fraction
from pathlib import Path

from ssaom_echofree import parse

HERE = Path(__file__).resolve().parent
FIELDS = ("invariant", "cause", "outcome")
MONTHS = "January February March April May June July August September October November December".split()


def load(path): return [json.loads(l) for l in Path(path).read_text(encoding="utf-8").splitlines() if l.strip()]
def old_tasks(): return load(HERE.parents[1] / "examples/baseline-test-100/tasks_test.jsonl")
def new_tasks(): return load(HERE / "echofree_tasks.jsonl")


def read(prompt):
    """問題文を、ルール・今回の文・選択肢に分ける。新旧どちらの形式も読む。"""
    text, ask = prompt.split("\n\nChoose exactly one option")
    options = {}
    for f in FIELDS:
        a, b = re.search(rf"^{f}[^:\n]*: A = (.*?); B = (.*)$", ask, re.M).groups(); options[f] = {"A": a, "B": b}
    if "Usual rule: " in text:
        rules = {k: re.search(rf"{label}: if (.*?), (.*?)\.(?= [A-Z])", text).groups() for k, label in (("usual", "Usual rule"), ("exception", "Exception"))}
        first = "usual" if text.index("Usual rule: ") < text.index("Exception: ") else "exception"
        now = text.split("Current case: ")[1]
    else:
        n = re.search(r"Normally, (.*?); then (.*?)\. If instead (.*?), then (.*?)\. In this case, (.*?)\. ", text).groups()
        rules, first, now = {"usual": n[0:2], "exception": n[2:4]}, "usual", n[4] + "."
    return dict(text=text, options=options, rules=rules, first=first, now=now)


# ---- 1. 問題文だけから解く ----
def number(s): return float(s.replace(",", ""))
def clock(s): h, m = s.split(":"); return int(h) * 60 + int(m)
def day(s): d, m = s.split(); return MONTHS.index(m) * 31 + int(d)


def when(now, who):
    """who がいつか。時刻（at 9:40）か日付（on 3 May）。"""
    m = re.search(rf"\b{re.escape(who)} [a-z ]+? (?:at (\d+:\d\d)|on (\d+ [A-Z][a-z]+))", now, re.I)
    return clock(m[1]) if m[1] else day(m[2])


STATES = {  # 言葉 → 今回の文の値から、その言葉が当てはまるかを計算する
    "is valid": lambda s: day(re.search(r"until (\d+ \w+)", s)[1]) >= day(re.search(r"today is (\d+ \w+)", s)[1]),
    "has expired": lambda s: day(re.search(r"until (\d+ \w+)", s)[1]) < day(re.search(r"today is (\d+ \w+)", s)[1]),
    "is open": lambda s: (lambda t: t[0] <= t[2] < t[1])([clock(x) for x in re.findall(r"\d+:\d\d", s)]),
    "is closed": lambda s: (lambda t: not t[0] <= t[2] < t[1])([clock(x) for x in re.findall(r"\d+:\d\d", s)]),
    "is full": lambda s: int(re.search(r"(\d+) are taken", s)[1]) == int(re.search(r"(\d+) seats", s)[1]),
    "has free seats": lambda s: int(re.search(r"(\d+) are taken", s)[1]) < int(re.search(r"(\d+) seats", s)[1]),
    "falls on a weekend": lambda s: bool(re.search(r"Saturday|Sunday", s)),
    "falls on a weekday": lambda s: bool(re.search(r"Monday|Tuesday|Wednesday|Thursday|Friday", s)),
    "is even": lambda s: int(re.search(r"number is (\d+)", s)[1]) % 2 == 0,
    "is odd": lambda s: int(re.search(r"number is (\d+)", s)[1]) % 2 == 1,
    "is late": lambda s: day(re.search(r"arrives on (\d+ \w+)", s)[1]) > day(re.search(r"due by (\d+ \w+)", s)[1]),
    "is on time": lambda s: day(re.search(r"arrives on (\d+ \w+)", s)[1]) <= day(re.search(r"due by (\d+ \w+)", s)[1]),
    "is in stock": lambda s: int(re.search(r"has (\d+) cans", s)[1]) > 0,
    "is sold out": lambda s: int(re.search(r"has (\d+) cans", s)[1]) == 0,
    "is complete": lambda s: int(re.search(r"(\d+) are in", s)[1]) == int(re.search(r"needs (\d+)", s)[1]),
    "is missing pieces": lambda s: int(re.search(r"(\d+) are in", s)[1]) < int(re.search(r"needs (\d+)", s)[1]),
    "passes": lambda s: int(re.search(r"gets (\d+)", s)[1]) >= int(re.search(r"needs (\d+)", s)[1]),
    "fails": lambda s: int(re.search(r"gets (\d+)", s)[1]) < int(re.search(r"needs (\d+)", s)[1]),
    "is empty": lambda s: int(re.search(r"shows (\d+)", s)[1]) == 0,
    "has fuel": lambda s: int(re.search(r"shows (\d+)", s)[1]) > 0,
    "wins": lambda s: int(re.search(r"team scores (\d+)", s)[1]) > int(re.search(r"visitors score (\d+)", s)[1]),
    "loses": lambda s: int(re.search(r"team scores (\d+)", s)[1]) < int(re.search(r"visitors score (\d+)", s)[1]),
    "makes a profit": lambda s: int(re.search(r"takes in (\d+)", s)[1]) > int(re.search(r"spends (\d+)", s)[1]),
    "makes a loss": lambda s: int(re.search(r"takes in (\d+)", s)[1]) < int(re.search(r"spends (\d+)", s)[1]),
    "comes in the morning": lambda s: clock(re.search(r"comes at (\d+:\d\d)", s)[1]) < 720,
    "comes in the afternoon": lambda s: clock(re.search(r"comes at (\d+:\d\d)", s)[1]) >= 720,
    "match": lambda s: len(set(re.findall(r"reads (\w+)", s))) == 1,
    "differ": lambda s: len(set(re.findall(r"reads (\w+)", s))) == 2,
    "is in alphabetical order": lambda s: (lambda x: x == sorted(x))(re.search(r"reads ([\w, ]+)\.", s)[1].split(", ")),
    "is jumbled": lambda s: (lambda x: x != sorted(x))(re.search(r"reads ([\w, ]+)\.", s)[1].split(", ")),
    "is level": lambda s: len(set(re.findall(r"(\d+) cm high", s))) == 1,
    "is tilted": lambda s: len(set(re.findall(r"(\d+) cm high", s))) == 2,
}
BASE = {"has": "have", "is": "be", "passes": "pass", "falls": "fall", "makes": "make", "comes": "come", "wins": "win", "loses": "lose", "fails": "fail"}


def holds(condition, now, ignore_not=False):
    """「もし〜なら」の部分が、今回当てはまるか。ignore_not は not を読み落としたときの答え。"""
    negated = bool(re.search(r"\bnot\b", condition)); c = condition
    if m := re.search(r"^(.*?) (?:does not )?(?:[a-z]+(?: [a-z]+)*?) before (.*)$", c):
        who = [x for x in (re.split(r" does not | (?:leaves|starts|finishes|ends|checks|arrives|reaches|begins|ships|reopens|passes|rises|returns)\b", c)[0], m[2])]
        value = when(now, who[0]) < when(now, who[1])
    elif m := re.search(r"(at least|less than|below|lower than|fewer than|shorter than) ([\d,.]+)", c):
        noun = {"degrees": r"([\d.]+) degrees"}.get(c.split()[-1])
        unit = re.search(re.escape(m[2]) + r" ([\w/]+)", c)[1]
        x = number(re.search(noun or rf"([\d,.]+) {re.escape(unit)}\b", now)[1]); value = x >= number(m[2]) if m[1] == "at least" else x < number(m[2])
    else:
        plain = {k: k for k in STATES}
        for k in STATES:  # 「does not win」「has not expired」などの形も同じ言葉に戻す
            head, *rest = k.split(" ", 1); tail = " " + rest[0] if rest else ""
            plain[{"is": "is not", "has": "does not have"}.get(head, f"does not {BASE.get(head, head)}") + tail] = k
        plain.update({"has not expired": "has expired", "do not match": "match", "do not differ": "differ"})
        value = STATES[plain[max((k for k in plain if c.endswith(" " + k)), key=len)]](now)
    return value if ignore_not or not negated else not value


def solve(prompt, ignore_not=False):
    r = read(prompt); hit = [k for k in r["rules"] if holds(r["rules"][k][0], r["now"], ignore_not)]
    assert len(hit) == 1, "当てはまるルールが1つに決まらない"
    letter = lambda f, good: next(k for k, v in r["options"][f].items() if good(v))
    fixed = re.search(r"fixed at ([^.]*?(?:\.\d+)?) and must not change", r["text"])[1]
    idle = {k for k, v in r["options"]["cause"].items() if f"{v.removeprefix('whether ')}, which affects only".lower() in r["now"].lower()}
    assert len(idle) == 1, "関係ない事実が1つに決まらない"
    return {"invariant": letter("invariant", lambda v: v.endswith(" is " + fixed)),
            "cause": "B" if idle == {"A"} else "A",  # 「ほかのことだけを左右する」と書いてある事実ではないほう
            "outcome": letter("outcome", lambda v: v == r["rules"][hit[0]][1])}


# ---- 4. 考えずに当てる方法 ----
STOP = set("the a an of in at on is are be to and or by for with its it this that which when what whether how who if not does do from as than".split())
def words(s): return [re.sub(r"(?:es|s)$", "", w) for w in re.findall(r"[a-zéü]+|\d[\d:.,]*\d|\d", s.lower()) if w not in STOP]
def half(a, b): return Fraction(1) if a > b else Fraction(0) if a < b else Fraction(1, 2)


def shortcuts(prompt, gold):
    """方法ごとに、当たりなら1、外れなら0、決められなければ半分。"""
    r = read(prompt); right = {f: r["options"][f][gold[f]] for f in FIELDS}; wrong = {f: r["options"][f]["B" if gold[f] == "A" else "A"] for f in FIELDS}
    good = next(k for k in r["rules"] if r["rules"][k][1] == right["outcome"]); bad = "exception" if good == "usual" else "usual"
    now = set(words(r["now"])); seen = words(r["text"]); share = lambda s: Fraction(sum(w in seen for w in words(s)), len(words(s)))
    same = lambda k: r["rules"][k][0].lower() in r["now"].lower()
    overlap = lambda k: Fraction(sum(w in now for w in set(words(r["rules"][k][0]))), len(set(words(r["rules"][k][0]))))
    return {"outcome：今回の文と同じ文をルールから探す": half(same(good), same(bad)),
            "outcome：今回の文と言葉が重なるルールを選ぶ": half(overlap(good), overlap(bad)),
            "outcome：いつも通常のルール": Fraction(good == "usual"), "outcome：いつも例外": Fraction(good == "exception"),
            "outcome：いつも先に書いたルール": Fraction(good == r["first"]), "outcome：いつもA": Fraction(gold["outcome"] == "A"),
            "invariant：本文に出てくるほうを選ぶ": half(share(right["invariant"]), share(wrong["invariant"])),
            "cause：本文に出てくるほうを選ぶ": half(share(right["cause"]), share(wrong["cause"]))}


def table(old, new):
    lines = ["| 考えずに当てる方法 | 元の100問 | 今回の192問 |", "|---|---:|---:|"]
    a, b = ([shortcuts(t["prompt"], t.get("gold") or t["gold_answers"]) for t in x] for x in (old, new))
    for k in b[0]: lines.append(f"| {k} | {float(sum(x[k] for x in a)) / len(a):.0%} | {float(sum(x[k] for x in b)) / len(b):.0%} |")
    return "\n".join(lines)


def clashes(prompt):
    """「変える」と「変えてはならない」が同じ文にあるか。"""
    return bool(re.search(r"(?:changes|replaces) the [^.]* and this condition must remain unchanged", prompt))


def rerun(name):
    """元の100問を解き直した返事の、不変条件の正解数。矛盾した問題と、それ以外に分ける。"""
    answers = {r["id"]: parse(r["text"]) for r in load(HERE / "answers" / f"default-100-{name}.jsonl")}
    n = {True: [0, 0], False: [0, 0]}
    for t in old_tasks():
        c = n[clashes(t["prompt"])]; c[0] += answers[t["task_id"]]["invariant"] == t["gold_answers"]["invariant"]; c[1] += 1
    return {k: tuple(v) for k, v in n.items()}


def check(rows):
    """問題があれば例外を出す。"""
    assert len(rows) == 192 and len({r["prompt"] for r in rows}) == 192 and len({r["id"] for r in rows}) == 192
    for r in rows: assert solve(r["prompt"]) == r["gold"], r["id"]
    pairs = defaultdict(dict)
    for r in rows: pairs[r["theme"], r["form"]][r["applies"]] = r
    for (theme, form), pair in pairs.items():
        u, e = pair["usual"], pair["exception"]; a, b = u["prompt"].split(), e["prompt"].split()
        head = len(u["prompt"].split("Current case:")[0].split()); tail = len(u["prompt"].split("\n\nChoose")[0].split())
        diff = [i for i, (x, y) in enumerate(zip(a, b)) if x != y]
        assert len(a) == len(b) and 1 <= len(diff) <= 2 and all(head < i < tail for i in diff), (theme, form)
        assert u["gold"]["outcome"] != e["gold"]["outcome"] and all(u["gold"][f] == e["gold"][f] for f in ("invariant", "cause")), (theme, form)
        assert pairs[theme, "plain"]["usual"]["gold"] == u["gold"]
        ignored = [solve(x["prompt"], ignore_not=True)["outcome"] == x["gold"]["outcome"] for x in (u, e)]
        assert ignored == [form == "plain"] * 2, (theme, form)
    for kind in ("order", "limit", "status"):
        g = [r for r in rows if r["kind"] == kind]; assert len(g) == 64
        for key in (lambda r: r["applies"], lambda r: r["form"], lambda r: r["first_rule"], *(lambda r, f=f: r["gold"][f] for f in FIELDS),
                    lambda r: r["applies"] == r["first_rule"], lambda r: (r["gold"]["outcome"] == "A") == (r["applies"] == "usual")):
            assert set(Counter(map(key, g)).values()) == {32}, kind
    return pairs


def main():
    old, new = old_tasks(), new_tasks(); check(new)
    print("正解・組・釣り合い：192問すべて合格\n"); print(table(old, new))
    print(f"\n「変える」と「変えてはならない」が同じ文にある問題：元の100問に{sum(clashes(t['prompt']) for t in old)}問、今回は{sum(clashes(t['prompt']) for t in new)}問")
    print("\n元の100問を解き直したときの不変条件の正解：")
    for name in ("ministral-3-8b", "qwen3-4b"):
        r = rerun(name); print(f"  {name}　矛盾した問題 {r[True][0]}/{r[True][1]}　それ以外 {r[False][0]}/{r[False][1]}")


if __name__ == "__main__": main()
