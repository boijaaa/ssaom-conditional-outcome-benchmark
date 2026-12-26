"""on-paper の問題を作る。one-way 2回目の24題材をそのまま使い、答えさせ方だけを変える。"""
import json,re
from pathlib import Path
HERE=Path(__file__).resolve().parent
SRC=[json.loads(l) for l in (HERE.parent/"one-way"/"one_way_v2_tasks.jsonl").read_text(encoding="utf-8").splitlines()]
JSON='a JSON object with the key "outcome" and the value "A", "B" or "C"'
OLD=f"Return only {JSON}. No explanation."
END={"base":OLD,"numbered":OLD,
 "think":f"Think it through first. Then finish with {JSON}.",
 "write":f"First copy every premise from the passage as a numbered list, one per line. Then use the numbers to work out which option follows. Then finish with {JSON}."}
CASES={("unmet",4):"double",("met",4):"double_met",("unmet",1):"plain"}
rows=[]
for r in SRC:
    case=CASES.get((r["applies"],r["form"]))
    if r["block"]!="single" or not case: continue
    assert r["prompt"].endswith(OLD)
    body=r["prompt"][:-len(OLD)]
    passage,rest=body.split("\n\n",1)
    s=re.findall(r"[^.]+\.",passage); s=[x.strip() for x in s]; assert len(s)==5 and " ".join(s)==passage
    listed=s[0]+"\n"+"\n".join(f"{i}. {x}" for i,x in enumerate(s[1:],1))
    for way,end in END.items():
        p=(listed+"\n\n"+rest if way=="numbered" else body)+end
        rows.append(dict(id=f'{r["theme"]}/{case}/{way}',theme=r["theme"],case=case,way=way,roles=r["roles"],prompt=p,gold=r["gold"]))
# 短い返事で済む問題を先に、長い返事の問題を後にする
rows.sort(key=lambda r:["base","numbered","think","write"].index(r["way"]))
(HERE/"on_paper_tasks.jsonl").write_text("".join(json.dumps(r)+"\n" for r in rows),encoding="utf-8",newline="\n")
