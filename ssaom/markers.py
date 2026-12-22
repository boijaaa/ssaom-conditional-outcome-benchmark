"""Separate the two discourse markers on the symmetric if-then scaffold.

A/B/C are newly generated prompts. D is the exact existing v0.5.3 prompt.
The fixed-presentation first stage is 300 new responses + 100 old D responses;
the full extension is 1,200 new + 400 old D. No training or answer repair.
"""
from __future__ import annotations
from collections import defaultdict
from itertools import product
from pathlib import Path
import json
import re

from . import diagnostic as d, framing as f
from .baseline import render_prompt
from .collect import canonical, digest, read_jsonl, write_json
from .reward import load_model
from .review import FIELDS

VERSION="marker-ablation-v0.5.4"
NEUTRAL_ID="72f611a0568be00034f6624d"
# Labels A/B/C/D here are framing cells, not model answer letters.
LEVELS={"A":(1,1),"B":(1,0),"C":(0,1),"D":(0,0)}
NEW_CELLS=("A","B","C")
LIMITATIONS=[
    "All prompts derive from 100 baseline cases, 50 augmented families and 20 parent families across two domains.",
    "Pilot fixes normal-first rule order and original A/B mappings; full extension crosses both orders and both joint mappings.",
    "The pilot was chosen after seeing v0.5.3 aggregates; this is an exploratory fixed-presentation follow-up, not an untouched confirmatory sample.",
    "Normally, if P, then X differs from v0.5.2's Normally, P; then X. A is a new both-marker control, not a reuse of v0.5.2.",
    "D is reused from v0.5.3. A/B/C are new generations. Matching model, seed and settings does not control runtime drift between runs.",
    "Edits test particular strings in this scaffold, not universal marker semantics, isolated token effects, or private reasoning.",
    "Main effects average over the other marker. Interaction is A-B-C+D; a negative accuracy effect indicates harm.",
    "Paired contrasts require all markers and both current conditions within the chosen family scope. Partial eligible-pair transitions use their own denominators.",
    "Parent-family bootstrap intervals (2,000 domain-stratified resamples) are exploratory and not multiplicity-adjusted. Raw observation audits require the original ledgers."
]

def is_pilot(t):
    return t["rule_order"]=="normal_first" and t["option_position"]=="original"

def _rewrite(context,order,cell,reverse=False):
    d.require(cell in LEVELS and order in d.ORDERS,"invalid factor")
    normal,instead=LEVELS[cell]
    normal_intro="Normally, if " if normal else "If "
    reversal_intro="If instead " if instead else "If "
    intros=(normal_intro,reversal_intro) if order=="normal_first" else (reversal_intro,normal_intro)
    endings=r"([^.,]+?), then ([^.]+?)\."
    prefixes=intros if reverse else ("If ","If ")
    pat=re.compile(re.escape(prefixes[0])+endings+" "+re.escape(prefixes[1])+endings+r"(?= In this case, )")
    matches=list(pat.finditer(context))
    d.require(len(matches)==1,"expected exactly one paired rule span before current case")
    m=matches[0]
    out=("If ","If ") if reverse else intros
    return context[:m.start()]+f"{out[0]}{m[1]}, then {m[2]}. {out[1]}{m[3]}, then {m[4]}."+context[m.end():]

def variant(t,cell):
    d.require(t["source"]==f.VERSION and cell in NEW_CELLS,"unexpected neutral source or marker cell")
    context=_rewrite(t["context"],t["rule_order"],cell)
    d.require(_rewrite(context,t["rule_order"],cell,True)==t["context"],"nonreversible marker edit")
    n,i=LEVELS[cell]
    return {**t,"source":VERSION,"task_id":digest([VERSION,t["task_id"],cell])[:24],
            "neutral_task_id":t["task_id"],"marker_cell":cell,"normally_marker":n,
            "instead_marker":i,"pilot":is_pilot(t),"framing":"symmetric_scaffold_with_markers",
            "context":context,"prompt":render_prompt(context,t["options"])}

def reconstruct(t):
    d.require(t["source"]==VERSION and t["marker_cell"] in NEW_CELLS,"unexpected marker row")
    context=_rewrite(t["context"],t["rule_order"],t["marker_cell"],True)
    old={k:v for k,v in t.items() if k not in ("marker_cell","normally_marker","instead_marker","pilot","neutral_task_id")}
    old.update(source=f.VERSION,task_id=t["neutral_task_id"],framing="symmetric_if_then",context=context,prompt=render_prompt(context,t["options"]))
    d.require(variant(old,t["marker_cell"])==t,"marker task has unintended mutations")
    return old

def validate(tasks):
    d.require(len(tasks)==1200 and len({t["task_id"] for t in tasks})==1200 and len({t["prompt"] for t in tasks})==1200,"expected 1,200 distinct new marker prompts")
    by_neutral=defaultdict(dict)
    for t in tasks:
        base=reconstruct(t)
        group=by_neutral[base["task_id"]]
        d.require(t["marker_cell"] not in group,"duplicate marker cell")
        group[t["marker_cell"]]=base
    d.require(len(by_neutral)==400,"expected 400 neutral source prompts")
    originals=[]
    for g in by_neutral.values():
        d.require(set(g)==set(NEW_CELLS) and g["A"]==g["B"]==g["C"],"unmatched marker variants")
        originals.append(g["A"])
    _,design=f.validate(originals)
    d.require(sum(t["pilot"] for t in tasks)==300,"pilot must have 300 new prompts")
    pilot=[t for t in tasks if t["pilot"]]
    for c,m in product(d.CONDITIONS,NEW_CELLS):
        rows=[t for t in pilot if t["condition"]==c and t["marker_cell"]==m]
        d.require(len(rows)==50,"unbalanced pilot")
        for field in FIELDS:
            d.require(sum(t["gold_answers"][field]=="A" for t in rows)==25,"unbalanced pilot answer labels")
    return originals,design

def build(source_dir,directory):
    old,model,neutral=f.load(source_dir)
    d.require(old["diagnostic_id"]==NEUTRAL_ID,"unexpected neutral dataset")
    tasks=[variant(t,c) for t in neutral for c in NEW_CELLS]
    recovered,design=validate(tasks)
    d.require(recovered==neutral and design==old["design"],"neutral reconstruction mismatch")
    m={"diagnostic_version":VERSION,"neutral_diagnostic_id":old["diagnostic_id"],
       "neutral_tasks_digest":old["tasks_digest"],"neutral_manifest":old,
       "reward_model_digest":model["digest"],"tasks_digest":digest(tasks),"design":design,
       "new_tasks":1200,"reference_tasks":400,"pilot_new_tasks":300,"pilot_reference_tasks":100,
       "levels":{k:{"normally":v[0],"instead":v[1]} for k,v in LEVELS.items()},
       "manipulation":"Only add Normally, before the normal if-clause (lowercasing if), and/or instead after If in the reversal clause; preserve if-then scaffold, facts, labels and options.",
       "training_executed":False,"repair_enabled":False}
    m["diagnostic_id"]=digest(m)[:24]
    directory=Path(directory)
    d.require(not directory.exists() or not any(directory.iterdir()),"use a new or empty markers directory")
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/"markers_manifest.json",m)
    write_json(directory/"reward_model.json",model)
    (directory/"tasks_test.jsonl").write_text("".join(canonical(t)+"\n" for t in tasks),encoding="utf-8")
    return m

def load(directory):
    directory=Path(directory)
    m=json.loads((directory/"markers_manifest.json").read_text(encoding="utf-8"))
    d.require(m["diagnostic_version"]==VERSION and m["neutral_diagnostic_id"]==NEUTRAL_ID,"unknown marker dataset")
    d.require(digest({k:v for k,v in m.items() if k!="diagnostic_id"})[:24]==m["diagnostic_id"],"marker manifest digest mismatch")
    source=m["neutral_manifest"]
    d.require(source["diagnostic_id"]==NEUTRAL_ID and digest({k:v for k,v in source.items() if k!="diagnostic_id"})[:24]==NEUTRAL_ID,"neutral manifest digest mismatch")
    model=load_model(directory);tasks=read_jsonl(directory/"tasks_test.jsonl")
    d.require(model["digest"]==m["reward_model_digest"]==source["reward_model_digest"] and digest(tasks)==m["tasks_digest"],"data or reward digest mismatch")
    neutral,design=validate(tasks)
    d.require(design==m["design"]==source["design"] and digest(neutral)==m["neutral_tasks_digest"]==source["tasks_digest"],"neutral reconstruction or design mismatch")
    return m,model,tasks

def run(directory,output,model,scope="pilot",**kw):
    d.require(scope in ("pilot","full"),"invalid run scope")
    r=d.run(directory,output,model,loader=load,max_total=300 if scope=="pilot" else None,**kw)
    r["scope"]=scope
    if r.get("dry_run"):
        r["scope_scheduled"]=300 if scope=="pilot" else 1200
    return r

def _contrasts(groups,scope):
    """Complete-family estimands; all factors from the same eligible cohort."""
    estimates=defaultdict(list)
    presentations=(d.CELLS[0],) if scope=="pilot" else d.CELLS
    expected=set(product(d.CONDITIONS,presentations,LEVELS))
    for rows in groups.values():
        if set(rows)!=expected or not all(d._eligible(e,"outcome") for e in rows.values()):continue
        t=next(iter(rows.values()))["task"]
        def add(k,v):estimates[k].append((t["domain"],t["parent_family_id"],v))
        by_condition={}
        for condition in d.CONDITIONS:
            rates={m:sum(d._correct(rows[(condition,p,m)],"outcome") for p in presentations)/len(presentations) for m in LEVELS}
            a,b,c,base=(rates[x] for x in LEVELS)
            effects={
                "normally_main":(a+b-c-base)/2,
                "instead_main":(a+c-b-base)/2,
                "interaction":a-b-c+base,
                "normally_only_vs_D":b-base,
                "instead_only_vs_D":c-base,
                "both_vs_D":a-base,
                "instead_given_normally":a-b,
                "normally_given_instead":a-c,
                **{f"{k}_accuracy":v for k,v in rates.items()}
            }
            by_condition[condition]=effects
            for k,v in effects.items():add(f"{condition}/{k}",v)
        n,r=by_condition["normal"],by_condition["reversal"]
        for k in ("normally_main","instead_main","interaction","normally_only_vs_D","instead_only_vs_D","both_vs_D"):
            add(f"overall/{k}",(n[k]+r[k])/2)
            add(f"condition_x/{k}",r[k]-n[k])
        for m in LEVELS:add(f"condition_gap/{m}",r[f"{m}_accuracy"]-n[f"{m}_accuracy"])
    stats=("normally_main","instead_main","interaction","normally_only_vs_D","instead_only_vs_D","both_vs_D","instead_given_normally","normally_given_instead",*(f"{m}_accuracy" for m in LEVELS))
    names=[f"{c}/{k}" for c in d.CONDITIONS for k in stats]
    names += [f"{prefix}/{k}" for prefix in ("overall","condition_x") for k in stats[:6]]
    names += [f"condition_gap/{m}" for m in LEVELS]
    return {k:d._effect(estimates[k],len(groups)) for k in names}

def compare(directory,run_dir,neutral_dir,neutral_run_dir,scope="pilot"):
    d.require(scope in ("pilot","full"),"invalid analysis scope")
    source,oldman,olde,oldstatus=d.load_entries(neutral_dir,neutral_run_dir,loader=f.load)
    new,newman,newe,newstatus=d.load_entries(directory,run_dir,loader=load)
    d.require(source["diagnostic_id"]==new["neutral_diagnostic_id"] and source["tasks_digest"]==new["neutral_tasks_digest"],"unmatched neutral source")
    for k in ("model_name","model","settings","seed","source","reward_model_digest"):
        d.require(oldman[k]==newman[k],f"cross-version run mismatch: {k}")
    by_neutral={e["task"]["task_id"]:e for e in olde}
    chosen_new=[e for e in newe if scope=="full" or e["task"]["pilot"]]
    chosen_old=[e for e in olde if scope=="full" or is_pilot(e["task"])]
    by_cell=defaultdict(list)
    groups=defaultdict(dict)
    def add(cell,e):
        t=e["task"];by_cell[cell].append(e)
        key=(t["condition"],(t["rule_order"],t["option_position"]),cell)
        fam=groups[t["family_id"]]
        d.require(key not in fam,"duplicate family marker cell")
        fam[key]=e
    for e in chosen_old:add("D",e)
    for e in chosen_new:
        t=e["task"];old=by_neutral[t["neutral_task_id"]]
        d.require(variant(old["task"],t["marker_cell"])==t,"marker pair mismatch")
        d.require(d.generation_seed(old["task"],oldman["seed"])==d.generation_seed(t,newman["seed"]),"generation seed mismatch")
        add(t["marker_cell"],e)
    summaries={m:{"overall":d._summary(by_cell[m]),**{c:d._summary([e for e in by_cell[m] if e["task"]["condition"]==c]) for c in d.CONDITIONS}} for m in LEVELS}
    cells={f"{m}/{c}/{o}/{p}":d._summary([e for e in by_cell[m] if (e["task"]["condition"],e["task"]["rule_order"],e["task"]["option_position"])==(c,o,p)])
           for m,c,(o,p) in product(LEVELS,d.CONDITIONS,(d.CELLS[0],) if scope=="pilot" else d.CELLS)}
    transitions={}
    for m in NEW_CELLS:
        pairs=[(by_neutral[e["task"]["neutral_task_id"]],e) for e in by_cell[m]]
        transitions[m]={field:{c:f._transitions(pairs,field,c) for c in ("overall",)+d.CONDITIONS} for field in FIELDS}
        for conditions in transitions[m].values():
            for stats in conditions.values():
                stats["reference_accuracy"]=stats.pop("legacy_accuracy")
                stats["marker_accuracy"]=stats.pop("symmetric_accuracy")
    return {"comparison":"v0.5.4 individual marker factorial vs v0.5.3 neutral D",
            "scope":scope,"source":newman["source"],"model":newman["model"],"settings":newman["settings"],"seed":newman["seed"],
            "marker_run_id":newman["run_id"],"neutral_run_id":oldman["run_id"],
            "marker_diagnostic_id":new["diagnostic_id"],"neutral_diagnostic_id":source["diagnostic_id"],
            "planned_new":len(chosen_new),"completed_new":sum(e["completed"] for e in chosen_new),
            "planned_reference":len(chosen_old),"completed_reference":sum(e["completed"] for e in chosen_old),
            "complete":all(e["completed"] for e in chosen_new+chosen_old),
            "attempt_statuses_all_run":{"marker":newstatus,"neutral":oldstatus},"levels":new["levels"],
            "summaries":summaries,"cells":cells,"contrasts":_contrasts(groups,scope),
            "transitions_vs_D":transitions,"limitations":LIMITATIONS}

def render(r):
    def pct(x):return "—" if x is None else f"{100*x:.1f}%"
    def pp(x):return "—" if x is None else f"{100*x:+.1f} pp"
    def ci(x,fn):return "—" if x is None else f"{fn(x[0])} to {fn(x[1])}"
    def metric(s):return f"{s['correct']}/{s['n']} ({pct(s['rate'])})"
    lines=["# SSAOM v0.5.4 — individual marker ablation","",
           f"**{r['scope'].upper()} / {'COMPLETE' if r['complete'] else 'INCOMPLETE'} — {r['source']}**","",
           f"- Model: {r['model']['name']} / {r['model']['digest']}",
           f"- New: {r['completed_new']}/{r['planned_new']}; reused neutral: {r['completed_reference']}/{r['planned_reference']}",
           f"- Settings: `{canonical(r['settings'])}`; seed {r['seed']}",
           f"- Marker run: {r['marker_run_id']}; neutral run: {r['neutral_run_id']}",
           "", "## Performance by marker and current condition","",
           "| Framing | Condition | Completed | Invariant | Cause | Outcome | Exact |",
           "|---|---|---:|---:|---:|---:|---:|"]
    for m,cs in r["summaries"].items():
        for c,s in cs.items():
            lines.append("| "+" | ".join([m,c,f"{s['completed']}/{s['planned']}",*(metric(s["fields"][f]["eligible"]) for f in FIELDS),metric(s["exact_match"])])+" |")
    lines += ["","## Matched factorial contrasts (outcome correctness)","",
              "Main effects average across the other factor; interaction = A-B-C+D. Negative deltas indicate lower accuracy. Absolute accuracies are percentages.",
              "| Contrast | Matched families | Parent families | Estimate | Cluster bootstrap 95% |",
              "|---|---:|---:|---:|---:|"]
    for k,s in r["contrasts"].items():
        fn=pct if k.endswith("_accuracy") else pp
        lines.append(f"| {k} | {s['matched_blocks']}/{s['planned_blocks']} | {s['parent_families']} | {fn(s['effect'])} | {ci(s['cluster_bootstrap95'],fn)} |")
    lines += ["","## Paired outcome transitions vs D","",
              "| Marker | Condition | Eligible | D accuracy | Marker accuracy | Delta | Wrong→correct | Correct→wrong | Both correct | Both wrong |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for m,fields in r["transitions_vs_D"].items():
        for c,s in fields["outcome"].items():
            lines.append(f"| {m} | {c} | {s['eligible_pairs']}/{s['planned_pairs']} | {pct(s['reference_accuracy'])} | {pct(s['marker_accuracy'])} | {pp(s['delta'])} | {s['wrong_to_correct']} | {s['correct_to_wrong']} | {s['correct_to_correct']} | {s['wrong_to_wrong']} |")
    lines += ["","## Limits",""]+["- "+x for x in r["limitations"]]
    return "\n".join(lines)+"\n"

def report(directory,run_dir,neutral_dir,neutral_run_dir,output,json_output=None,scope="pilot"):
    r=compare(directory,run_dir,neutral_dir,neutral_run_dir,scope)
    Path(output).write_text(render(r),encoding="utf-8")
    if json_output:write_json(json_output,r)
    return r
