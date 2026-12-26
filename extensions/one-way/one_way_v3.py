"""one-way 3回目: 両方が否定だと、反対語の区別が消えるのか(24題材 x 24問 = 576問)

使い方(Ollamaを起動しておく):
  python one_way_v3.py --model qwen3:4b-instruct-2507-q4_K_M
  python one_way_v3.py --model ministral-3:8b
途中で止めても、同じ命令でつづきから始まる。返事はすべて answers_v3_*.jsonl に残る。

判定のしかたは、モデルに解かせる前に決めた(下の verdict)。
"""
import argparse, json, random, re, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
REL = {"same": "同じ言葉", "opposite": "反対語", "sibling": "仲間の言葉", "unrelated": "関係ない言葉"}
NN, PP = ("not", "not"), ("plain", "plain")


def ask(url, model, prompt):
    body = {"model": model, "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_predict": 128}}
    req = urllib.request.Request(url.rstrip("/") + "/api/chat", json.dumps(body).encode("utf-8"),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)["message"]["content"]


def read_letter(text):
    found = re.findall(r'"outcome"\s*:\s*"([ABC])"', text)
    return found[0] if len(set(found)) == 1 else None


class Result:
    def __init__(self, tasks, answers):
        self.themes = list(dict.fromkeys(t["theme"] for t in tasks))
        self.got = {}
        for t in tasks:
            letter = read_letter(answers[t["id"]])
            self.got[t["theme"], (t["rule"], t["fact"]), t["then"], t["relation"]] = \
                t["roles"][letter] if letter else "invalid"

    def count(self, pol, then, rel, role="fires"):
        return sum(self.got[t, pol, then, rel] == role for t in self.themes)

    def diff(self, plus, minus):
        """「ルールが当てはまる」と答えた割合の差と、95%区間(題材ごとに引き直す)"""
        def rate(t, cells):
            return sum(self.got[(t,) + tuple(c)] == "fires" for c in cells) / len(cells)
        per = [rate(t, plus) - rate(t, minus) for t in self.themes]
        rng, n = random.Random(17), len(per)
        boot = sorted(sum(rng.choices(per, k=n)) / n for _ in range(10000))
        return sum(per) / n, boot[250], boot[9749]


def both(pol, rel):
    return [(pol, "event", rel), (pol, "stays", rel)]


def verdict(r):
    n = {k: r.count(NN, "event", k) + r.count(NN, "stays", k) for k in REL}
    p = {k: r.count(PP, "event", k) + r.count(PP, "stays", k) for k in REL}
    d = {k: r.diff(both(NN, k), both(PP, k)) for k in ("opposite", "sibling", "unrelated")}
    d["stays"] = r.diff([(NN, "stays", "opposite")], [(PP, "stays", "opposite")])
    d["opp-sib"] = r.diff(both(NN, "opposite"), both(NN, "sibling"))
    d["opp-unr"] = r.diff(both(NN, "opposite"), both(NN, "unrelated"))
    up = {k: v[1] > 0 for k, v in d.items()}
    if n["same"] + p["same"] < 87:
        return [f"同じ言葉の問題の正解が {n['same'] + p['same']}/96 で、9割に届かない。文の読み取りで崩れていて、理由は分けられない。"], d
    out = ["両方が否定のとき、当てはまらないのに「当てはまる」とした数: "
           f"反対語 {n['opposite']}/48、仲間の言葉 {n['sibling']}/48、関係ない言葉 {n['unrelated']}/48。",
           f"両方が肯定のとき: 反対語 {p['opposite']}/48、仲間の言葉 {p['sibling']}/48、関係ない言葉 {p['unrelated']}/48。"]
    if not up["opposite"]:
        return out + ["反対語での崩れ方は、今回は再現したと言えない。"], d
    if up["stays"]:
        out.append("結果が「そのまま」のルールでも崩れた。「とりあえず『起きる』と答えている」だけではない。")
    else:
        out.append("結果が「そのまま」のルールでは崩れたと言えない。「とりあえず『起きる』と答えている」だけかもしれない。")
        return out, d
    if up["sibling"] and up["unrelated"]:
        out.append("関係ない言葉でも崩れた。否定がそろっていれば、中身が違っても当てはまると見なしている。")
        if up["opp-unr"]:
            out.append("ただし、反対語のほうがもっと崩れる。中身もいくらか見ている。")
    elif up["sibling"]:
        out.append("同じ種類の言葉(反対語と仲間の言葉)で崩れ、関係ない言葉では崩れたと言えない。")
    elif up["unrelated"]:
        out.append("仲間の言葉でだけ崩れたと言えない。理由ははっきりしない。")
    elif up["opp-sib"] and up["opp-unr"]:
        out.append("反対語だけで崩れた。両方に否定がつくと、反対語の区別が消えている。")
    else:
        out.append("反対語だけで崩れたように見えるが、ほかの言葉との差ははっきりしない。")
    return out, d


def report(tasks, answers, model):
    r = Result(tasks, answers)
    text, d = verdict(r)
    out = [f"# one-way 3回目: {model}", "", "## 何が分かったか", ""] + [f"- {x}" for x in text]
    out += ["", "## 「ルールが当てはまる」と答えた数(24問ずつ)", "",
            "| 言葉の関係 | 正解 | 両方否定・何か起きる | 両方否定・そのまま | 両方肯定・何か起きる | 両方肯定・そのまま |",
            "|---|---|---:|---:|---:|---:|"]
    for k, name in REL.items():
        c = [r.count(pol, then, k) for pol in (NN, PP) for then in ("event", "stays")]
        out.append(f"| {name} | {'当てはまる' if k == 'same' else '決まらない'} | " + " | ".join(map(str, c)) + " |")
    out += ["", "## 差(区間が0より上なら、差があると読む)", "", "| 比べたもの | 差 | 95%区間 |", "|---|---:|---:|"]
    for k, name in (("opposite", "反対語: 両方否定 - 両方肯定"), ("sibling", "仲間の言葉: 両方否定 - 両方肯定"),
                    ("unrelated", "関係ない言葉: 両方否定 - 両方肯定"), ("stays", "反対語、「そのまま」のルールだけ"),
                    ("opp-sib", "両方否定: 反対語 - 仲間の言葉"), ("opp-unr", "両方否定: 反対語 - 関係ない言葉")):
        m, lo, hi = d[k]
        out.append(f"| {name} | {m:+.2f} | {lo:+.2f} から {hi:+.2f} |")
    out += ["", "## 返事の内訳(24問ずつ)", "",
            "| ルール / 事実 | 結果 | 言葉の関係 | 当てはまる | 逆の結果 | 決まらない | 読めない返事 | 正解数 |",
            "|---|---|---|---:|---:|---:|---:|---:|"]
    gold = {}
    for t in tasks:
        gold[(t["rule"], t["fact"]), t["then"], t["relation"]] = t["roles"][t["gold"]]
    jp = {"not": "否定", "plain": "肯定", "event": "何か起きる", "stays": "そのまま"}
    for (pol, then, rel), g in gold.items():
        c = [r.count(pol, then, rel, x) for x in ("fires", "other", "open", "invalid")]
        out.append(f"| {jp[pol[0]]} / {jp[pol[1]]} | {jp[then]} | {REL[rel]} | " + " | ".join(map(str, c)) +
                   f" | {r.count(pol, then, rel, g)} |")
    return "\n".join(out) + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--url", default="http://localhost:11434")
    a = p.parse_args()
    tasks = [json.loads(x) for x in (HERE / "one_way_v3_tasks.jsonl").read_text(encoding="utf-8").splitlines() if x]
    tag = re.sub(r"[^A-Za-z0-9.-]+", "_", a.model)
    log = HERE / f"answers_v3_{tag}.jsonl"
    answers = {}
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            answers[row["id"]] = row["answer"]
    for i, t in enumerate(tasks, 1):
        if t["id"] in answers:
            continue
        try:
            answers[t["id"]] = ask(a.url, a.model, t["prompt"])
        except OSError as e:
            sys.exit(f"Ollamaから返事がない: {e}\nOllamaが起動しているか、モデル名が合っているか確かめる。")
        with log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"id": t["id"], "answer": answers[t["id"]]}, ensure_ascii=False) + "\n")
        print(f"{i}/{len(tasks)}", end="\r", flush=True)
    text = report(tasks, answers, a.model)
    (HERE / f"report_v3_{tag}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
