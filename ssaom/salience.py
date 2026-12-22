"""Branch marker and side-specific negation isolation on frozen v0.5.7 cases."""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import json

from . import diagnostic as d, interaction as i
from .baseline import render_prompt
from .collect import canonical, digest, read_jsonl, write_json
from .reward import load_model
from .review import FIELDS

VERSION="branch-salience-v0.5.8"
SOURCE_ID="b9684e44a5cab853b8ad040e"
AXES={"normally":(False,True),"instead":(False,True),
      "normal_negated":(False,True),"exception_negated":(False,True),
      "rule_order":("normal_first","exception_first"),"condition":("normal","reversal")}
# Marker panel: shared scope, all 4 marker combinations. Scope panel: all 4
# side-negation combinations, both markers present. Union 40 cells per parent.
CELLS=[c for c in product(*AXES.values()) if c[2]==c[3] or (c[0] and c[1])]
MARKER_CELLS=[c for c in CELLS if c[2]==c[3]]
SCOPE_CELLS=[c for c in CELLS if c[0] and c[1]]
LIMITATIONS=[
    "Reuses the 12 v0.5.7 parent families (three contexts, two Boolean types), not a new-domain replication; 480 fresh responses per model, not 480 independent logical structures.",
    "Overlapping factorial panels, not a full six-factor factorial: marker panel crosses Normally, instead, shared scope, order and current role (32 cells); scope panel crosses each branch's negation, order and current role with both markers present (16 cells); overlap 8 cells.",
    "Normal truth assignment is fixed within each family, balanced within domain and logic type, and selected using only frozen metadata and gold-position balance. Role versus predicate truth cannot be independently contrasted within a family here.",
    "Both rules use explicit If. Normally and instead are independently removed; when both absent, 'normal' and 'exception' are analysis-only preassigned branch names, not user-visible roles.",
    "Negated predicates use the logically equivalent complement construction from v0.5.7; language length, negation and discourse pragmatics co-vary. Independent human semantic review is pending.",
    "Order swaps entire sentences, including 'If instead' when present, so pragmatics and position cannot be fully separated by that comparison.",
    "Ninety-six exact v0.5.7 prompt anchors are freshly evaluated; all other prompts are new renderings. No prior responses are reused. Same baseline seed within each fact case; runtime nondeterminism remains.",
    "Each panel's paired effects share its complete eligible parent-family cohort; strict outcome sensitivity treats invalid completed outcomes as wrong and excludes incomplete parents. Exception-selection effects are eligible-only.",
    "Bootstrap resamples parent families within fixed domains; 12 clusters, 2,000 replicates, exploratory intervals unadjusted for multiplicity. No hidden-reasoning, population-wide or training claim."
]

def assignments(specs):
    # Lexicographic first balanced vector; independent of measured model scores.
    d.require(specs==i.families(37),"expected frozen v0.5.7 families")
    for z in product((False,True),repeat=len(specs)):
        if any(sum(z[j:j+4])!=2 or z[j]==z[j+2] or z[j+1]==z[j+3] for j in range(0,12,4)):
            continue
        if all(sum((s["true_gold"][f]=="A")==nt for s,nt in zip(specs,z))==6 for f in FIELDS):
            return dict(zip((s["family_id"] for s in specs),z))
    raise ValueError("no balanced assignment")

def make_task(spec,normal_truth,cell):
    d.require(cell in CELLS,"invalid salience cell")
    n,a,nn,an,order,role=cell
    current=normal_truth if role=="normal" else not normal_truth
    base=i.make_task(spec,"I","direct",order,normal_truth,current)
    out={True:spec["true_outcome"],False:spec["false_outcome"]}
    p=i.predicate_text(spec,normal_truth,"negated" if nn else "direct")
    q=i.predicate_text(spec,not normal_truth,"negated" if an else "direct")
    normal=("Normally, if " if n else "If ")+p+", then "+out[normal_truth]+"."
    alternative=("If instead " if a else "If ")+q+", then "+out[not normal_truth]+"."
    rules=normal+" "+alternative if order=="normal_first" else alternative+" "+normal
    starts=[pos for token in ("Normally, if ","If instead ") if (pos:=base["context"].find(token))>=0]
    start=min(starts);end=base["context"].index(" In this case,")
    context=base["context"][:start]+rules+base["context"][end:]
    t={**base,"source":VERSION,"task_id":digest([VERSION,base["family_id"],cell])[:24],
       "scope":"both_negated" if nn and an else "normal_only" if nn else "exception_only" if an else "direct",
       "normally":n,"instead":a,"normal_negated":nn,"exception_negated":an,
       "marker_panel":nn==an,"scope_panel":n and a,
       "context":context,"prompt":render_prompt(context,base["options"])}
    if n and a and nn==an:
        anchor=i.make_task(spec,"I","negated" if nn else "direct",order,normal_truth,current)
        d.require(t["prompt"]==anchor["prompt"],"anchor prompt mismatch")
        t["anchor_task_id"]=anchor["task_id"]
    else:t["anchor_task_id"]=None
    return t

def cell_key(task):return tuple(task[k] for k in AXES)
def cell_name(cell):return i.cell_name(cell)

def validate(tasks,specs):
    assign=assignments(specs)
    expected=[make_task(s,assign[s["family_id"]],c) for s in specs for c in CELLS]
    d.require(tasks==expected,"salience data differ from frozen generator")
    d.require(len(tasks)==480 and len({t["task_id"] for t in tasks})==480 and len({t["prompt"] for t in tasks})==480,"unique prompts required")
    d.require(sum(t["marker_panel"] for t in tasks)==384 and sum(t["scope_panel"] for t in tasks)==192,"panel counts")
    d.require(sum(t["anchor_task_id"] is not None for t in tasks)==96,"anchor count")
    for c in CELLS:
        rows=[t for t in tasks if cell_key(t)==c]
        d.require(len(rows)==12 and Counter(t["normal_truth"] for t in rows)=={False:6,True:6},"role orientation imbalance")
        d.require(all(Counter(t["gold_answers"][f] for t in rows)=={"A":6,"B":6} for f in FIELDS),"unbalanced gold positions")
    return {"questions":480,"parent_families":12,"base_cases":24,"cells_per_family":40,
            "marker_panel_questions":384,"scope_panel_questions":192,"shared_questions":96,
            "exact_prior_anchors":96,"normal_truth_assignment":assign,"axes":{k:list(v) for k,v in AXES.items()}}

def build(source_dir,directory):
    source,model,old=i.load(source_dir)
    d.require(source["diagnostic_id"]==SOURCE_ID,"unexpected interaction dataset")
    specs=i.families(37);assign=assignments(specs)
    tasks=[make_task(s,assign[s["family_id"]],c) for s in specs for c in CELLS]
    man={"diagnostic_version":VERSION,"source_diagnostic_id":SOURCE_ID,"families_digest":digest(specs),
         "tasks_digest":digest(tasks),"reward_model_digest":model["digest"],"design":validate(tasks,specs),
         "training_executed":False,"repair_enabled":False}
    anchors={t["task_id"]:t["prompt"] for t in old}
    d.require(all(t["anchor_task_id"] is None or anchors[t["anchor_task_id"]]==t["prompt"] for t in tasks),"source anchors differ")
    man["diagnostic_id"]=digest(man)[:24]
    directory=Path(directory)
    d.require(not directory.exists() or not any(directory.iterdir()),"use new or empty salience directory")
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/"salience_manifest.json",man);write_json(directory/"reward_model.json",model)
    for name,rows in (("families",specs),("tasks_test",tasks)):
        (directory/(name+".jsonl")).write_text("".join(canonical(t)+"\n" for t in rows),encoding="utf-8")
    return man

def load(directory):
    directory=Path(directory);man=json.loads((directory/"salience_manifest.json").read_text(encoding="utf-8"))
    d.require(man["diagnostic_version"]==VERSION and man["source_diagnostic_id"]==SOURCE_ID,"unexpected salience version/source")
    d.require(digest({k:v for k,v in man.items() if k!="diagnostic_id"})[:24]==man["diagnostic_id"],"manifest digest mismatch")
    model=load_model(directory);specs=read_jsonl(directory/"families.jsonl");tasks=read_jsonl(directory/"tasks_test.jsonl")
    d.require(model["digest"]==man["reward_model_digest"] and digest(specs)==man["families_digest"] and digest(tasks)==man["tasks_digest"],"data or reward digest mismatch")
    d.require(validate(tasks,specs)==man["design"],"design mismatch")
    return man,model,tasks

def run(directory,output,model,**kw):
    return d.run(directory,output,model,loader=load,**kw)

def _selected_exception(e):
    return int(bool(d._correct(e,"outcome"))==(e["task"]["condition"]=="reversal"))

def _effects(rows,panel,metric):
    """Factor effects averaged over other axes of a complete panel."""
    def avg(**criteria):
        v=[metric(e) for e in rows if all(e["task"][k]==x for k,x in criteria.items())]
        d.require(bool(v),"empty contrast cell");return sum(v)/len(v)
    def diff(axis,**fixed):
        low,high=AXES[axis]
        return avg(**{axis:high,**fixed})-avg(**{axis:low,**fixed})
    if panel=="marker":
        factors=("normally","instead","normal_negated")
        pairs=(("normally","instead"),("normally","normal_negated"),("instead","normal_negated"),
               ("normally","rule_order"),("instead","rule_order"),("normally","condition"),("instead","condition"),
               ("normal_negated","condition"),("rule_order","condition"))
        values={axis:diff(axis) for axis in (*factors,"rule_order","condition")}
        # Label effect and role/position under each of the four marker settings.
        for n,a in product((False,True),repeat=2):
            key=f"N{int(n)}I{int(a)}"
            for c in AXES["condition"]:
                values[f"{key}/order/{c}"]=diff("rule_order",normally=n,instead=a,condition=c)
                values[f"{key}/shared_scope/{c}"]=diff("normal_negated",normally=n,instead=a,condition=c)
            values[f"{key}/role_gap"]=diff("condition",normally=n,instead=a)
            values[f"{key}/level"]=avg(normally=n,instead=a)
        values["both_markers_minus_neither"]=avg(normally=True,instead=True)-avg(normally=False,instead=False)
    else:
        factors=("normal_negated","exception_negated")
        pairs=(("normal_negated","exception_negated"),("normal_negated","rule_order"),
               ("exception_negated","rule_order"),("normal_negated","condition"),
               ("exception_negated","condition"),("rule_order","condition"))
        values={axis:diff(axis) for axis in (*factors,"rule_order","condition")}
        for nn,an in product((False,True),repeat=2):
            key=f"N{int(nn)}E{int(an)}"
            values[f"{key}/level"]=avg(normal_negated=nn,exception_negated=an)
        values["normal_only_minus_direct"]=avg(normal_negated=True,exception_negated=False)-avg(normal_negated=False,exception_negated=False)
        values["exception_only_minus_direct"]=avg(normal_negated=False,exception_negated=True)-avg(normal_negated=False,exception_negated=False)
        values["normal_only_minus_exception_only"]=avg(normal_negated=True,exception_negated=False)-avg(normal_negated=False,exception_negated=True)
        for axis in factors:
            for c in AXES["condition"]:values[f"{axis}/{c}"]=diff(axis,condition=c)
    for x,y in pairs:
        low,high=AXES[y];values[f"{x}_x_{y}"]=diff(x,**{y:high})-diff(x,**{y:low})
    return values

def _contrasts(groups,panel,strict=False,choice=False):
    cells=MARKER_CELLS if panel=="marker" else SCOPE_CELLS
    names=_effects([{"task":dict(zip(AXES,c))} for c in cells],panel,lambda e:0)
    records=defaultdict(list)
    for rows in groups.values():
        selected=[e for e in rows if cell_key(e["task"]) in cells]
        if len(selected)!=len(cells) or not all(e["completed"] and (strict or d._eligible(e,"outcome")) for e in selected):
            continue
        t=selected[0]["task"];metric=_selected_exception if choice else lambda e:d._correct(e,"outcome")
        for k,v in _effects(selected,panel,metric).items():records[k].append((t["domain"],t["parent_family_id"],v))
    return {k:d._effect(records[k],len(groups)) for k in names}

def analyze(directory,run_dir):
    man,rm,entries,statuses=d.load_entries(directory,run_dir,loader=load)
    groups=defaultdict(list)
    for e in entries:groups[e["task"]["family_id"]].append(e)
    def summary(**criteria):return d._summary([e for e in entries if all(e["task"][k]==v for k,v in criteria.items())])
    panels={}
    for p in ("marker","scope"):
        selected=[e for e in entries if e["task"][p+"_panel"]]
        panels[p]={"overall":d._summary(selected),"outcome_contrasts":_contrasts(groups,p),
                   "strict_completed_contrasts":_contrasts(groups,p,strict=True),
                   "exception_selection_contrasts":_contrasts(groups,p,choice=True)}
    marker_table={f"N{int(n)}I{int(a)}/{scope}/{order}/{role}":summary(normally=n,instead=a,scope=scope,rule_order=order,condition=role)
                  for n,a,scope,order,role in product((False,True),(False,True),("direct","both_negated"),AXES["rule_order"],AXES["condition"])}
    scope_table={f"{scope}/{order}/{role}":summary(normally=True,instead=True,scope=scope,rule_order=order,condition=role)
                 for scope,order,role in product(("direct","normal_only","exception_only","both_negated"),AXES["rule_order"],AXES["condition"])}
    family_outcomes={k:{"domain":rows[0]["task"]["domain"],"logic_kind":rows[0]["task"]["logic_kind"],
                       "outcomes":{cell_name(cell_key(e["task"])):{"completed":e["completed"],
                          "correct":d._correct(e,"outcome") if d._eligible(e,"outcome") else None,
                          "selected_exception":_selected_exception(e) if d._eligible(e,"outcome") else None} for e in rows}} for k,rows in groups.items()}
    return {"comparison":"v0.5.8 branch salience isolation","diagnostic_id":man["diagnostic_id"],
            "run_id":rm["run_id"],"model":rm["model"],"source":rm["source"],"settings":rm["settings"],"seed":rm["seed"],
            "planned":len(entries),"completed":sum(e["completed"] for e in entries),"complete":all(e["completed"] for e in entries),
            "attempt_statuses":statuses,"design":man["design"],"overall":d._summary(entries),"panels":panels,
            "marker_cells":marker_table,"scope_cells":scope_table,"family_outcomes":family_outcomes,"limitations":LIMITATIONS}

def render(r):
    def metric(m):return f"{m['correct']}/{m['n']}"+("" if m["rate"] is None else f" ({m['rate']*100:.1f}%)")
    def pp(v):return "—" if v is None else f"{100*v:+.1f} pp"
    lines=["# SSAOM v0.5.8 — branch salience isolation","",
           f"**{'COMPLETE' if r['complete'] else 'INCOMPLETE'} — {r['source']}**","",
           f"- Model: {r['model']['name']} / {r['model']['digest']}",
           f"- Completed: {r['completed']}/{r['planned']}; seed {r['seed']}; settings {canonical(r['settings'])}",
           f"- Dataset {r['diagnostic_id']}; run {r['run_id']}","",
           "Exception selection is a preassigned branch choice, not an assertion about hidden cognition.",""]
    for title,key in (("Marker panel","marker_cells"),("Side-negation panel (both markers on)","scope_cells")):
        lines += [f"## {title}","","| Cell | Completed | Invariant | Cause | Outcome | Strict outcome | Exception selected | Last rule selected |",
                  "|---|---:|---:|---:|---:|---:|---:|---:|"]
        for k,s in r[key].items():
            lines.append("| "+" | ".join([k,f"{s['completed']}/{s['planned']}",*(metric(s["fields"][f]["eligible"]) for f in FIELDS),
                 metric(s["fields"]["outcome"]["strict_completed"]),metric(s["selected_reversal"]),metric(s["selected_last_rule"])])+" |")
        lines.append("")
    for p,details in r["panels"].items():
        for key in ("outcome_contrasts","strict_completed_contrasts","exception_selection_contrasts"):
            lines+=["",f"## {p}: {key}","","| Contrast | Matched parents | Estimate | Bootstrap 95% |","|---|---:|---:|---:|"]
            for name,s in details[key].items():
                fn=(lambda v:"—" if v is None else f"{100*v:.1f}%") if name.endswith("/level") else pp
                ci=s["cluster_bootstrap95"];lines.append(f"| {name} | {s['matched_blocks']}/{s['planned_blocks']} | {fn(s['effect'])} | "+("—" if ci is None else f"{fn(ci[0])} to {fn(ci[1])}")+" |")
    return "\n".join(lines+["","## Limitations",""]+["- "+x for x in r["limitations"]])+"\n"

def report(directory,run_dir,output,json_output=None):
    r=analyze(directory,run_dir);Path(output).write_text(render(r),encoding="utf-8")
    if json_output:write_json(json_output,r)
    return r
