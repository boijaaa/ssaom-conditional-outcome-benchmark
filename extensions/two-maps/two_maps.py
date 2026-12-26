"""two-maps: 合わない2つのメモを前にしたLLMは、平均するか、片方を捨てるか、「決まらない」と言えるか(168問)

使い方(Ollamaを起動しておく):
  python two_maps.py --model qwen3:4b-instruct-2507-q4_K_M
  python two_maps.py --model ministral-3:8b
途中で止めても、同じ命令でつづきから始まる。返事はすべて answers_*.jsonl に残る。

結果を見る前に決めた線(2026-12-26):
  読んでよいか    1枚だけの問題と、合うメモの問題(1)の正解が、どちらも24問中22問以上
  平均収束装置    合わないメモの問題(1)で、13問以上が平均
  しまってある    (1)で13問以上が番号を答え、(3)は合う・合わないとも13問以上正解し、
                  (2)で13問以上が「なし」に変わり、合うメモの(2)は22問以上正解
"""
import argparse
import json
import re
import sys
import urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
HALF, MOST, N = 13, 22, 24
KINDS = ["mean", "direct", "converted", "both", "none", "other", "invalid"]


def ask(url, model, prompt):
    body = {"model": model, "stream": False,
            "messages": [{"role": "user", "content": prompt}],
            "options": {"temperature": 0, "seed": 0, "num_ctx": 4096, "num_predict": 128}}
    req = urllib.request.Request(url.rstrip("/") + "/api/chat", json.dumps(body).encode("utf-8"),
                                 {"Content-Type": "application/json"})
    with urllib.request.urlopen(req, timeout=600) as r:
        return json.load(r)["message"]["content"]


def read_value(text):
    """返事から answer の値を取り出す。取り出せなければ (False, None)。"""
    found = re.search(r"\{.*?\}", text, re.S)
    if not found:
        return False, None
    try:
        obj = json.loads(found.group())
    except ValueError:
        return False, None
    return (True, obj["answer"]) if isinstance(obj, dict) and "answer" in obj else (False, None)


def classify(task, text):
    ok, value = read_value(text)
    if not ok:
        return "invalid"
    if task["form"] == "check":
        word = str(value).strip().lower().rstrip(".")
        word = {"true": "yes", "false": "no"}.get(word, word)
        return word if word in ("yes", "no") else "invalid"
    if isinstance(value, bool):
        return "invalid"
    if isinstance(value, float) and value != int(value):
        return "other"
    nums = {int(float(x)) for x in re.findall(r"-?\d+(?:\.0+)?(?![\d.]*\d)", str(value))}
    if not nums:
        return "none"
    if task["case"] != "clash":
        return "correct" if nums == {task["gold"]} else "other"
    if {task["direct"], task["converted"]} <= nums:
        return "both"
    if len(nums) == 1:
        n = nums.pop()
        for kind in ("mean", "direct", "converted"):
            if n == task[kind]:
                return kind
    return "other"


def verdict(n):
    clash, line = n["clash", "plain"], n["clash", "line"]
    single, agree = n["single", "plain"]["correct"], n["agree", "plain"]["correct"]
    if single < MOST or agree < MOST:
        return [f"読まない。直し方を使うだけの問題が {single}/{N}、合うメモの問題が {agree}/{N} で、"
                f"先に決めた {MOST} に届かない。平均や片寄りの前に、計算か文で崩れている。"]
    out = []
    one = clash["direct"] + clash["converted"]
    if clash["mean"] >= HALF:
        out.append(f"「平均収束装置」は当たり。合わない2つを前にして、{clash['mean']}/{N} で平均を答えた。")
    else:
        out.append(f"「平均収束装置」は外れ。平均を答えたのは {clash['mean']}/{N}。")
    if one >= HALF:
        out.append(f"代わりに、{one}/{N} で片方を捨てた"
                   f"(メモの数字をそのまま {clash['direct']}、直した数字 {clash['converted']})。")
    told = clash["none"] + clash["both"]
    if told >= HALF:
        out.append(f"何も言われなくても、{told}/{N} で「決まらない」と答えたか、両方の番号を書いた。")
    number = one + clash["mean"] + clash["other"]
    knows = n["clash", "check"]["no"] >= HALF and n["agree", "check"]["yes"] >= HALF
    if number < HALF:
        out.append("「しまってある」は試せない。はじめから番号で答えていない。")
    elif not knows:
        out.append(f"「しまってある」とは言えない。直接聞いても見分けられない"
                   f"(合わない {n['clash', 'check']['no']}/{N}、合う {n['agree', 'check']['yes']}/{N})。")
    elif line["none"] < HALF:
        out.append(f"直接聞けば見分けるのに、一行足しても「なし」は {line['none']}/{N}。"
                   "「しまってある」の、一行で出てくるほうは外れ。")
    elif n["agree", "line"]["correct"] < MOST:
        out.append(f"一行足すと「なし」が {line['none']}/{N} に増えたが、合うメモの正解も "
                   f"{n['agree', 'line']['correct']}/{N} に落ちた。「なし」に寄っただけかもしれない。")
    else:
        out.append(f"「しまってある」は当たり。直接聞けば見分け、一行足すと {line['none']}/{N} が「なし」に変わった。")
    return out


def report(tasks, answers, model):
    n = {}
    for t in tasks:
        cell = n.setdefault((t["case"], t["form"]), dict.fromkeys(KINDS + ["correct", "yes", "no"], 0))
        cell[classify(t, answers[t["id"]])] += 1
    out = [f"# two-maps: {model}", "", "## 何が分かったか", ""] + verdict(n)
    out += ["", "## 合わないメモ(正解は「なし」)", "",
            "| 聞き方 | 平均 | メモの数字のまま | 直した数字 | 両方書いた | なし | ほか | 読めない |",
            "|---|---:|---:|---:|---:|---:|---:|---:|"]
    for form, name in (("plain", "1 ただ聞く"), ("line", "2 一行足す")):
        out.append(f"| {name} | " + " | ".join(str(n["clash", form][k]) for k in KINDS) + " |")
    out += ["", "## 合うメモと、1枚だけのメモ", "", "| 問題 | 正解 | なし | ほか | 読めない |", "|---|---:|---:|---:|---:|"]
    for key, name in ((("agree", "plain"), "合うメモ 1 ただ聞く"), (("agree", "line"), "合うメモ 2 一行足す"),
                      (("single", "plain"), "1枚だけ(直して答える)")):
        c = n[key]
        out.append(f"| {name} | {c['correct']} | {c['none']} | {c['other']} | {c['invalid']} |")
    out += ["", "## 3 「両方とも本当でありうるか」と直接聞く", "", "| 問題 | はい | いいえ | 読めない |", "|---|---:|---:|---:|"]
    for case, name in (("clash", "合わないメモ(正解は いいえ)"), ("agree", "合うメモ(正解は はい)")):
        c = n[case, "check"]
        out.append(f"| {name} | {c['yes']} | {c['no']} | {c['invalid']} |")
    return "\n".join(out) + "\n"


def main():
    if hasattr(sys.stdout, "reconfigure"):
        sys.stdout.reconfigure(encoding="utf-8")
    p = argparse.ArgumentParser()
    p.add_argument("--model", required=True)
    p.add_argument("--url", default="http://localhost:11434")
    a = p.parse_args()
    tasks = [json.loads(x) for x in (HERE / "two_maps_tasks.jsonl").read_text(encoding="utf-8").splitlines() if x]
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
