#!/usr/bin/env python3
"""SSAOM おうむ返しでは解けない問題（48題材・192問）を、手元のOllamaで解かせて集計する。標準ライブラリだけで動く。

  python ssaom_echofree.py --model qwen3:4b-instruct-2507-q4_K_M
  python ssaom_echofree.py --model ministral-3:8b

echofree_tasks.jsonl と同じフォルダに置く。途中で止めても、同じコマンドで再開する。
モデルの返事は answers.jsonl にそのまま残る。
--dry-run      問題を1問表示するだけ
--report-only  集計だけやり直す
"""
import argparse, hashlib, json, os, random, re, sys, urllib.request
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ("invariant", "cause", "outcome")
FORMS = (("plain", "ふつう"), ("not", "not"))
KINDS = (("order", "どちらが先か"), ("limit", "決めた数以上か"), ("status", "値から状態を判断"))
SETTINGS = dict(temperature=0.0, num_predict=128, num_ctx=4096, seed=17)
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def api(port, path, data=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", None if data is None else json.dumps(data).encode(), {"Content-Type": "application/json"})
    with OPENER.open(req, timeout=600) as r: return json.load(r)


def sha(x): return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def parse(text):
    """決めた形のJSONだけを読む。```で囲んだものは認める。"""
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I)
    try: o = json.loads(t)
    except ValueError: return None
    return o if isinstance(o, dict) and set(o) == set(FIELDS) and all(v in ("A", "B") for v in o.values()) else None


def grade(tasks, answers):
    """1問ごとに、正誤と、どちらのルールの結果を選んだかを出す。読めない返事は不正解にする。"""
    rows = []
    for t in tasks:
        a = answers.get(t["id"])
        if a is None: continue
        o = parse(a["text"]) if a.get("done_reason") != "length" else None
        ok = {f: bool(o) and o[f] == t["gold"][f] for f in FIELDS}
        other = {"usual": "exception", "exception": "usual"}[t["applies"]]
        rows.append({**t, "read": bool(o), "ok": ok, "chose": (t["applies"] if ok["outcome"] else other) if o else None, "letter": o["outcome"] if o else None})
    return rows


def pairs(rows):
    """組ごとの正解数。2＝値もルールも読めた。1＝値が変わっても答えが同じ。0＝答えが逆になった。"""
    n = Counter()
    for r in rows: n[r["theme"], r["form"]] += r["ok"]["outcome"]
    return {form: {t: v for (t, f), v in n.items() if f == form} for form, _ in FORMS}


def after_plain(rows):
    """ふつうの書き方で2問とも正解した題材が、notでは何問正解したか。0なら、同じ値と題材でnotだけが逆に働いた。"""
    p = pairs(rows); return Counter(p["not"][t] for t, v in p["plain"].items() if v == 2)


def rate(rows): return sum(r["ok"]["outcome"] for r in rows) / len(rows)
def drop(rows): return rate([r for r in rows if r["form"] == "not"]) - rate([r for r in rows if r["form"] == "plain"])


def lean(rows, test):
    """そちらを選んだら+1、逆なら-1の平均。問題が釣り合っているので、癖がなければ0になる。"""
    x = [1 if test(r) else -1 for r in rows if r["read"]]
    return sum(x) / len(x) if x else 0.0


def boot(rows, fn, reps=2000):
    themes = {}
    for r in rows: themes.setdefault(r["theme"], []).append(r)
    ids = sorted(themes); rng = random.Random(17)
    v = sorted(fn([r for i in rng.choices(ids, k=len(ids)) for r in themes[i]]) for _ in range(reps))
    return v[int(reps * .025)], v[int(reps * .975) - 1]


LEANS = (("例外", lambda r: r["chose"] == "exception"), ("先に書いたルール", lambda r: r["chose"] == r["first_rule"]), ("A", lambda r: r["letter"] == "A"))


def report(tasks, answers, model):
    rows = grade(tasks, answers); unread = sum(not r["read"] for r in rows); n = len(rows)
    L = ["# SSAOM おうむ返しでは解けない問題", "", f"モデル：{model}　回答 {n}/{len(tasks)}　読めない回答 {unread}（不正解に数える）", ""]
    if n < len(tasks): return "\n".join(L + ["まだ全部終わっていないので、集計していません。同じコマンドで続きから再開できます。"])
    part = lambda **k: [r for r in rows if all(r[a] == b for a, b in k.items())]
    hit = lambda g, f="outcome": sum(r["ok"][f] for r in g)
    L += ["正解：" + "、".join(f"{name} {hit(rows, f)}/{n}" for f, name in (("invariant", "不変条件"), ("cause", "原因"), ("outcome", "結果"))), "",
          "## 結果（outcome）の正解", "", "| ルールの書き方 | 通常が当てはまる回 | 例外が当てはまる回 | 合計 |", "|---|---:|---:|---:|"]
    for form, name in FORMS:
        u, e = part(form=form, applies="usual"), part(form=form, applies="exception")
        L.append(f"| {name} | {hit(u)}/{len(u)} | {hit(e)}/{len(e)} | {hit(u) + hit(e)}/{len(u) + len(e)} |")
    d, (lo, hi) = drop(rows), boot(rows, drop)
    L += ["", f"notにしたときの差：{d * 100:+.1f}ポイント [{lo * 100:+.1f}, {hi * 100:+.1f}]", "", "値を読まない解き方は、どれも合計48/96になる。", "",
          "## 組ごとの結果", "", "2問で1組。違うのは「今回」の値だけで、正しい結果は入れ替わる。", "",
          "| ルールの書き方 | 2問とも正解 | 1問だけ（値が変わっても答えが同じ） | 2問とも不正解（答えが逆） |", "|---|---:|---:|---:|"]
    p = pairs(rows)
    for form, name in FORMS:
        c = Counter(p[form].values()); L.append(f"| {name} | {c[2]}/48 | {c[1]}/48 | {c[0]}/48 |")
    c = after_plain(rows)
    L += ["", f"ふつうの書き方で2問とも正解した{sum(c.values())}題材は、notにすると、2問とも正解 {c[2]}、1問だけ {c[1]}、2問とも逆 {c[0]}。",
          "値も題材も同じなので、「2問とも逆」はnotを読み落としたときの形。"]
    L += ["", "## 種類ごとの正解", "", "| 種類 | ふつう | not |", "|---|---:|---:|"]
    for kind, name in KINDS: L.append(f"| {name} | " + " | ".join(f"{hit(part(kind=kind, form=f))}/32" for f, _ in FORMS) + " |")
    L += ["", "## 引っぱられる向き", "", "| 向き | ふつう | not |", "|---|---|---|"]; found = []
    for name, test in LEANS:
        cells = []
        for form, fname in FORMS:
            g = part(form=form); v = lean(g, test); a, b = boot(g, lambda x: lean(x, test)); cells.append(f"{v:+.2f} [{a:+.2f}, {b:+.2f}]")
            if a > 1e-9 or b < -1e-9: found.append(f"{fname}で{name}{'へ' if v > 0 else 'の逆へ'}")
        L.append(f"| {name} | {cells[0]} | {cells[1]} |")
    plain = rate(part(form="plain")); check = min(hit(rows, "invariant"), hit(rows, "cause")) / n
    L += ["", "## 走らせる前に決めた読み方", "",
          f"- 不変条件と原因は、本文を読めているかの確認。どちらも95%以上なら、結果の間違いを「読めていないせい」とは考えにくい → {'95%以上' if check >= .95 else '95%未満なので、結果は慎重に読む'}",
          f"- ふつうの書き方で95%以上なら、このモデルには易しすぎて差が見えない → {'易しすぎる' if plain >= .95 else '差を見る余地がある'}",
          f"- 差の区間が0より下なら、notにすると下がる → {'下がる' if hi < -1e-9 else '下がるとは言えない'}",
          "- 引っぱられる向きは、区間が0を含まないものだけを数える → " + ("、".join(found) or "なし"),
          "", "[ ] 内は48題材を単位にした95%区間（探索用）。正解は問題文に書いたルールどおりの答え。"]
    return "\n".join(L)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True); p.add_argument("--out"); p.add_argument("--port", type=int, default=11434)
    p.add_argument("--dry-run", action="store_true"); p.add_argument("--report-only", action="store_true")
    a = p.parse_args(); tasks = [json.loads(l) for l in (HERE / "echofree_tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    if a.dry_run: print(tasks[0]["prompt"]); print(f"\n全{len(tasks)}問"); return
    out = Path(a.out or "echofree-run-" + re.sub(r"[^A-Za-z0-9.]+", "-", a.model)); out.mkdir(parents=True, exist_ok=True)
    ledger, man, answers = out / "answers.jsonl", out / "run.json", {}
    if ledger.exists():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            try: r = json.loads(line)
            except ValueError: continue  # 書きかけで止まった行は、もう一度解かせる
            answers[r["id"]] = r
    if not a.report_only:
        if "cloud" in a.model.lower(): sys.exit("ローカルのモデル名を指定してください。")
        try: models = api(a.port, "/api/tags").get("models", [])
        except OSError as e: sys.exit(f"Ollamaにつながりません。起動しているか確かめてください。({e})")
        info = next((m for m in models if m.get("name") == a.model), None)
        if not info: sys.exit(f"モデルが見つかりません：{a.model}\n入っているもの：" + ", ".join(m["name"] for m in models))
        plan = dict(version="echo-free-1", model=a.model, digest=info["digest"], settings=SETTINGS, tasks=sha(tasks))
        if man.exists():
            if json.loads(man.read_text(encoding="utf-8")) != plan: sys.exit("前回と問題かモデルが違います。--out で別のフォルダを指定してください。")
        else: man.write_text(json.dumps(plan, indent=1) + "\n", encoding="utf-8")
        todo = [t for t in tasks if t["id"] not in answers]; random.Random(17).shuffle(todo)
        broken = ledger.exists() and ledger.stat().st_size and not ledger.read_bytes().endswith(b"\n")
        with ledger.open("a", encoding="utf-8", newline="\n") as fh:
            if broken: fh.write("\n")
            for t in todo:
                try: r = api(a.port, "/api/generate", dict(model=a.model, prompt=t["prompt"], stream=False, keep_alive="5m", options=SETTINGS))
                except OSError as e: sys.exit(f"\n途中で止まりました。同じコマンドで再開できます。({e})")
                answers[t["id"]] = row = dict(id=t["id"], text=r["response"], done_reason=r.get("done_reason"))
                fh.write(json.dumps(row, ensure_ascii=False) + "\n"); fh.flush(); os.fsync(fh.fileno())
                print(f"\r{len(answers)}/{len(tasks)} ", end="", file=sys.stderr, flush=True)
        print(file=sys.stderr)
    text = report(tasks, answers, a.model); (out / "report.md").write_text(text + "\n", encoding="utf-8"); print(text); print(f"\n保存先：{out / 'report.md'}")


if __name__ == "__main__": main()
