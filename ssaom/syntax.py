"""Interleaved replication of the default-statement/conditional syntax contrast.

Four freshly evaluated variants of each of 100 frozen original-presentation
cases. The alternative rule is identical throughout. No actual measurements
or model weight updates occur when building the benchmark.
"""
from __future__ import annotations
from collections import defaultdict, Counter
from itertools import product
from pathlib import Path
import json
import re

from . import diagnostic as d, framing as f, markers as m
from .baseline import render_prompt, validate_tasks
from .collect import canonical, digest, read_jsonl, write_json
from .reward import load_model
from .review import FIELDS

VERSION="conditional-syntax-v0.5.5"
NEUTRAL_ID=m.NEUTRAL_ID
SOURCE_SUBSET_DIGEST="97fa8002977cee6c2cedb5d71f3d6a9148468d0ac7f531d92a815a1591416d09"
LEVELS={
    "L":"Normally, P; then X.",
    "P":"Normally, P. Then X.",
    "I":"Normally, if P, then X.",
    "W":"Normally, when P, then X."
}
PATTERNS={
    "L":r"Normally, ([^.;]+?); then ([^.]+?)\.",
    "P":r"Normally, ([^.;]+?)\. Then ([^.]+?)\.",
    "I":r"Normally, if ([^.,]+?), then ([^.]+?)\.",
    "W":r"Normally, when ([^.,]+?), then ([^.]+?)\."
}
ALT=r"If instead ([^.,]+?), then ([^.]+?)\."
END=r"(?= In this case, )"
CONTRASTS={
    "if_minus_legacy":("I","L"),
    "period_minus_legacy":("P","L"),
    "when_minus_legacy":("W","L"),
    "if_minus_period":("I","P"),
    "when_minus_if":("W","I"),
    "when_minus_period":("W","P")
}
LIMITATIONS=[
    "All four conditions use the same 100 original-presentation cases, 50 augmented families and 20 parent families across two domains.",
    "Only the normal-side sentence is edited; the alternative If instead rule, facts, current condition, answer options and gold keys stay fixed.",
    "L is byte-identical to v0.5.2 original prompts; I is byte-identical to v0.5.4 A pilot prompts. P and W are new.",
    "P changes semicolon to a period, capitalization and sentence segmentation; it is a punctuation/segmentation control, not a pure single-character intervention.",
    "I and W change the default statement into an explicit condition and change punctuation; when may carry its own temporal/presuppositional meaning.",
    "The legacy declarative rule may genuinely be interpreted differently from a conditional. This is a framing-sensitive benchmark, not evidence of an invariant latent logical mechanism.",
    "All four conditions are collected in one randomized schedule with fixed model digest/settings and matched per-case seeds. Runtime drift is reduced but not eliminated.",
    "Fixed normal-first/original answer mapping, selected after previous aggregate results; exploratory and not independent unseen families.",
    "Contrasts require both current conditions and all four variants with eligible outcome choices in a family. Parent-family bootstrap 95% intervals (2,000 resamples) are exploratory and not multiplicity-adjusted.",
    "No hidden reasoning or general LLM behavior is inferred; cross-model and new-template replications are needed."
]

def _rewrite(context,cell,reverse=False):
    d.require(cell in LEVELS,"invalid syntax level")
    pats=(PATTERNS[cell],ALT) if reverse else (f.NEUTRAL,f.NEUTRAL)
    matches=list(re.compile(pats[0]+" "+pats[1]+END).finditer(context))
    d.require(len(matches)==1,"expected one rule span")
    match=matches[0]
    p,x,q,y=match[1],match[2],match[3],match[4]
    if reverse:
        normal=f"If {p}, then {x}."
        alt=f"If {q}, then {y}."
    else:
        normal={
            "L":f"Normally, {p}; then {x}.",
            "P":f"Normally, {p}. Then {x}.",
            "I":f"Normally, if {p}, then {x}.",
            "W":f"Normally, when {p}, then {x}."
        }[cell]
        alt=f"If instead {q}, then {y}."
    return context[:match.start()]+normal+" "+alt+context[match.end():]

def variant(base,cell):
    d.require(base["source"]==f.VERSION and m.is_pilot(base),"expected source from the v0.5.4 pilot presentation")
    context=_rewrite(base["context"],cell)
    d.require(_rewrite(context,cell,True)==base["context"],"syntax edit cannot be reversed")
    return {**base,"task_id":digest([VERSION,base["task_id"],cell])[:24],
            "source":VERSION,"framing":"conditional_syntax_ablation","neutral_task_id":base["task_id"],
            "syntax_cell":cell,"context":context,"prompt":render_prompt(context,base["options"])}

def reconstruct(t):
    d.require(t["source"]==VERSION and t["syntax_cell"] in LEVELS,"unexpected syntax task")
    context=_rewrite(t["context"],t["syntax_cell"],True)
    base={k:v for k,v in t.items() if k not in ("neutral_task_id","syntax_cell")}
    base.update(task_id=t["neutral_task_id"],source=f.VERSION,framing="symmetric_if_then",
                context=context,prompt=render_prompt(context,t["options"]))
    d.require(variant(base,t["syntax_cell"])==t,"unintended syntax task mutation")
    return base

def validate(tasks):
    d.require(len(tasks)==400 and len({t["task_id"] for t in tasks})==400 and len({t["prompt"] for t in tasks})==400,
              "expected 400 unique syntax tasks")
    groups=defaultdict(dict)
    for t in tasks:
        base=reconstruct(t)
        group=groups[base["task_id"]]
        d.require(t["syntax_cell"] not in group,"duplicate syntax level")
        group[t["syntax_cell"]]=base
    d.require(len(groups)==100,"expected 100 matched base cases")
    originals=[];baseline=[]
    for group in groups.values():
        d.require(set(group)==set(LEVELS) and all(x==group["L"] for x in group.values()),"missing or inconsistent syntax variant")
        base=group["L"];originals.append(base)
        legacy=f.reconstruct(base)
        underlying={k:v for k,v in legacy.items() if k not in ("baseline_task_id","rule_order","option_position")}
        underlying.update(task_id=legacy["baseline_task_id"],source="baseline-100-v0.5.1")
        d.require(d.variant(underlying,"normal_first","original")==legacy,"legacy prompt mismatch")
        baseline.append(underlying)
    d.require(digest(originals)==SOURCE_SUBSET_DIGEST,"frozen source subset mismatch")
    base_stats=validate_tasks(baseline)
    cells={}
    for cell,condition in product(LEVELS,d.CONDITIONS):
        group=[t for t in tasks if t["syntax_cell"]==cell and t["condition"]==condition]
        d.require(len(group)==50,"unbalanced condition")
        balance={field:dict(Counter(t["gold_answers"][field] for t in group)) for field in FIELDS}
        d.require(all(x=={"A":25,"B":25} for x in balance.values()),"unbalanced answer labels")
        cells[f"{cell}/{condition}"]={"questions":50,"gold_positions":balance,
                                      "domains":dict(Counter(t["domain"] for t in group))}
    return originals,{"questions":400,"base_cases":100,"matched_families":50,"parent_families":20,
                      "cells":cells,"baseline_design":base_stats}

def build(source_dir,directory):
    source,model,neutral=f.load(source_dir)
    d.require(source["diagnostic_id"]==NEUTRAL_ID,"unexpected source dataset")
    bases=[t for t in neutral if m.is_pilot(t)]
    tasks=[variant(t,cell) for t in bases for cell in LEVELS]
    recovered,design=validate(tasks)
    d.require(recovered==bases,"source reconstruction mismatch")
    # Two exact historical anchors, both freshly run in the new schedule.
    for t in bases:
        d.require(variant(t,"L")["prompt"]==f.reconstruct(t)["prompt"],"L anchor mismatch")
        d.require(variant(t,"I")["prompt"]==m.variant(t,"A")["prompt"],"I anchor mismatch")
    man={"diagnostic_version":VERSION,"source_diagnostic_id":source["diagnostic_id"],"source_manifest":source,
         "source_subset_digest":SOURCE_SUBSET_DIGEST,"reward_model_digest":model["digest"],
         "tasks_digest":digest(tasks),"design":design,"levels":LEVELS,
         "alternative_rule":"If instead Q, then Y.",
         "training_executed":False,"repair_enabled":False,
         "fresh_all_four_levels":True}
    man["diagnostic_id"]=digest(man)[:24]
    directory=Path(directory)
    d.require(not directory.exists() or not any(directory.iterdir()),"use new or empty syntax directory")
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/"syntax_manifest.json",man)
    write_json(directory/"reward_model.json",model)
    (directory/"tasks_test.jsonl").write_text("".join(canonical(t)+"\n" for t in tasks),encoding="utf-8")
    return man

def load(directory):
    directory=Path(directory)
    man=json.loads((directory/"syntax_manifest.json").read_text(encoding="utf-8"))
    d.require(man["diagnostic_version"]==VERSION and man["source_diagnostic_id"]==NEUTRAL_ID,"unknown syntax dataset")
    d.require(digest({k:v for k,v in man.items() if k!="diagnostic_id"})[:24]==man["diagnostic_id"],"syntax manifest digest mismatch")
    source=man["source_manifest"]
    d.require(source["diagnostic_id"]==NEUTRAL_ID and digest({k:v for k,v in source.items() if k!="diagnostic_id"})[:24]==NEUTRAL_ID,"unmatched neutral manifest")
    model=load_model(directory);tasks=read_jsonl(directory/"tasks_test.jsonl")
    d.require(model["digest"]==man["reward_model_digest"]==source["reward_model_digest"] and digest(tasks)==man["tasks_digest"],"data or reward digest mismatch")
    bases,design=validate(tasks)
    d.require(design==man["design"] and digest(bases)==man["source_subset_digest"]==SOURCE_SUBSET_DIGEST,"source design mismatch")
    return man,model,tasks

def run(directory,output,model,**kw):
    return d.run(directory,output,model,loader=load,**kw)

def _contrasts(groups):
    estimates=defaultdict(list)
    expected=set(product(d.CONDITIONS,LEVELS))
    for rows in groups.values():
        if set(rows)!=expected or not all(d._eligible(e,"outcome") for e in rows.values()):continue
        t=next(iter(rows.values()))["task"]
        def add(k,v):estimates[k].append((t["domain"],t["parent_family_id"],v))
        stats={}
        for condition in d.CONDITIONS:
            rates={cell:d._correct(rows[(condition,cell)],"outcome") for cell in LEVELS}
            stats[condition]={**{k:rates[a]-rates[b] for k,(a,b) in CONTRASTS.items()},
                              **{f"{k}_accuracy":v for k,v in rates.items()}}
            for k,v in stats[condition].items():add(f"{condition}/{k}",v)
        normal,reversal=stats["normal"],stats["reversal"]
        for k in CONTRASTS:
            add(f"overall/{k}",(normal[k]+reversal[k])/2)
            add(f"condition_x/{k}",reversal[k]-normal[k])
        for cell in LEVELS:
            add(f"condition_gap/{cell}",reversal[f"{cell}_accuracy"]-normal[f"{cell}_accuracy"])
    names=[f"{cond}/{k}" for cond in d.CONDITIONS for k in (*CONTRASTS,*(f"{c}_accuracy" for c in LEVELS))]
    names += [f"{prefix}/{k}" for prefix in ("overall","condition_x") for k in CONTRASTS]
    names += [f"condition_gap/{c}" for c in LEVELS]
    return {k:d._effect(estimates[k],len(groups)) for k in names}

def analyze(directory,run_dir,*,loader=load):
    man,runman,entries,statuses=d.load_entries(directory,run_dir,loader=loader)
    groups=defaultdict(dict);by_level=defaultdict(list);by_base=defaultdict(dict)
    for e in entries:
        t=e["task"];cell=t["syntax_cell"];key=(t["condition"],cell)
        d.require(key not in groups[t["family_id"]],"duplicate syntax family cell")
        groups[t["family_id"]][key]=e;by_level[cell].append(e)
        by_base[t.get("neutral_task_id",t["baseline_task_id"])][cell]=e
    summaries={cell:{"overall":d._summary(by_level[cell]),**{c:d._summary([e for e in by_level[cell] if e["task"]["condition"]==c]) for c in d.CONDITIONS}} for cell in LEVELS}
    differences={}
    for key,(level,reference) in CONTRASTS.items():
        pairs=[(v[reference],v[level]) for v in by_base.values()]
        differences[key]={field:{c:f._transitions(pairs,field,c) for c in ("overall",)+d.CONDITIONS} for field in FIELDS}
        for cs in differences[key].values():
            for s in cs.values():
                s["reference_accuracy"]=s.pop("legacy_accuracy")
                s["target_accuracy"]=s.pop("symmetric_accuracy")
    return {"comparison":"v0.5.5 fresh interleaved syntax variants",
            "diagnostic_id":man["diagnostic_id"],"run_id":runman["run_id"],"source":runman["source"],
            "model":runman["model"],"settings":runman["settings"],"seed":runman["seed"],
            "planned":len(entries),"completed":sum(e["completed"] for e in entries),
            "complete":all(e["completed"] for e in entries),"attempt_statuses":statuses,
            "levels":LEVELS,"alternative_rule":man["alternative_rule"],
            "summaries":summaries,"contrasts":_contrasts(groups),
            "transitions":differences,"limitations":LIMITATIONS}

def render(r):
    def pct(x):return "—" if x is None else f"{100*x:.1f}%"
    def pp(x):return "—" if x is None else f"{100*x:+.1f} pp"
    def ci(x,fn):return "—" if x is None else f"{fn(x[0])} to {fn(x[1])}"
    def metric(m):return f"{m['correct']}/{m['n']} ({pct(m['rate'])})"
    lines=["# SSAOM v0.5.5 — interleaved conditional syntax ablation","",
           f"**{'COMPLETE' if r['complete'] else 'INCOMPLETE'} — {r['source']}**","",
           f"- Model: {r['model']['name']} / {r['model']['digest']}",
           f"- Fresh responses: {r['completed']}/{r['planned']}",
           f"- Settings: `{canonical(r['settings'])}`; seed {r['seed']}",
           f"- Run: {r['run_id']}; dataset: {r['diagnostic_id']}","",
           "## Normal-side wording","",
           "| Level | Normal-side wording |","|---|---|"]
    lines += [f"| {k} | {v} |" for k,v in r["levels"].items()]
    lines += ["",f"Alternative rule fixed: {r['alternative_rule']}","","## Performance","",
              "| Level | Current case | Completed | Invariant | Cause | Outcome | Exact |",
              "|---|---|---:|---:|---:|---:|---:|"]
    for k,cs in r["summaries"].items():
        for c,s in cs.items():
            lines.append("| "+" | ".join([k,c,f"{s['completed']}/{s['planned']}",*(metric(s["fields"][f]["eligible"]) for f in FIELDS),metric(s["exact_match"])])+" |")
    lines += ["","## Paired outcome contrasts","",
              "Positive differences indicate improvement in target relative to reference. Absolute accuracies are percentages; other estimates are percentage-point differences.",
              "| Contrast | Matched eight-cell families | Parent families | Estimate | Parent bootstrap 95% |",
              "|---|---:|---:|---:|---:|"]
    for k,s in r["contrasts"].items():
        fn=pct if k.endswith("_accuracy") else pp
        lines.append(f"| {k} | {s['matched_blocks']}/{s['planned_blocks']} | {s['parent_families']} | {fn(s['effect'])} | {ci(s['cluster_bootstrap95'],fn)} |")
    lines += ["","## Outcome transitions","",
              "| Contrast | Current case | Eligible | Reference | Target | Delta | Wrong→correct | Correct→wrong | Both correct | Both wrong |",
              "|---|---|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for contrast,fields in r["transitions"].items():
        for c,s in fields["outcome"].items():
            lines.append(f"| {contrast} | {c} | {s['eligible_pairs']}/{s['planned_pairs']} | {pct(s['reference_accuracy'])} | {pct(s['target_accuracy'])} | {pp(s['delta'])} | {s['wrong_to_correct']} | {s['correct_to_wrong']} | {s['correct_to_correct']} | {s['wrong_to_wrong']} |")
    lines += ["","## Limitations",""]+["- "+s for s in r["limitations"]]
    return "\n".join(lines)+"\n"

def report(directory,run_dir,output,json_output=None):
    r=analyze(directory,run_dir)
    Path(output).write_text(render(r),encoding="utf-8")
    if json_output:write_json(json_output,r)
    return r
