"""one-way 2回目: 「ない」が2つ重なると崩れるのは、なぜか(24題材 x 22問 = 528問)

使い方(Ollamaを起動しておく):
  python one_way_v2.py --model qwen3:4b-instruct-2507-q4_K_M
  python one_way_v2.py --model ministral-3:8b
途中で止めても、同じ命令でつづきから始まる。返事はすべて answers_v2_*.jsonl に残る。

判定のしかたは、モデルに解かせる前に決めた(下の verdict_main と verdict_first)。
"""
import argparse, json, random, re, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
NAMES = {1: "否定なし", 2: "事実にnot", 3: "ルールにnot", 4: "両方にnot",
         5: "ルールと、関係ない文にnot", 6: "ルールにnot、事実は「〜は誤り」", 7: "事実だけ「〜は誤り」"}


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
            self.got[t["theme"], t["block"], t["applies"], t["form"]] = t["roles"][letter] if letter else "invalid"

    def hit(self, theme, block, applies, form, role):
        return self.got[theme, block, applies, form] == role

    def count(self, block, applies, form, role):
        return sum(self.hit(t, block, applies, form, role) for t in self.themes)

    def diff(self, block, role, weights):
        """条件に当てはまらない問題で、role と答えた割合の差と、95%区間(題材ごとに引き直す)"""
        per = [sum(w * self.hit(t, block, "unmet", f, role) for f, w in weights.items()) for t in self.themes]
        rng, n = random.Random(17), len(per)
        boot = sorted(sum(rng.choices(per, k=n)) / n for _ in range(10000))
        return sum(per) / n, boot[250], boot[9749]


def verdict_main(r):
    wrong = {f: r.count("single", "unmet", f, "happens") for f in NAMES}
    d = {"4": r.diff("single", "happens", {4: 1, 2: -.5, 3: -.5}),
         "5": r.diff("single", "happens", {5: 1, 3: -1}),
         "6": r.diff("single", "happens", {6: 1, 3: -.5, 7: -.5}),
         "4-5": r.diff("single", "happens", {4: 1, 5: -1}),
         "4-6": r.diff("single", "happens", {4: 1, 6: -1})}
    up = {k: v[1] > 0 for k, v in d.items()}
    met = sum(r.count("single", "met", f, "happens") for f in NAMES)
    head = f"「ない」が両方にあると {wrong[4]}/24、片方だけだと {wrong[2]}/24 と {wrong[3]}/24 が「起きる」と間違えた。"
    if met < 152:
        return [f"条件に当てはまる問題の正解が {met}/168 で、9割に届かない。文の読み取りで崩れていて、理由は分けられない。"], d
    if not up["4"]:
        return [head, "前回の崩れ方は、新しい題材では再現したと言えない。"], d
    out = [head, "前回の崩れ方は、新しい題材でも出た。"]
    if wrong[7] >= 6:
        out.append(f"ただし「〜は誤り」だけの問題も {wrong[7]}/24 間違えたので、6番は判定に使えない。")
        out.append("関係ない文の not では、両方にあるときほど崩れない。not の数だけが理由ではない。" if up["4-5"]
                   else "理由は分けられない。")
    elif up["4-5"] and up["4-6"]:
        out.append("いちばん合う理由: ルールと事実に同じ not があるので、当てはまると見なしている。")
        if up["6"]:
            out.append("ただし、別の言い方の否定でも少し崩れる。")
    elif up["4-5"] and up["6"]:
        out.append("いちばん合う理由: ルールと事実の両方が否定だと崩れる。not という単語が同じかどうかは関係ない。")
    elif up["5"]:
        out.append("いちばん合う理由: 関係ない文の not でも崩れる。否定の数が効いている。")
    else:
        out.append("理由は、この問題数でははっきり分かれない。")
    return out, d


def verdict_first(r):
    stay = {f: r.count("others", "unmet", f, "stays") for f in range(1, 5)}
    may = r.count("others", "unmet", 1, "open")
    d = r.diff("others", "stays", {2: .5, 3: .5, 1: -1})
    head = f"「ほかの理由でも起きる」と書くと、否定なしの問題で「決まらない」と答えたのは {may}/24。"
    if stay[1] >= 22:
        return [head, "それでもほぼ全部「起きない」と答えるので、元の案(否定で矢印がイコールに化ける)は試せない。"], d
    if d[1] > 0:
        return [head, f"否定が1つ入ると「起きない」が増えた({stay[1]}/24 → {stay[2]}/24 と {stay[3]}/24)。元の案に合う。"], d
    return [head, f"否定が1つ入っても「起きない」は増えたと言えない({stay[1]}/24 → {stay[2]}/24 と {stay[3]}/24)。元の案は支持されない。"], d


def report(tasks, answers, model):
    r = Result(tasks, answers)
    main_text, dm = verdict_main(r)
    first_text, df = verdict_first(r)
    out = [f"# one-way 2回目: {model}", "", "## 何が分かったか", "", *main_text, "", *first_text]
    for block, title in (("single", "ルールだけの問題"), ("others", "「ほかの理由でも起きる」と書いた問題")):
        for a, gold in (("unmet", "条件に当てはまらない。正解は「決まらない」"), ("met", "条件に当てはまる。正解は「起きる」")):
            out += ["", f"## {title}({gold})", "", "| 形 | 起きる | 起きない | 決まらない | 読めない返事 |",
                    "|---|---:|---:|---:|---:|"]
            for f in (NAMES if block == "single" else range(1, 5)):
                c = [r.count(block, a, f, x) for x in ("happens", "stays", "open", "invalid")]
                out.append(f"| {f} {NAMES[f]} | " + " | ".join(map(str, c)) + " |")
    names = {"4": "4番 - 2番と3番の平均", "5": "5番 - 3番", "6": "6番 - 3番と7番の平均", "4-5": "4番 - 5番", "4-6": "4番 - 6番"}
    out += ["", "## 差(区間が0より上なら、差があると読む)", "", "| 比べたもの | 差 | 95%区間 |", "|---|---:|---:|"]
    for k, (m, lo, hi) in [(names[k], v) for k, v in dm.items()] + [("元の案: 2番と3番の平均 - 1番", df)]:
        out.append(f"| {k} | {m:+.2f} | {lo:+.2f} から {hi:+.2f} |")
    broke = [t for t in r.themes if r.hit(t, "single", "unmet", 4, "happens")]
    out += ["", "4番で「起きる」と間違えた題材: " + (", ".join(broke) or "なし")]
    return "\n".join(out) + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--url", default="http://localhost:11434")
    a = p.parse_args()
    tasks = [json.loads(x) for x in (HERE / "one_way_v2_tasks.jsonl").read_text(encoding="utf-8").splitlines() if x]
    tag = re.sub(r"[^A-Za-z0-9.-]+", "_", a.model)
    log = HERE / f"answers_v2_{tag}.jsonl"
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
    (HERE / f"report_v2_{tag}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
