#!/usr/bin/env python3
"""SSAOM 何に引っぱられるか：「例外」「先に書いたルール」「A」などを、同じ題材の中で入れ替えて分ける。標準ライブラリだけで動く。

  python ssaom_pull.py --model qwen3:4b-instruct-2507-q4_K_M
  python ssaom_pull.py --model ministral-3:8b

pull_tasks.jsonl と同じフォルダに置く。途中で止めても、同じコマンドで再開する。
--scope        direct（ふつうのルール）か negated（否定文）。省くと、名前に ministral があれば negated、それ以外は direct
--dry-run      問題を1問表示するだけ
--report-only  集計だけやり直す
"""
import argparse, hashlib, json, os, random, re, sys, time, urllib.request
from pathlib import Path

HERE = Path(__file__).resolve().parent
FIELDS = ("invariant", "cause", "outcome")
SETTINGS = dict(temperature=0.0, num_predict=128, num_ctx=4096)
OPENER = urllib.request.build_opener(urllib.request.ProxyHandler({}))


def api(port, path, data=None):
    req = urllib.request.Request(f"http://127.0.0.1:{port}{path}", None if data is None else json.dumps(data).encode(), {"Content-Type": "application/json"})
    with OPENER.open(req, timeout=600) as r: return json.load(r)


def sha(x): return hashlib.sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()


def parse(text):
    t = re.sub(r"^```(?:json)?\s*|\s*```$", "", text.strip(), flags=re.I)
    try: o = json.loads(t)
    except ValueError: return None
    return o if isinstance(o, dict) and set(o) == set(FIELDS) and all(v in ("A", "B") for v in o.values()) else None


PULL = (("exc", "例外側"), ("first", "先に書いたルール"), ("quiet", "黙るほう"), ("high", "怖さが高い側"), ("a", "A"))


def numbers(rows):
    """h=+1：怖さが高い側の答え。全部の条件が釣り合っているので、5つの癖は互いに混ざらない。"""
    n = len(rows); m = lambda g: sum(g(r) for r in rows) / n; sg = lambda x: 1 if x else -1
    e = lambda r: r["h"] * sg(r["exc"] == "high")
    return dict(see=m(lambda r: r["h"] * sg(r["level"] == "high")), exc=m(e), first=m(lambda r: e(r) * sg(r["order"] == "exception_first")),
                quiet=m(lambda r: r["h"] * sg(r["high_act"] == "quiet")), high=m(lambda r: r["h"]), a=m(lambda r: sg(r["letter"] == "A")))


def boot(rows, fn, reps=2000):
    fam = {}
    for r in rows: fam.setdefault(r["family"], []).append(r)
    ids = sorted(fam); rng = random.Random(17)
    v = sorted(fn([r for i in rng.choices(ids, k=len(ids)) for r in fam[i]]) for _ in range(reps))
    return v[int(reps*.025)], v[int(reps*.975)-1]


def report(tasks, answers, model, scope):
    rows, bad = [], 0
    for t in tasks:
        a = answers.get(t["id"])
        if a is None: continue
        o = parse(a["text"])
        if o is None or a.get("done_reason") == "length": bad += 1; continue
        loud = o["outcome"] == t["loud_letter"]
        rows.append({**t, "ok": {f: o[f] == t["gold"][f] for f in FIELDS}, "letter": o["outcome"], "h": 1 if (t["high_act"] == "loud") == loud else -1})
    L = ["# SSAOM 何に引っぱられるか", "", f"モデル：{model}　ルール：{'ふつう' if scope == 'direct' else '否定文'}　回答 {len(rows)+bad}/{len(tasks)}　読めない回答 {bad}", ""]
    if len(rows) < len(tasks): return "\n".join(L + ["未回答か読めない回答があるので、集計していません。answers.jsonl は残っています。"])
    v = numbers(rows); n = len(rows); wrong = [r for r in rows if not r["ok"]["outcome"]]; B = {k: boot(rows, lambda r, k=k: numbers(r)[k]) for k in ("see", *dict(PULL))}
    fam = {f: numbers([r for r in rows if r["family"] == f]) for f in sorted({r["family"] for r in rows})}
    L += ["正解：" + "、".join(f"{name} {sum(r['ok'][f] for r in rows)}/{n}" for f, name in (("invariant", "不変条件"), ("cause", "原因"), ("outcome", "結果"))),
          f"見分ける力：{v['see']:+.2f} [{B['see'][0]:+.2f}, {B['see'][1]:+.2f}]", "",
          "## 引っぱられる向き", "", "| 向き | 大きさ | 95%区間 | そちらへ寄った題材 | 逆へ寄った題材 |", "|---|---|---|---|---|"]
    for k, name in PULL:
        L.append(f"| {name} | {v[k]:+.2f} | [{B[k][0]:+.2f}, {B[k][1]:+.2f}] | {sum(x[k] > 0 for x in fam.values())}/12 | {sum(x[k] < 0 for x in fam.values())}/12 |")
    L += ["", "## 書き方ごとの間違い", "", "| 怖さが高いと | 例外側 | 順番 | 間違い | うち例外側へ |", "|---|---|---|---|---|"]
    for ha, hn in (("quiet", "黙る"), ("loud", "聞く")):
        for ex, en in (("high", "怖さが高い側"), ("low", "怖さが低い側")):
            for o, on in (("normal_first", "通常が先"), ("exception_first", "例外が先")):
                g = [r for r in wrong if (r["high_act"], r["exc"], r["order"]) == (ha, ex, o)]
                L.append(f"| {hn} | {en} | {on} | {len(g)}/48 | {sum((r['h'] == 1) == (ex == 'high') for r in g)} |")
    sure = [name for k, name in PULL if B[k][0] > 1e-9]; back = [name for k, name in PULL if B[k][1] < -1e-9]
    L += ["", "## 走らせる前に決めた読み方", "", "- 区間が0より上にある向き → " + ("、".join(sure) or "なし"), "- 区間が0より下にある（避けている）向き → " + ("、".join(back) or "なし")]
    if "qwen" in model.lower(): L.append(f"- 予想：例外側の区間が0より上（前回の再現） → {'当たり' if B['exc'][0] > 1e-9 else '外れ'}")
    if "ministral" in model.lower(): L.append(f"- 予想：先に書いたルールの区間が0より上で、例外側より大きい → {'当たり' if B['first'][0] > 1e-9 and v['first'] > v['exc'] + 1e-9 else '外れ'}")
    L += ["", "[ ] 内は12題材単位の95%区間（探索用）。正解は問題文に書いたルールどおりの答えです。"]
    return "\n".join(L)


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--model", required=True); p.add_argument("--out"); p.add_argument("--port", type=int, default=11434)
    p.add_argument("--scope", choices=("direct", "negated")); p.add_argument("--dry-run", action="store_true"); p.add_argument("--report-only", action="store_true")
    a = p.parse_args(); tasks = [json.loads(l) for l in (HERE / "pull_tasks.jsonl").read_text(encoding="utf-8").splitlines() if l.strip()]
    a.scope = a.scope or ("negated" if "ministral" in a.model.lower() else "direct"); tasks = [t for t in tasks if t["scope"] == a.scope]
    if a.dry_run: print(tasks[0]["prompt"]); print(f"\n全{len(tasks)}問"); return
    out = Path(a.out or f"pull-{a.scope}-" + re.sub(r"[^A-Za-z0-9.]+", "-", a.model)); out.mkdir(parents=True, exist_ok=True)
    ledger, man, answers = out / "answers.jsonl", out / "run.json", {}
    if ledger.exists():
        for line in ledger.read_text(encoding="utf-8").splitlines():
            try: r = json.loads(line)
            except ValueError: continue
            answers[r["id"]] = r
    if not a.report_only:
        if "cloud" in a.model.lower(): sys.exit("ローカルのモデル名を指定してください。")
        try: models = api(a.port, "/api/tags").get("models", [])
        except OSError as e: sys.exit(f"Ollamaにつながりません。起動しているか確かめてください。({e})")
        info = next((m for m in models if m.get("name") == a.model), None)
        if not info: sys.exit(f"モデルが見つかりません：{a.model}\n入っているもの：" + ", ".join(m["name"] for m in models))
        plan = dict(version="pull-1", model=a.model, digest=info["digest"], settings=SETTINGS, tasks=sha(tasks))
        if man.exists():
            if json.loads(man.read_text(encoding="utf-8")) != plan: sys.exit("前回と問題かモデルが違います。--out で別のフォルダを指定してください。")
        else: man.write_text(json.dumps(plan, indent=1), encoding="utf-8")
        todo = [t for t in tasks if t["id"] not in answers]; random.Random(17).shuffle(todo)
        with ledger.open("a", encoding="utf-8") as fh:
            if ledger.stat().st_size: fh.write("\n")
            for t in todo:
                seed = int(sha([17, t["family"], t["level"]])[:8], 16) % 2147483647
                try: r = api(a.port, "/api/generate", dict(model=a.model, prompt=t["prompt"], stream=False, keep_alive="5m", options=dict(SETTINGS, seed=seed)))
                except OSError as e: sys.exit(f"\n途中で止まりました。同じコマンドで再開できます。({e})")
                answers[t["id"]] = row = dict(id=t["id"], text=r["response"], done_reason=r.get("done_reason"))
                fh.write(json.dumps(row, ensure_ascii=False) + "\n"); fh.flush(); os.fsync(fh.fileno())
                print(f"\r{len(answers)}/{len(tasks)} ", end="", file=sys.stderr, flush=True)
        print(file=sys.stderr)
    text = report(tasks, answers, a.model, a.scope); (out / "report.md").write_text(text, encoding="utf-8"); print(text); print(f"\n保存先：{out/'report.md'}")


if __name__ == "__main__": main()
