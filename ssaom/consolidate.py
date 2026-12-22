"""Offline inventory and report-derived integration; no model calls."""
from __future__ import annotations
from collections import Counter
from hashlib import sha256
from pathlib import Path
import json
from . import baseline, diagnostic, framing, markers, syntax, generalization, interaction, salience, dissociation
from .collect import write_json
from .review import FIELDS

DATASETS=(
    ("v051","baseline-test-100","default",baseline.load_baseline),
    ("v052","diagnostic-test-400","diagnostic_v052",diagnostic.load),
    ("v053","framing-test-400","framing_v053",framing.load),
    ("v054","markers-test-1200","markers_v054",markers.load),
    ("v055","syntax-test-400","syntax_v055",syntax.load),
    ("v056","generalization-test-400","generalization_v056",generalization.load),
    ("v057","interaction-test-384","interaction_v057",interaction.load),
    ("v058","salience-test-480","salience_v058",salience.load),
    ("v059","dissociation-test-384","dissociation_v059",dissociation.load),
)
FILES={"v051":["baseline_results.json"],"v052":["results/v052/diagnostic-ministral.json"],
       "v053":["results/v053/framing-comparison.json"],"v054":["results/v054/marker-pilot.json"],
       **{v:[f"results/{v}/{prefix}-{model}.json" for model in ("ministral","qwen")]
          for v,prefix in (("v055","syntax"),("v056","generalization"),("v057","interaction"),("v058","salience"),("v059","dissociation"))}}
def _hash(p):return sha256(p.read_bytes()).hexdigest()
def _read(p):return json.loads(p.read_text(encoding="utf-8"))
def _metric(k,n):
    diagnostic.require(type(k) is int and type(n) is int and 0<=k<=n,"invalid aggregate counts")
    return {"correct":k,"n":n,"rate":k/n if n else None}
def _merge(summaries):
    all_fields={f:_metric(sum(s["fields"][f]["eligible"]["correct"] for s in summaries),
                          sum(s["fields"][f]["eligible"]["n"] for s in summaries)) for f in FIELDS}
    exact=[s.get("exact_match",s.get("core_exact_match")) for s in summaries]
    return {"planned":sum(s["planned"] for s in summaries),"completed":sum(s["completed"] for s in summaries),
            "fields":all_fields,"core_exact":_metric(sum(v["correct"] for v in exact),sum(v["n"] for v in exact))}
def _summary(version,r,dataset_ids):
    did=dataset_ids[version]
    if version=="v051":
        diagnostic.require(r["baseline_id"]==did,"baseline report dataset mismatch")
        return {"model":r["model"],"model_digest":r["model_digest"],"run_id":r["run_id"],
                "dataset_id":did,"planned":r["scheduled"],"completed":r["completed"],
                "fields":{f:_metric(r["fields"][f]["correct"],r["fields"][f]["n"]) for f in FIELDS},
                "core_exact":_metric(r["exact_match"]["correct"],r["exact_match"]["n"]),
                "provenance":"transcribed author-supplied aggregate"}
    diagnostic.require(r["complete"] is True,"incomplete archived report")
    if version=="v053":
        diagnostic.require(r["legacy_diagnostic_id"]==dataset_ids["v052"] and r["symmetric_diagnostic_id"]==did,"framing report dataset mismatch")
        rows=[r["symmetric_overall"]];run=r["symmetric_run_id"]
    elif version=="v054":
        diagnostic.require(r["marker_diagnostic_id"]==did and r["neutral_diagnostic_id"]==dataset_ids["v053"] and r["scope"]=="pilot","marker report dataset mismatch")
        rows=[r["summaries"][k]["overall"] for k in ("A","B","C")];run=r["marker_run_id"]
    else:
        diagnostic.require(r["diagnostic_id"]==did,"report dataset mismatch")
        run=r["run_id"]
        if version in ("v055","v056"):rows=[v["overall"] for v in r["summaries"].values()]
        elif version=="v059":rows=list(r["arms"].values())
        else:rows=[r["overall"]]
    q=_merge(rows);diagnostic.require(q["planned"]==q["completed"],"archived run incomplete")
    return {**q,"model":r["model"]["name"],"model_digest":r["model"]["digest"],"run_id":run,
            "dataset_id":did,"provenance":"author-supplied machine aggregate; not raw-ledger-verified"}
def _anchor_replay(old,mid,new):
    counts={"v057_to_v058":Counter(),"v058_to_v059":Counter(),"three_runs":Counter()}
    assignment=mid["design"]["normal_truth_assignment"]
    for case in new["case_results"].values():
        f=case["family_id"];nt=str(assignment[f]).lower();ct=str(case["current_truth"]).lower()
        scope="direct" if case["scope"]=="direct" else "negated"
        neg=str(scope=="negated").lower();o=case["rule_order"];role=case["condition"]
        a=old["family_outcomes"][f]["outcomes"][f"i/{scope}/{o}/{nt}/{ct}"]["correct"]
        b=mid["family_outcomes"][f]["outcomes"][f"true/true/{neg}/{neg}/{o}/{role}"]["correct"]
        c=case["arms"]["baseline"]["correct"]["outcome"]
        diagnostic.require(all(type(x) is int and x in (0,1) for x in (a,b,c)),"invalid replay value")
        counts["v057_to_v058"][(a,b)]+=1;counts["v058_to_v059"][(b,c)]+=1;counts["three_runs"][(a,b,c)]+=1
    return {key:{"n":sum(v.values()),"agreement":sum(n for k,n in v.items() if len(set(k))==1),
                 "patterns":{"".join(map(str,k)):n for k,n in sorted(v.items())}} for key,v in counts.items()}

def integrate(directory):
    root=Path(directory);datasets={};ids={};prompts=set();all_rows=0
    for v,folder,config,loader in DATASETS:
        dp=root/"examples"/folder;m,_,rows=loader(dp)
        ids[v]=m.get("diagnostic_id",m.get("baseline_id"))
        all_rows+=len(rows);prompts.update(t["prompt"] for t in rows)
        datasets[v]={"dataset_id":ids[v],"configuration":config,"rows":len(rows),
                     "sha256_tasks":_hash(dp/"tasks_test.jsonl"),"path":f"examples/{folder}/tasks_test.jsonl"}
    reports=[];raw={};seen=set()
    for v,paths in FILES.items():
        for name in paths:
            p=root/name;r=_read(p);row=_summary(v,r,ids)
            diagnostic.require(row["run_id"] not in seen,"duplicate fresh-run provenance")
            seen.add(row["run_id"])
            raw[v,row["model"]]=r
            reports.append({"version":v,"path":name,"sha256":_hash(p),**row})
    replay={}
    for model in ("ministral-3:8b","qwen3:4b-instruct-2507-q4_K_M"):
        replay[model]=_anchor_replay(*(raw[v,model] for v in ("v057","v058","v059")))
        diagnostic.require(replay[model]["three_runs"]["n"]==96,"unexpected anchor count")
    total=sum(r["completed"] for r in reports)
    return {"version":"1.0.0","new_model_requests":0,"raw_response_ledgers_bundled":False,
            "archived_reports":len(reports),"completed_generation_requests_reported":total,
            "completed_by_model":dict(Counter({m:sum(r["completed"] for r in reports if r["model"]==m)
                                                for m in sorted({r["model"] for r in reports})})),
            "dataset_configurations":len(datasets),"dataset_rows":all_rows,"exact_distinct_prompts":len(prompts),
            "datasets":datasets,"runs":reports,"anchor_replay":replay,
            "limitations":["Counts are reported completed generation requests, not independent tasks, unique prompts or unique model responses.",
             "Comparison v053 counts only its symmetric run; v054 counts only A/B/C new pilot observations, not reused references.",
             "The full v054 extension is bundled but was not fully evaluated.",
             "Manifest checks and aggregate-derived comparisons do not independently verify the original raw observations.",
             "Do not pool diagnostic panels as a single model score; arms, prompts, repetitions and oracle assistance differ."]}

def export(directory,output):
    data=integrate(directory);write_json(output,data);return data
