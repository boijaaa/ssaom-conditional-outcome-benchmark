"""Matched semantic framing ablation on the frozen v0.5.2 prompts.

Only the two rule introducers and their connecting punctuation change. No new
model weights, answer repairs, or claims about private reasoning.
"""
from __future__ import annotations
from collections import defaultdict
from itertools import product
from pathlib import Path
import json
import re

from . import diagnostic as d
from .baseline import render_prompt
from .collect import canonical, digest, read_jsonl, write_json
from .reward import load_model
from .review import FIELDS

VERSION = "symmetric-framing-v0.5.3"
LEGACY_ID = "3ba60d2aff256fc8ff8bd763"
NORMAL = r"Normally, ([^.;]+?); then ([^.]+?)\."
REVERSAL = r"If instead ([^.,]+?), then ([^.]+?)\."
NEUTRAL = r"If ([^.,]+?), then ([^.]+?)\."
END = r"(?= In this case, )"
LIMITATIONS = [
    "400 symmetric prompts correspond one-to-one to the frozen v0.5.2 prompts; 50 augmented families from 20 parent families.",
    "Neutralization removes Normally/If instead and normalizes their punctuation; it tests the joint framing edit, not the causal effect of a single token.",
    "Normal/reversal are analysis labels inherited from v0.5.2, not labels shown to the model in the two neutral rule sentences.",
    "The rule order and joint A/B option mapping remain as in v0.5.2. Direct outcome-only and cross-field option effects are not separately identified.",
    "Paired outcome estimates use complete eligible eight-cell families within this run; across framing versions, complete eligible sixteen-cell families.",
    "Parent-family stratified bootstrap intervals (2,000 resamples) are exploratory and not multiplicity-adjusted. Wilson intervals are descriptive per prompt.",
    "Historical vs new run occurs at different times; match model digest, generation settings, seeds, and code schedules. Runtime drift is not controlled by those checks.",
    "No inference about private reasoning, general novelty, or independent reasoning structures follows from this small public benchmark."
]

def _rewrite(context,order,reverse=False):
    d.require(order in d.ORDERS,"invalid rule order")
    patterns=(NORMAL,REVERSAL) if order=="normal_first" else (REVERSAL,NORMAL)
    search=(NEUTRAL,NEUTRAL) if reverse else patterns
    pat=re.compile(search[0]+" "+search[1]+END)
    matches=list(pat.finditer(context))
    d.require(len(matches)==1,"expected exactly one two-rule span before the current case")
    m=matches[0]
    # Both antecedents and both consequents are preserved byte for byte.
    def fmt(a,b,kind):
        if not reverse:
            return f"If {a}, then {b}."
        if kind==NORMAL:
            return f"Normally, {a}; then {b}."
        return f"If instead {a}, then {b}."
    return context[:m.start()]+fmt(m[1],m[2],patterns[0])+" "+fmt(m[3],m[4],patterns[1])+context[m.end():]

def neutralize(t):
    d.require(t["source"]==d.VERSION,"expected v0.5.2 source task")
    context=_rewrite(t["context"],t["rule_order"])
    d.require(_rewrite(context,t["rule_order"],True)==t["context"],"framing rewrite is not reversible")
    return {**t,"task_id":digest([VERSION,t["task_id"]])[:24],
            "legacy_task_id":t["task_id"],"source":VERSION,"framing":"symmetric_if_then",
            "context":context,"prompt":render_prompt(context,t["options"])}

def reconstruct(t):
    d.require(t["source"]==VERSION and t["framing"]=="symmetric_if_then","wrong source or framing label")
    context=_rewrite(t["context"],t["rule_order"],True)
    base={k:v for k,v in t.items() if k not in ("legacy_task_id","framing")}
    base.update(task_id=t["legacy_task_id"],source=d.VERSION,context=context,prompt=render_prompt(context,t["options"]))
    d.require(neutralize(base)==t,"unexpected mutation outside the framing operation")
    return base

def validate(tasks):
    d.require(len(tasks)==400 and len({t["task_id"] for t in tasks})==400,"expected 400 unique neutral tasks")
    d.require(len({t["prompt"] for t in tasks})==400,"duplicate neutral prompts")
    legacy=[reconstruct(t) for t in tasks]
    _,design=d.validate(legacy)
    d.require(len({t["legacy_task_id"] for t in tasks})==400,"duplicate legacy task link")
    return legacy,design

def build(source_dir,directory):
    source,model,legacy=d.load(source_dir)
    d.require(source["diagnostic_id"]==LEGACY_ID,"unexpected v0.5.2 source dataset")
    tasks=[neutralize(t) for t in legacy]
    originals,design=validate(tasks)
    d.require(originals==legacy and design==source["design"],"source reconstruction mismatch")
    m={"diagnostic_version":VERSION,"legacy_diagnostic_id":source["diagnostic_id"],
       "legacy_tasks_digest":source["tasks_digest"],"legacy_manifest":source,
       "reward_model_digest":model["digest"],"tasks_digest":digest(tasks),"design":design,
       "training_executed":False,"repair_enabled":False,
       "manipulation":"Replace Normally, P; then X. and If instead Q, then Y. by If P, then X. and If Q, then Y. Preserve both factual clauses, sentence order, answer options, keys, and all non-rule text."}
    m["diagnostic_id"]=digest(m)[:24]
    directory=Path(directory)
    d.require(not directory.exists() or not any(directory.iterdir()),"use a new or empty framing directory")
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/"framing_manifest.json",m)
    write_json(directory/"reward_model.json",model)
    (directory/"tasks_test.jsonl").write_text("".join(canonical(t)+"\n" for t in tasks),encoding="utf-8")
    return m

def load(directory):
    directory=Path(directory)
    m=json.loads((directory/"framing_manifest.json").read_text(encoding="utf-8"))
    d.require(m["diagnostic_version"]==VERSION and m["legacy_diagnostic_id"]==LEGACY_ID,"unexpected framing version or source")
    d.require(digest({k:v for k,v in m.items() if k!="diagnostic_id"})[:24]==m["diagnostic_id"],"framing manifest digest mismatch")
    source=m["legacy_manifest"]
    d.require(source["diagnostic_id"]==LEGACY_ID and digest({k:v for k,v in source.items() if k!="diagnostic_id"})[:24]==LEGACY_ID,"legacy manifest digest mismatch")
    model=load_model(directory)
    tasks=read_jsonl(directory/"tasks_test.jsonl")
    d.require(model["digest"]==m["reward_model_digest"]==source["reward_model_digest"] and digest(tasks)==m["tasks_digest"],"data or reward digest mismatch")
    legacy,design=validate(tasks)
    d.require(design==m["design"]==source["design"] and digest(legacy)==m["legacy_tasks_digest"]==source["tasks_digest"],"source reconstruction or design mismatch")
    return m,model,tasks

def run(directory,output,model,**kw):
    return d.run(directory,output,model,loader=load,**kw)

def analyze(directory,run_dir):
    r=d.analyze(directory,run_dir,loader=load)
    r.update(framing="symmetric_if_then",limitations=LIMITATIONS)
    return r

def report(directory,run_dir,output,json_output=None):
    r=analyze(directory,run_dir)
    text=d.render(r).replace("# SSAOM v0.5.2 — order × option position diagnosis","# SSAOM v0.5.3 — symmetric rule framing diagnosis",1)
    Path(output).write_text(text,encoding="utf-8")
    if json_output:
        write_json(json_output,r)
    return r

def _transitions(pairs,field,condition,order=None,position=None):
    selected=[(old,new) for old,new in pairs if
        (condition=="overall" or old["task"]["condition"]==condition) and
        (order is None or old["task"]["rule_order"]==order) and
        (position is None or old["task"]["option_position"]==position)]
    eligible=[(old,new) for old,new in selected if d._eligible(old,field) and d._eligible(new,field)]
    counts={"wrong_to_correct":0,"correct_to_wrong":0,"correct_to_correct":0,"wrong_to_wrong":0}
    records=[]
    for old,new in eligible:
        a,b=d._correct(old,field),d._correct(new,field)
        counts[("correct" if a else "wrong")+"_to_"+("correct" if b else "wrong")]+=1
        t=old["task"];records.append((t["domain"],t["parent_family_id"],b-a))
    # Prompt-pair contrast; bootstrap parent clusters rather than treating prompts
    # as independent. The primary contrast below further requires 16-cell blocks.
    n=len(records)
    return {**counts,"planned_pairs":len(selected),"eligible_pairs":n,
            "legacy_accuracy":sum(d._correct(a,field) for a,b in eligible)/n if n else None,
            "symmetric_accuracy":sum(d._correct(b,field) for a,b in eligible)/n if n else None,
            "delta":sum(v for _,_,v in records)/n if n else None,
            "cluster_bootstrap95":d._paired_ci(records)}

def _framing_contrasts(pairs):
    groups=defaultdict(list)
    for old,new in pairs:
        groups[old["task"]["family_id"]].append((old,new))
    estimates=defaultdict(list)
    for group in groups.values():
        if len(group)!=8 or any(not d._eligible(e,"outcome") for pair in group for e in pair):
            continue
        t=group[0][0]["task"]
        def add(k,v):estimates[k].append((t["domain"],t["parent_family_id"],v))
        gap={}
        for condition in d.CONDITIONS:
            cells={(a["task"]["rule_order"],a["task"]["option_position"]):(a,b)
                   for a,b in group if a["task"]["condition"]==condition}
            def v(version,o,p):return d._correct(cells[(o,p)][version],"outcome")
            def acc(version):return sum(v(version,o,p) for o,p in d.CELLS)/4
            def pos_consistency(version):return sum(v(version,o,"original")==v(version,o,"swapped") for o in d.ORDERS)/2
            def order_consistency(version):return sum(v(version,"normal_first",p)==v(version,"reversal_first",p) for p in d.POSITIONS)/2
            gap[condition]=acc(1)-acc(0)
            add(f"{condition}/accuracy_delta",gap[condition])
            add(f"{condition}/position_consistency_delta",pos_consistency(1)-pos_consistency(0))
            add(f"{condition}/order_consistency_delta",order_consistency(1)-order_consistency(0))
            for o,p in d.CELLS:
                add(f"{condition}/{o}/{p}/accuracy_delta",v(1,o,p)-v(0,o,p))
        add("overall/accuracy_delta",(gap["normal"]+gap["reversal"])/2)
        # Positive reduction = a narrower reversal-minus-normal gap.
        add("condition_gap_reduction",gap["normal"]-gap["reversal"])
    names=[f"{c}/{k}" for c in d.CONDITIONS for k in ("accuracy_delta","position_consistency_delta","order_consistency_delta")]
    names += [f"{c}/{o}/{p}/accuracy_delta" for c,o,p in product(d.CONDITIONS,d.ORDERS,d.POSITIONS)]
    names += ["overall/accuracy_delta","condition_gap_reduction"]
    return {name:d._effect(estimates[name],len(groups)) for name in names}

def compare(directory,run_dir,legacy_dir,legacy_run_dir):
    old,oldman,olde,oldstatus=d.load_entries(legacy_dir,legacy_run_dir)
    new,newman,newe,newstatus=d.load_entries(directory,run_dir,loader=load)
    d.require(old["diagnostic_id"]==new["legacy_diagnostic_id"] and old["tasks_digest"]==new["legacy_tasks_digest"],"unmatched legacy data")
    # Enforce same generation conditions, including seed and model weight identity.
    for key in ("model_name","model","settings","seed","source","generation_seed_policy","reward_model_digest"):
        d.require(oldman[key]==newman[key],f"cross-version run mismatch: {key}")
    by_id={e["task"]["task_id"]:e for e in olde}
    pairs=[(by_id[e["task"]["legacy_task_id"]],e) for e in newe]
    for a,b in pairs:
        d.require(neutralize(a["task"])==b["task"],"prompt pairing mismatch")
    all_conditions=("overall",)+d.CONDITIONS
    transitions={f:{c:_transitions(pairs,f,c) for c in all_conditions} for f in FIELDS}
    cells={f"{c}/{o}/{p}":_transitions(pairs,"outcome",c,o,p)
           for c,o,p in product(d.CONDITIONS,d.ORDERS,d.POSITIONS)}
    return {"comparison":"v0.5.2 legacy vs v0.5.3 symmetric framing","source":oldman["source"],
            "legacy_diagnostic_id":old["diagnostic_id"],"symmetric_diagnostic_id":new["diagnostic_id"],
            "legacy_run_id":oldman["run_id"],"symmetric_run_id":newman["run_id"],
            "model":newman["model"],"settings":newman["settings"],"seed":newman["seed"],
            "legacy_completed":sum(e["completed"] for e in olde),"symmetric_completed":sum(e["completed"] for e in newe),
            "complete":all(e["completed"] for e in olde+newe),
            "attempt_statuses":{"legacy":oldstatus,"symmetric":newstatus},"planned_pairs":len(pairs),
            "legacy_overall":d._summary(olde),"symmetric_overall":d._summary(newe),
            "transitions":transitions,"cells":cells,"contrasts":_framing_contrasts(pairs),"limitations":LIMITATIONS}

def render_comparison(r):
    def pct(x):return "—" if x is None else f"{x*100:.1f}%"
    def pp(x):return "—" if x is None else f"{x*100:+.1f} pp"
    def ci(x):return "—" if x is None else f"{pp(x[0])} to {pp(x[1])}"
    lines=["# SSAOM v0.5.3 — paired framing comparison","",
           f"**{'COMPLETE' if r['complete'] else 'INCOMPLETE'} — {r['source']}**","",
           f"- Model: {r['model']['name']} / {r['model']['digest']}",
           f"- Legacy run: {r['legacy_run_id']}; symmetric run: {r['symmetric_run_id']}",
           f"- Completed: {r['legacy_completed']}/{r['planned_pairs']} legacy; {r['symmetric_completed']}/{r['planned_pairs']} symmetric",
           f"- Settings: `{canonical(r['settings'])}`; seed {r['seed']}","",
           "## Primary: matched family outcome contrasts",
           "All accuracy and consistency deltas are symmetric minus legacy. Positive condition-gap reduction means the reversal-versus-normal gap narrowed.",
           "", "| Contrast | 16-cell matched families | Parent families | Delta | Parent bootstrap 95% |","|---|---:|---:|---:|---:|"]
    for k,s in r["contrasts"].items():
        lines.append(f"| {k} | {s['matched_blocks']}/{s['planned_blocks']} | {s['parent_families']} | {pp(s['effect'])} | {ci(s['cluster_bootstrap95'])} |")
    lines += ["","## Eligible prompt-pair transitions","",
              "| Field / condition | Eligible | Legacy | Symmetric | Delta | Wrong→correct | Correct→wrong | Both correct | Both wrong |","|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    def row(k,s):
        return f"| {k} | {s['eligible_pairs']}/{s['planned_pairs']} | {pct(s['legacy_accuracy'])} | {pct(s['symmetric_accuracy'])} | {pp(s['delta'])} | {s['wrong_to_correct']} | {s['correct_to_wrong']} | {s['correct_to_correct']} | {s['wrong_to_wrong']} |"
    for f,conditions in r["transitions"].items():
        for c,s in conditions.items():lines.append(row(f"{f}/{c}",s))
    lines += ["","## Outcome transitions by cell","","| Cell | Eligible | Legacy | Symmetric | Delta | Wrong→correct | Correct→wrong | Both correct | Both wrong |","|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for k,s in r["cells"].items():lines.append(row(k,s))
    lines+=["","## Limitations",""]+["- "+s for s in r["limitations"]]
    return "\n".join(lines)+"\n"

def comparison_report(directory,run_dir,legacy_dir,legacy_run_dir,output,json_output=None):
    r=compare(directory,run_dir,legacy_dir,legacy_run_dir)
    Path(output).write_text(render_comparison(r),encoding="utf-8")
    if json_output:
        write_json(json_output,r)
    return r
