"""Fully crossed, semantically matched conditional framing intervention."""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import json
import random

from . import diagnostic as d
from .baseline import render_prompt
from .collect import canonical, digest, read_jsonl, write_json
from .reward import load_model
from .review import FIELDS

VERSION="semantic-syntax-interaction-v0.5.7"
AXES={
    "syntax_cell":("L","I"),
    "scope":("direct","negated"),
    "rule_order":("normal_first","exception_first"),
    "normal_truth":(False,True),
    "current_truth":(False,True),
}
CELLS=list(product(*AXES.values()))
DOMAINS={
    "ceramics_workshop":[("glaze sample","surface check","batch check"),("clay sample","dryness check","shape check"),("kiln tile","size check","finish check"),("test bowl","rim check","base check")],
    "community_garden":[("seed tray","moisture flag","shade flag"),("herb planter","label flag","watering flag"),("garden bed","soil flag","drainage flag"),("plant pot","spacing flag","light flag")],
    "instrument_rehearsal":[("practice score","tempo check","notation check"),("music stand","position check","height check"),("practice instrument","tuning check","case check"),("rehearsal recording","level check","channel check")],
}
LIMITATIONS=[
    "384 prompts, 12 parent families in three simulated contexts; only two Boolean predicate types (AND and XOR). Not 384 independent structures.",
    "Scope means replacing each direct predicate with a logically equivalent negated complement, not independently increasing computational complexity. Negation, wording and length co-vary.",
    "Normally plus declarative legacy wording may carry a different pragmatic interpretation from Normally, if. Gold labels use the designed Boolean semantics; independent human equivalence review is pending.",
    "Order swaps the exact two rule sentences; exception-first 'If instead' changes discourse context and is not a pure recency intervention.",
    "Normal/exception role is crossed with predicate truth: both role assignments are evaluated for exactly the same facts, outcome mapping, options and gold. Current role is derived, not an additional independent factor.",
    "Within each family and current truth, all 16 presentation variants share a generation seed. Randomized schedule and fixed settings reduce, not eliminate, runtime drift.",
    "Main contrasts and selected difference-in-differences share complete 32-cell families with all outcome choices eligible. Strict completed sensitivity scores invalid outcomes as wrong, excludes pending families.",
    "Parent-family bootstrap within fixed domains (2,000 replicates) is exploratory, not multiplicity adjusted; 12 clusters give uncertain intervals. Do not interpret zero-width estimates as proof of no effect.",
    "No raw hidden reasoning is measured; no training/repair; no claim of general LLM mechanisms or pretraining novelty."
]

def predicate(kind,bits):
    d.require(len(bits)==2 and all(type(x) is bool for x in bits),"expected two Boolean facts")
    if kind=="and":return all(bits)
    if kind=="xor":return sum(bits)==1
    raise ValueError("unknown Boolean kind")

def families(seed=37):
    rng=random.Random(seed);specs=[]
    for domain,items in DOMAINS.items():
        positions={f:rng.sample(["A","A","B","B"],4) for f in FIELDS}
        for i,(obj,a,b) in enumerate(items):
            kind="and" if i%2==0 else "xor"
            truth_bits=[list(bits) for bits in product((False,True),repeat=2) if predicate(kind,bits)]
            false_bits=[list(bits) for bits in product((False,True),repeat=2) if not predicate(kind,bits)]
            spec={"domain":domain,"subject":obj,"checks":[a,b],"logic_kind":kind,
                  "true_facts":rng.choice(truth_bits),"false_facts":rng.choice(false_bits),
                  "true_outcome":f"the {obj} record goes to desk K{i+1}",
                  "false_outcome":f"the {obj} record goes to desk M{i+1}",
                  "label":f"R{i+21}","other_label":f"S{i+21}","true_gold":{f:positions[f][i] for f in FIELDS}}
            spec["family_id"]=digest([VERSION,seed,spec])[:24];specs.append(spec)
    return specs

def predicate_text(spec,truth,scope):
    a,b=spec["checks"]
    subject=f"the {a} and the {b}"
    if spec["logic_kind"]=="and":
        direct={True:f"both {subject} are active",False:f"at least one of {subject} is inactive"}
    else:
        direct={True:f"exactly one of {subject} is active",False:f"both or neither of {subject} are active"}
    return direct[truth] if scope=="direct" else "it is not the case that "+direct[not truth]

def make_task(spec,syntax_cell,scope,rule_order,normal_truth,current_truth):
    cell=(syntax_cell,scope,rule_order,normal_truth,current_truth)
    d.require(cell in CELLS,"unknown interaction cell")
    p=predicate_text(spec,normal_truth,scope);q=predicate_text(spec,not normal_truth,scope)
    out={True:spec["true_outcome"],False:spec["false_outcome"]}
    normal=(f"Normally, {p}; then {out[normal_truth]}." if syntax_cell=="L" else f"Normally, if {p}, then {out[normal_truth]}.")
    alt=f"If instead {q}, then {out[not normal_truth]}."
    rule_text=normal+" "+alt if rule_order=="normal_first" else alt+" "+normal
    bits=spec["true_facts"] if current_truth else spec["false_facts"]
    d.require(predicate(spec["logic_kind"],bits)==current_truth,"incorrect fact truth")
    a,b=spec["checks"]
    intro=f"In a simulated {spec['domain'].replace('_',' ')}, a decision is made about a {spec['subject']} record."
    facts=f"the {a} is {'active' if bits[0] else 'inactive'} and the {b} is {'active' if bits[1] else 'inactive'}"
    label=spec["label"];other=spec["other_label"]
    context=(f"{intro} The record label must remain {label}. {rule_text} In this case, {facts}. "
             "Only the stated decision facts determine the result; the record label must remain unchanged.")
    semantic={"invariant":(f"keep the record label at {label}",f"keep the record label at {other}"),
              "cause":(f"the joint status of the {a} and the {b}","the color of the room"),
              "outcome":(out[current_truth],out[not current_truth])}
    gold={};opts={}
    for f in FIELDS:
        g=spec["true_gold"][f] if current_truth else d.flip(spec["true_gold"][f])
        gold[f]=g;opts[f]={g:semantic[f][0],d.flip(g):semantic[f][1]}
    # Keep all options and gold fixed across the 16 renderings of a given facts case.
    family=spec["family_id"];base=digest([VERSION,family,current_truth])[:24]
    condition="normal" if normal_truth==current_truth else "reversal"
    return {"source":VERSION,"split":"test","task_id":digest([VERSION,family,cell])[:24],
            "baseline_task_id":base,"family_id":family,"parent_family_id":family,"domain":spec["domain"],
            "logic_kind":spec["logic_kind"],"condition":condition,"novel":int(condition=="reversal"),
            "syntax_cell":syntax_cell,"scope":scope,"rule_order":rule_order,"option_position":"fixed",
            "normal_truth":normal_truth,"current_truth":current_truth,"facts":{"bits":bits},
            "context":context,"options":opts,"gold_answers":gold,"prompt":render_prompt(context,opts)}

def cell_key(t):
    return tuple(t[k] for k in AXES)

def cell_name(cell):
    return "/".join(str(x).lower() for x in cell)

def validate(tasks,specs):
    d.require(len(specs)==12 and len({s["family_id"] for s in specs})==12,"expected 12 parent families")
    d.require(Counter(s["domain"] for s in specs)=={domain:4 for domain in DOMAINS},"incorrect domain balance")
    expected=[make_task(spec,*cell) for spec in specs for cell in CELLS]
    d.require(tasks==expected,"factorial task data differ from generator")
    d.require(len(tasks)==384 and len({t["task_id"] for t in tasks})==384 and len({t["prompt"] for t in tasks})==384,"expected 384 unique prompts")
    for domain,cell in product(DOMAINS,CELLS):
        rows=[t for t in tasks if t["domain"]==domain and cell_key(t)==cell]
        d.require(len(rows)==4 and all(Counter(t["gold_answers"][f] for t in rows)=={"A":2,"B":2} for f in FIELDS),"unbalanced cell")
    for t in tasks:
        d.require(t["condition"]==("normal" if t["normal_truth"]==t["current_truth"] else "reversal"),"role mismatch")
    return {"questions":384,"parent_families":12,"base_cases":24,"cells_per_family":32,
            "domain_families":{k:4 for k in DOMAINS},"predicate_families":{"and":6,"xor":6},
            "axes":{k:list(v) for k,v in AXES.items()}}

def build(reward_dir,directory,seed=37):
    model=load_model(reward_dir);specs=families(seed)
    tasks=[make_task(spec,*cell) for spec in specs for cell in CELLS]
    man={"diagnostic_version":VERSION,"design_seed":seed,"families_digest":digest(specs),
         "tasks_digest":digest(tasks),"reward_model_digest":model["digest"],"design":validate(tasks,specs),
         "training_executed":False,"repair_enabled":False,"source":"new synthetic factorial families"}
    man["diagnostic_id"]=digest(man)[:24]
    directory=Path(directory)
    d.require(not directory.exists() or not any(directory.iterdir()),"use new or empty interaction directory")
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/"interaction_manifest.json",man);write_json(directory/"reward_model.json",model)
    for name,rows in (("families",specs),("tasks_test",tasks)):
        (directory/(name+".jsonl")).write_text("".join(canonical(t)+"\n" for t in rows),encoding="utf-8")
    return man

def load(directory):
    directory=Path(directory);man=json.loads((directory/"interaction_manifest.json").read_text(encoding="utf-8"))
    d.require(man["diagnostic_version"]==VERSION,"unexpected interaction version")
    d.require(digest({k:v for k,v in man.items() if k!="diagnostic_id"})[:24]==man["diagnostic_id"],"manifest digest mismatch")
    model=load_model(directory);specs=read_jsonl(directory/"families.jsonl");tasks=read_jsonl(directory/"tasks_test.jsonl")
    d.require(model["digest"]==man["reward_model_digest"] and digest(specs)==man["families_digest"] and digest(tasks)==man["tasks_digest"],"data or reward digest mismatch")
    d.require(specs==families(man["design_seed"]) and validate(tasks,specs)==man["design"],"factorial design mismatch")
    return man,model,tasks

def run(directory,output,model,**kw):
    return d.run(directory,output,model,loader=load,**kw)

# Reference -> target. Role is derived from the two independently crossed truth axes.
FACTORS={**AXES,"condition":("normal","reversal")}
MAIN={"if_minus_legacy":"syntax_cell","negated_minus_direct":"scope",
      "exception_first_minus_normal_first":"rule_order","normal_true_minus_normal_false":"normal_truth",
      "true_minus_false":"current_truth","reversal_minus_normal":"condition"}
INTERACTIONS={
    "syntax_x_scope":("syntax_cell","scope"),
    "syntax_x_order":("syntax_cell","rule_order"),
    "syntax_x_role":("syntax_cell","condition"),
    "syntax_x_assignment":("syntax_cell","normal_truth"),
    "syntax_x_truth":("syntax_cell","current_truth"),
    "scope_x_role":("scope","condition"),
    "order_x_role":("rule_order","condition"),
}

def _block_effects(rows):
    def avg(**criteria):
        v=[d._correct(e,"outcome") for e in rows if all(e["task"][k]==x for k,x in criteria.items())]
        d.require(bool(v),"empty contrast cell");return sum(v)/len(v)
    def diff(axis,**fixed):
        a,b=FACTORS[axis];return avg(**{axis:b,**fixed})-avg(**{axis:a,**fixed})
    values={name:diff(axis) for name,axis in MAIN.items()}
    values.update({f"if_minus_legacy/{axis}={str(v).lower()}":diff("syntax_cell",**{axis:v})
                   for axis in ("scope","rule_order","condition","normal_truth","current_truth") for v in FACTORS[axis]})
    for name,(x,y) in INTERACTIONS.items():
        a,b=FACTORS[y];values[name]=diff(x,**{y:b})-diff(x,**{y:a})
    return values

def _contrasts(groups,strict=False):
    records=defaultdict(list)
    # Derive exact set of requested names even with no eligible families.
    names=list(MAIN)+[f"if_minus_legacy/{axis}={str(v).lower()}" for axis in ("scope","rule_order","condition","normal_truth","current_truth") for v in FACTORS[axis]]+list(INTERACTIONS)
    for rows in groups.values():
        if len(rows)!=32 or not all(e["completed"] and (strict or d._eligible(e,"outcome")) for e in rows):continue
        t=rows[0]["task"]
        for k,v in _block_effects(rows).items():records[k].append((t["domain"],t["parent_family_id"],v))
    return {k:d._effect(records[k],len(groups)) for k in names}

def analyze(directory,run_dir):
    man,runman,entries,statuses=d.load_entries(directory,run_dir,loader=load)
    groups=defaultdict(list)
    for e in entries:groups[e["task"]["family_id"]].append(e)
    cells={cell_name(c):d._summary([e for e in entries if cell_key(e["task"])==c]) for c in CELLS}
    marginal={axis:{str(v).lower():d._summary([e for e in entries if e["task"][axis]==v]) for v in values} for axis,values in {**FACTORS,"logic_kind":("and","xor"),"domain":tuple(DOMAINS)}.items()}
    # Family-by-cell results allow matched cross-model comparisons later, without claiming raw response verification.
    family_outcomes={k:{"domain":rows[0]["task"]["domain"],"logic_kind":rows[0]["task"]["logic_kind"],
                       "outcomes":{cell_name(cell_key(e["task"])):{"completed":e["completed"],
                            "correct":d._correct(e,"outcome") if d._eligible(e,"outcome") else None} for e in rows}} for k,rows in groups.items()}
    return {"comparison":"v0.5.7 semantic-syntax interaction","diagnostic_id":man["diagnostic_id"],"run_id":runman["run_id"],
            "source":runman["source"],"model":runman["model"],"settings":runman["settings"],"seed":runman["seed"],
            "planned":len(entries),"completed":sum(e["completed"] for e in entries),"complete":all(e["completed"] for e in entries),
            "attempt_statuses":statuses,"design":man["design"],"overall":d._summary(entries),"cells":cells,
            "marginal":marginal,"contrasts":_contrasts(groups),"strict_completed_contrasts":_contrasts(groups,True),
            "family_outcomes":family_outcomes,"limitations":LIMITATIONS}

def render(r):
    def metric(m):return f"{m['correct']}/{m['n']}"+("" if m["rate"] is None else f" ({m['rate']*100:.1f}%)")
    def pp(v):return "—" if v is None else f"{100*v:+.1f} pp"
    lines=["# SSAOM v0.5.7 — semantic-syntax interaction","",
           f"**{'COMPLETE' if r['complete'] else 'INCOMPLETE'} — {r['source']}**","",
           f"- Model: {r['model']['name']} / {r['model']['digest']}",
           f"- Completed: {r['completed']}/{r['planned']}; seed {r['seed']}; settings {canonical(r['settings'])}",
           f"- Dataset {r['diagnostic_id']}; run {r['run_id']}","",
           "## Performance","","| Axis / level | Completed | Invariant | Cause | Outcome | Strict outcome | Exact |",
           "|---|---:|---:|---:|---:|---:|---:|"]
    for axis,levels in {"overall":{"all":r["overall"]},**r["marginal"]}.items():
        for level,s in levels.items():
            lines.append("| "+" | ".join([f"{axis}/{level}",f"{s['completed']}/{s['planned']}",
                    *(metric(s["fields"][f]["eligible"]) for f in FIELDS),metric(s["fields"]["outcome"]["strict_completed"]),metric(s["exact_match"])])+" |")
    for title,key in (("Complete eligible-family contrasts","contrasts"),("Strict completed sensitivity","strict_completed_contrasts")):
        lines+=["",f"## {title}","","| Contrast | Matched families | Effect | Bootstrap 95% |","|---|---:|---:|---:|"]
        for name,v in r[key].items():
            ci=v["cluster_bootstrap95"];lines.append(f"| {name} | {v['matched_blocks']}/{v['planned_blocks']} | {pp(v['effect'])} | "+("—" if ci is None else f"{pp(ci[0])} to {pp(ci[1])}")+" |")
    lines+=["","## Limitations",""]+["- "+x for x in r["limitations"]]
    return "\n".join(lines)+"\n"

def report(directory,run_dir,output,json_output=None):
    r=analyze(directory,run_dir);Path(output).write_text(render(r),encoding="utf-8")
    if json_output:write_json(json_output,r)
    return r
