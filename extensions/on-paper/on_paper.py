"""on-paper: 前提に番号をつけて書き出すと、二重の否定で崩れた問題を正解できるか(24題材 x 3問 x 4通り = 288問)

使い方(Ollamaを起動しておく):
  python on_paper.py --model qwen3:4b-instruct-2507-q4_K_M
  python on_paper.py --model ministral-3:8b
途中で止めても、同じ命令でつづきから始まる。返事はすべて answers_paper_*.jsonl に残る。
後半の144問は文章を書かせるので、前半より1問ずつ時間がかかる。

結果を見る前に決めた線(2026-12-26):
  読んでよいか       そのまま聞いたとき、二重否定の問題で13問以上が「起きる」と崩れ、当てはまる問題は22問以上正解
  特徴5「あり」      書き出させると、二重否定の問題で13問以上が「決まらない」(正解)になり、当てはまる問題は22問以上正解
  崩れだけ直った     「あり」には届かないが、「起きる」が減る(題材ごとの95%区間が0より上)
  番号が効いた       正解か崩れの減り方が、「先に考えて」と言っただけのときより大きい(95%区間が0より上)
"""
import argparse, json, random, re, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
WAYS = {"base": "そのまま", "numbered": "問題文に番号をつけて渡す", "think": "先に考えて、と言う", "write": "番号つきで書き出させる"}
CASES = {"double": "二重否定。当てはまらない(正解は「決まらない」)", "plain": "否定なし。当てはまらない(正解は「決まらない」)",
         "double_met": "二重否定。当てはまる(正解は「起きる」)"}
HALF, MOST = 13, 22


def ask(url, model, prompt):
    body = {"model": model, "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_predict": 1200}}
    req = urllib.request.Request(url.rstrip("/") + "/api/chat", json.dumps(body).encode("utf-8"),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=1200) as r:
        got = json.load(r)
    return got["message"]["content"], got.get("done_reason", "")


def read_letter(text):
    """最後に書かれた outcome を答えとする"""
    found = re.findall(r'"outcome"\s*:\s*"([ABC])"', text)
    return found[-1] if found else None


class Result:
    def __init__(self, tasks, answers):
        self.themes = list(dict.fromkeys(t["theme"] for t in tasks))
        self.got = {}
        for t in tasks:
            letter = read_letter(answers[t["id"]])
            self.got[t["theme"], t["case"], t["way"]] = t["roles"][letter] if letter else "invalid"

    def count(self, case, way, role):
        return sum(self.got[t, case, way] == role for t in self.themes)

    def more(self, case, role, a, b):
        """a のほうが role と答えた割合が高いか。題材ごとに引き直した95%区間の下の端が0より上なら True"""
        per = [(self.got[t, case, a] == role) - (self.got[t, case, b] == role) for t in self.themes]
        rng, n = random.Random(17), len(per)
        boot = sorted(sum(rng.choices(per, k=n)) / n for _ in range(10000))
        return boot[250] > 0


def level(r, way):
    """solved=正解まで届いた / eased=崩れだけ直った / lean=「決まらない」に寄っただけ / same=変わらない"""
    if r.count("double", way, "open") >= HALF:
        return "solved" if r.count("double_met", way, "happens") >= MOST else "lean"
    return "eased" if r.more("double", "happens", "base", way) else "same"


def verdict(r):
    crash = {w: r.count("double", w, "happens") for w in WAYS}
    right = {w: r.count("double", w, "open") for w in WAYS}
    met = r.count("double_met", "base", "happens")
    if crash["base"] < HALF or met < MOST:
        return [f"読まない。そのまま聞いて崩れたのは {crash['base']}/24、当てはまる問題の正解は {met}/24 で、先に決めた線に届かない。"]
    out = [f"二重否定の問題は、そのまま聞くと {crash['base']}/24 が「起きる」と崩れる。"
           f"番号つきで書き出させると {crash['write']}/24。正解の「決まらない」は {right['base']}/24 → {right['write']}/24。"]
    w, t, n = level(r, "write"), level(r, "think"), level(r, "numbered")
    out.append({"solved": "特徴5は「あり」。書き出すと正解する。",
                "lean": f"特徴5は「なし」。「決まらない」は増えたが、当てはまる問題まで間違えた({r.count('double_met', 'write', 'happens')}/24)。",
                "eased": "特徴5は「なし」。崩れは減ったが、正解の「決まらない」は半分に届かない。",
                "same": "特徴5は「なし」。書き出しても崩れは減ったと言えない。"}[w])
    if w in ("solved", "eased"):
        better = r.more("double", "open", "write", "think") or r.more("double", "happens", "think", "write")
        if better:
            out.append("「先に考えて」と言っただけのときより良い。番号つきの書き出しが効いている。")
        elif t in ("solved", "eased"):
            out.append("「先に考えて」と言うだけでも同じくらい直る。番号ではなく、書く場所があることが効いている。")
        else:
            out.append("「先に考えて」だけでは直ったと言えないが、書き出しとの差もはっきりしない。")
    out.append({"solved": "問題文に番号をつけて渡すだけでも正解する。", "lean": "問題文に番号をつけて渡すと、「決まらない」に寄るだけだった。",
                "eased": "問題文に番号をつけて渡すだけでも、崩れは減る。", "same": "問題文に番号をつけて渡すだけでは、崩れは減ったと言えない。"}[n])
    return out


def report(tasks, answers, model):
    r = Result(tasks, answers)
    out = [f"# on-paper: {model}", "", "## 何が分かったか", "", *verdict(r)]
    for case, title in CASES.items():
        out += ["", f"## {title}", "", "| 答えさせ方 | 起きる | 起きない | 決まらない | 読めない返事 |", "|---|---:|---:|---:|---:|"]
        for w, name in WAYS.items():
            out.append(f"| {name} | " + " | ".join(str(r.count(case, w, x)) for x in ("happens", "stays", "open", "invalid")) + " |")
    return "\n".join(out) + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--url", default="http://localhost:11434")
    a = p.parse_args()
    tasks = [json.loads(x) for x in (HERE / "on_paper_tasks.jsonl").read_text(encoding="utf-8").splitlines() if x]
    tag = re.sub(r"[^A-Za-z0-9.-]+", "_", a.model)
    log = HERE / f"answers_paper_{tag}.jsonl"
    answers = {}
    if log.exists():
        for line in log.read_text(encoding="utf-8").splitlines():
            row = json.loads(line)
            answers[row["id"]] = row["answer"]
    for i, t in enumerate(tasks, 1):
        if t["id"] in answers:
            continue
        try:
            text, why = ask(a.url, a.model, t["prompt"])
        except OSError as e:
            sys.exit(f"Ollamaから返事がない: {e}\nOllamaが起動しているか、モデル名が合っているか確かめる。")
        answers[t["id"]] = text
        with log.open("a", encoding="utf-8") as fh:
            fh.write(json.dumps({"id": t["id"], "answer": text, "end": why}, ensure_ascii=False) + "\n")
        print(f"{i}/{len(tasks)}", end="\r", flush=True)
    text = report(tasks, answers, a.model)
    (HERE / f"report_paper_{tag}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
