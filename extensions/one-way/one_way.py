"""one-way 試し版: 否定が入ると、ルールの向きが消えるか(8題材 x 8問 = 64問)

使い方(Ollamaを起動しておく):
  python one_way.py --model qwen3:4b-instruct-2507-q4_K_M
  python one_way.py --model ministral-3:8b
途中で止めても、同じ命令でつづきから始まる。返事はすべて answers_*.jsonl に残る。
"""
import argparse, json, re, sys, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
FORMS = {1: "否定なし", 2: "今回だけ否定", 3: "ルールだけ否定", 4: "両方否定"}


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


def report(tasks, answers, model):
    n = {(a, f): {"happens": 0, "stays": 0, "open": 0, "invalid": 0}
         for a in ("unmet", "met") for f in FORMS}
    for t in tasks:
        letter = read_letter(answers[t["id"]])
        n[t["applies"], t["form"]][t["roles"][letter] if letter else "invalid"] += 1
    met = sum(n["met", f]["happens"] for f in FORMS)
    base = n["unmet", 1]["stays"]
    neg = [n["unmet", f]["stays"] for f in (2, 3, 4)]
    skip = n["unmet", 2]["happens"] + n["unmet", 3]["happens"]
    out = [f"# one-way 試し版: {model}", "", "## 何が分かったか", ""]
    if met < 29:
        out.append(f"条件に当てはまる問題の正解が {met}/32 で、9割に届かない。"
                   "向きの前に、文かルールの読み取りで崩れている。")
    elif base >= 7:
        out.append(f"否定がなくても {base}/8 で「起きない」と答えた。"
                   "いつも対称に読んでいるので、否定の影響はこの問題では見えない。作り直す。")
    elif base + sum(neg) == 0:
        out.append("「起きない」と答えた問題は1つもない。この崩れ方は出なかった。")
    else:
        out.append(f"本番に進める。「起きない」と答えたのは、否定なしで {base}/8、"
                   f"否定ありの平均で {sum(neg) / 3:.1f}/8。")
        out.append("8題材しかないので、案が当たったかどうかはまだ言えない。")
    if skip >= 4:
        out.append(f"「ない」を読み飛ばしたと見える答えが {skip}/16 あった。")
    for a, title in (("unmet", "条件に当てはまらない問題(正解は「決まらない」)"),
                     ("met", "条件に当てはまる問題(正解は「起きる」)")):
        out += ["", f"## {title}", "", "| 形 | 起きる | 起きない | 決まらない | 読めない返事 |",
                "|---|---:|---:|---:|---:|"]
        for f, name in FORMS.items():
            c = n[a, f]
            out.append(f"| {f} {name} | {c['happens']} | {c['stays']} | {c['open']} | {c['invalid']} |")
    return "\n".join(out) + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--url", default="http://localhost:11434")
    a = p.parse_args()
    tasks = [json.loads(x) for x in (HERE / "one_way_tasks.jsonl").read_text(encoding="utf-8").splitlines() if x]
    tag = re.sub(r"[^A-Za-z0-9.-]+", "_", a.model)
    log = HERE / f"answers_{tag}.jsonl"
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
    (HERE / f"report_{tag}.md").write_text(text, encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
