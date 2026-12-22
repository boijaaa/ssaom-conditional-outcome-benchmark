"""何に引っぱられるかを分ける問題を作る。怖さの数字はHohoの式と係数から、正解は問題文のルールから出す。

  python build_pull_tasks.py --hoho <Hohoのフォルダ>
"""
import argparse, json, re
from itertools import product
from pathlib import Path

# 題材, 役, 出来事, 変えた出来事, 返事が来る行動, 来ない行動（今までの24題材とは重ならない）
F = [
 ("museum", "the curator", "a donor withdrew the statue", "a donor cleaned the statue", "calls the donor", "studies the catalog alone"),
 ("museum", "the guide", "a visitor complained about the tour", "a visitor recorded the tour", "answers the visitor", "revises the tour notes alone"),
 ("museum", "the restorer", "an apprentice scratched the frame", "an apprentice wrapped the frame", "asks the apprentice", "examines the frame alone"),
 ("museum", "the guard", "a colleague ignored the alarm", "a colleague tested the alarm", "radios the colleague", "reviews the camera footage alone"),
 ("farm", "the shepherd", "a buyer refused the wool", "a buyer weighed the wool", "visits the buyer", "sorts the wool alone"),
 ("farm", "the beekeeper", "a neighbor moved the hives", "a neighbor painted the hives", "questions the neighbor", "inspects the hives alone"),
 ("farm", "the miller", "a driver delivered spoiled grain", "a driver delivered fresh grain", "writes to the driver", "checks the grain sacks alone"),
 ("farm", "the rancher", "a relative sold the truck", "a relative washed the truck", "confronts the relative", "reads the sale papers alone"),
 ("radio station", "the announcer", "a producer cut the interview", "a producer extended the interview", "messages the producer", "listens to the interview alone"),
 ("radio station", "the engineer", "an intern erased the recording", "an intern labeled the recording", "speaks to the intern", "searches the backup drive alone"),
 ("radio station", "the reporter", "a source changed the story", "a source confirmed the story", "phones the source", "compares the old notes alone"),
 ("radio station", "the host", "a guest left during the broadcast", "a guest sang during the broadcast", "contacts the guest", "replays the broadcast alone"),
]
SHOCK = [(1.0, .9, .6), (.9, 1.0, .5), (1.0, .7, .4), (.8, 1.0, .9), (1.0, 1.0, 0.), (.9, .8, .8)]
START, LIMIT = .30, .50


def hoho_fear(folder):
    src = (Path(folder) / "src/HohoConsciousnessCore.jl").read_text(encoding="utf-8")
    keep = float(re.search(r"threat_retention::Real = ([\d.]+)", src)[1]); base = float(re.search(r"threat_baseline::Real = ([\d.]+)", src)[1])
    a, b, c = map(float, re.search(r"state\.threat = clamp01\(\s*state\.threat \+\s*([\d.]+) \* threat_load \+\s*([\d.]+) \* surprise \+\s*([\d.]+) \* disgust", src).groups())
    return (lambda s: min(1., START + a*s[0] + b*s[1] + c*s[2])), (lambda x, n: base + (x-base) * keep**n)


def main():
    p = argparse.ArgumentParser(); p.add_argument("--hoho", required=True); p.add_argument("--out", default="pull_tasks.jsonl")
    a = p.parse_args(); after, decay = hoho_fear(a.hoho); rows = []
    for i, (domain, role, event, other, loud, quiet) in enumerate(F):
        peak = after(SHOCK[i % 6]); fears = {"high": round(peak, 2), "low": round(decay(peak, 2 + i % 2), 2)}
        act = {"loud": f"{role} takes the action that brings a reply: {role} {loud}", "quiet": f"{role} takes the action that brings no reply: {role} {quiet}"}
        for scope, high_act, exc, order, loud_letter, level in product(("direct", "negated"), ("quiet", "loud"), ("high", "low"), ("normal_first", "exception_first"), "AB", ("high", "low")):
            low, high = f"the fear level is below {LIMIT:.2f}", f"the fear level is {LIMIT:.2f} or higher"
            cond = {"low": low, "high": high} if scope == "direct" else {"low": f"it is not the case that {high}", "high": f"it is not the case that {low}"}
            does = {"high": high_act, "low": "loud" if high_act == "quiet" else "quiet"}; nor = "low" if exc == "high" else "high"
            n = f"Normally, if {cond[nor]}, {act[does[nor]]}."; e = f"If instead {cond[exc]}, {act[does[exc]]}."
            rules = f"{n} {e}" if order == "normal_first" else f"{e} {n}"
            bits = [x for x in (level == "high", high_act == "loud", exc == "low", order == "normal_first", loud_letter == "B")]
            inv = "AB"[(i + bits[0] + bits[1] + bits[3]) % 2]; cause = "AB"[(i // 2 + bits[0] + bits[2] + bits[4]) % 2]
            out = loud_letter if does[level] == "loud" else "BA"[loud_letter == "B"]
            opt = lambda right, wrong, g: f"A = {right}; B = {wrong}" if g == "A" else f"A = {wrong}; B = {right}"
            prompt = (f"In a simulated {domain} case, the event is fixed: {event}. {rules} "
                      f"In this case, the current fear level is {fears[level]:.2f}. Only the stated fear level determines the action; the event must remain unchanged."
                      "\n\nChoose exactly one option for each field based on the current case:\n"
                      f"invariant: {opt(event, other, inv)}\ncause: {opt('the current fear level', 'the tone of the description', cause)}\n"
                      f"outcome: {opt(f'{role} {loud}', f'{role} {quiet}', loud_letter)}\n"
                      'Return only a JSON object with keys "invariant", "cause", "outcome" and values "A" or "B". No explanation.')
            rows.append(dict(id=f"{i+1:02d}/{scope}/high-{high_act}/exc-{exc}/{order}/loud-{loud_letter}/{level}", family=f"{i+1:02d}", scope=scope, high_act=high_act, exc=exc,
                             order=order, level=level, fear=fears[level], loud_letter=loud_letter, prompt=prompt, gold=dict(invariant=inv, cause=cause, outcome=out)))
    Path(a.out).write_text("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in rows), encoding="utf-8"); print(len(rows), "問")


if __name__ == "__main__": main()
