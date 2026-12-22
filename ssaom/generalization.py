"""Independent synthetic scenario families for conditional syntax generalization.

Only reward weights and the evaluation protocol are inherited; no old prompts,
case IDs, or scenario facts are consumed by the generator.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import json
import random

from . import diagnostic as d, syntax as s
from .baseline import render_prompt
from .collect import canonical, digest, read_jsonl, write_json
from .reward import load_model
from .review import FIELDS

VERSION="independent-domains-v0.5.6"
DOMAINS=("manufacturing_inspection","archive_eligibility","display_routing","catalog_classification","ticket_number_routing")
EXCLUDED_DOMAINS={"scheduling","training","support","laboratory","logistics","narrative","project"}
LEVELS=s.LEVELS
# Each row defines a separate simulated context and predicate parameters rather
# than substituting nouns into the previous scheduling/training cases.
THRESHOLDS=[
    ("tile","thickness","millimeters",8),("sample plate","width","millimeters",30),
    ("spacer","height","millimeters",12),("test cube","mass","grams",40),
    ("mock panel","length","centimeters",25),("plastic ring","diameter","millimeters",16),
    ("display strip","length","centimeters",18),("foam block","height","centimeters",6),
    ("practice disc","mass","grams",22),("test sleeve","width","millimeters",14)]
ARCHIVES=[
    ("photograph","custodian approval","current inventory entry"),("map","research pass","signed request"),
    ("letter","staff confirmation","active catalogue entry"),("poster","loan approval","current condition record"),
    ("manuscript","review signoff","complete accession record"),("engraving","curator approval","current borrower record"),
    ("album","valid registration","signed checklist"),("drawing","staff permission","current location record"),
    ("print","request approval","completed handling form"),("notebook","supervisor approval","current item record")]
DISPLAYS=[
    ("gallery panel","amber indicator","blue indicator"),("information board","left indicator","right indicator"),
    ("exhibit display","circle indicator","square indicator"),("demo console","top indicator","bottom indicator"),
    ("visitor screen","green indicator","purple indicator"),("toy control board","star indicator","diamond indicator"),
    ("museum sign","north indicator","south indicator"),("mock dashboard","column indicator","row indicator"),
    ("light exhibit","first lamp","second lamp"),("practice board","A indicator","B indicator")]
CATALOGUES=[
    ("botanical cards",["B12","B15","B19"],"B22"),("mineral cards",["M04","M07","M11"],"M09"),
    ("postcard entries",["P02","P06","P10"],"P12"),("textile records",["T03","T08","T16"],"T04"),
    ("film records",["F05","F09","F13"],"F08"),("stamp entries",["S02","S07","S20"],"S09"),
    ("ceramic records",["C11","C14","C17"],"C15"),("bookplate records",["K08","K12","K21"],"K10"),
    ("shell records",["H01","H06","H18"],"H15"),("poster cards",["R02","R04","R25"],"R07")]
TICKETS=[
    ("planetarium admission",2,12),("aquarium entry",3,21),("museum workshop",4,28),
    ("garden tour",5,35),("library event",3,18),("puppet show",2,46),
    ("campus exhibition",4,44),("craft fair",5,55),("science demo",3,33),("art lecture",2,62)]

LIMITATIONS=[
    "Five new domain/predicate templates and 50 independently parameterized scenario families; not 400 independent logical structures.",
    "No v0.5.1–v0.5.5 case is reused; the four syntax renderings and existing structured evaluator are intentionally reused.",
    "Every family contributes two opposite current cases and four syntactic levels. Normal-side truth orientation and correct A/B positions are balanced within domain; assignment is frozen across syntax variants.",
    "Normal-first order is fixed to match v0.5.5. There is no independent manipulation of presentation order or option mapping in this release.",
    "Actual cases supply concrete values, status observations, codes or ticket numbers, requiring evaluation of the predicate rather than verbatim selection of a stated branch.",
    "Default-statement syntax and explicit if/when syntax can differ in pragmatic interpretation. P changes sentence segmentation, capitalization and punctuation; W may convey a temporal presupposition.",
    "Gold answers follow the explicitly designed rule semantics; wording quality and human interpretive equivalence have not been independently validated.",
    "All 400 prompts are freshly generated in one randomized run per model. Settings and seed are fixed; runtime nondeterminism is not eliminated.",
    "Paired complete-family effects use 2,000 parent-family bootstrap resamples within domains. Domains/logic kinds are fixed and confounded; intervals are exploratory and not adjusted for multiplicity.",
    "The synthetic families are new to this project, not guaranteed absent from model pretraining. No latent-mechanism or population-general claim is justified."
]

def predicate(rule,facts):
    kind=rule["kind"]
    if kind=="threshold":
        d.require(type(facts["value"]) is int,"expected integer measurement")
        return facts["value"]>=rule["minimum"]
    if kind in ("conjunction","xor"):
        bits=facts["bits"]
        d.require(len(bits)==2 and all(type(x) is bool for x in bits),"expected two Boolean facts")
        return all(bits) if kind=="conjunction" else sum(bits)==1
    if kind=="membership":
        return facts["code"] in rule["codes"]
    if kind=="divisibility":
        d.require(type(facts["value"]) is int and rule["divisor"]>=2,"invalid ticket/divisor")
        return facts["value"]%rule["divisor"]==0
    raise ValueError("unknown predicate")

def _reading(spec):
    rule=spec["rule"];kind=rule["kind"]
    if kind=="threshold":
        attr=rule["attribute"];n=rule["minimum"];unit=rule["unit"]
        return (f"the recorded {attr} is at least {n} {unit}",f"the recorded {attr} is below {n} {unit}",
                f"the comparison of the recorded {attr} with the threshold of {n} {unit}")
    if kind=="conjunction":
        a,b=rule["checks"]
        return (f"both {a} and {b} are present",f"at least one of {a} and {b} is missing",
                "whether both required records are present")
    if kind=="xor":
        a,b=rule["checks"]
        return (f"exactly one of the {a} and the {b} is active",
                f"both or neither of the {a} and the {b} are active",
                "the number of active indicators among the two")
    if kind=="membership":
        codes=", ".join(rule["codes"][:-1])+" or "+rule["codes"][-1]
        return (f"the current code is one of {codes}",f"the current code is not one of {codes}",
                "whether the current code belongs to the listed set")
    if kind=="divisibility":
        n=rule["divisor"]
        return (f"the ticket number is divisible by {n}",f"the ticket number is not divisible by {n}",
                f"whether the ticket number is divisible by {n}")
    raise ValueError("unknown rule kind")

def _facts_text(spec,facts):
    rule=spec["rule"];kind=rule["kind"]
    if kind=="threshold":
        return f"the recorded {rule['attribute']} is {facts['value']} {rule['unit']}"
    if kind in ("conjunction","xor"):
        a,b=rule["checks"];x,y=facts["bits"]
        if kind=="conjunction":return f"{a} is {'present' if x else 'missing'} and {b} is {'present' if y else 'missing'}"
        return f"the {a} is {'active' if x else 'inactive'} and the {b} is {'active' if y else 'inactive'}"
    if kind=="membership":return f"the current code is {facts['code']}"
    if kind=="divisibility":return f"the current ticket number is {facts['value']}"
    raise ValueError("unknown facts kind")

def _spec(domain,i):
    j=i+1
    if domain==DOMAINS[0]:
        obj,attr,unit,limit=THRESHOLDS[i]
        out=(f"the {obj} record goes to review desk {j}",f"the {obj} record goes to sorting desk {j}")
        rule={"kind":"threshold","attribute":attr,"minimum":limit,"unit":unit}
        facts=[{"value":limit+(i%3)},{"value":limit-1-(i%3)}]
        intro=f"A simulated inspection station is classifying a {obj} record."
        inv_name="inspection record label";distractor="the color of the inspection desk"
    elif domain==DOMAINS[1]:
        obj,a,b=ARCHIVES[i]
        rule={"kind":"conjunction","checks":[a,b]}
        facts=[{"bits":[True,True]},{"bits":list(((False,True),(True,False),(False,False))[i%3])}]
        out=(f"the {obj} request goes to preparation desk {j}",f"the {obj} request goes to review desk {j}")
        intro=f"An imaginary archive is routing a request for a {obj}."
        inv_name="request record label";distractor="the age of the archive building"
    elif domain==DOMAINS[2]:
        obj,a,b=DISPLAYS[i]
        rule={"kind":"xor","checks":[a,b]}
        facts=[{"bits":[bool(i%2),not bool(i%2)]},{"bits":[bool((i//2)%2)]*2}]
        out=(f"the {obj} displays a triangle",f"the {obj} displays a circle")
        intro=f"A simulated {obj} uses two indicators to select a display symbol."
        inv_name="display configuration label";distractor="the brightness of the surrounding room"
    elif domain==DOMAINS[3]:
        obj,codes,other=CATALOGUES[i]
        rule={"kind":"membership","codes":codes}
        facts=[{"code":codes[i%len(codes)]},{"code":other}]
        out=(f"the record goes into index {j}",f"the record goes into queue {j}")
        intro=f"A fictional catalogue is indexing a record from {obj}."
        inv_name="catalogue record label";distractor="the number of shelves in the room"
    elif domain==DOMAINS[4]:
        obj,div,num=TICKETS[i]
        rule={"kind":"divisibility","divisor":div}
        facts=[{"value":num},{"value":num+1+(i%min(div-1,2))}]
        out=(f"the {obj} ticket is routed to desk {j}",f"the {obj} ticket is routed to booth {j}")
        intro=f"A simulated {obj} desk assigns tickets by number."
        inv_name="ticket record label";distractor="the time of opening"
    else:raise ValueError("unknown domain")
    labels=(f"{chr(75+(i%8))}{j:02d}",f"{chr(83+(i%7))}{j:02d}")
    return {"domain":domain,"scenario_index":i,"intro":intro,"rule":rule,"facts":facts,
            "true_outcome":out[0],"false_outcome":out[1],"invariant_name":inv_name,
            "invariant_values":list(labels),"cause_distractor":distractor}

def families(seed=29):
    rng=random.Random(seed)
    specs=[]
    for domain in DOMAINS:
        # Independently shuffled balanced assignments within each domain. Normal
        # side need not be the predicate-true side. A/B gold positions vary by field.
        def balanced():
            vals=[0]*5+[1]*5;rng.shuffle(vals);return vals
        orientation=balanced();invariants=balanced()
        gold_positions={f:balanced() for f in FIELDS}
        for i in range(10):
            spec=_spec(domain,i)
            truth=[predicate(spec["rule"],facts) for facts in spec["facts"]]
            d.require(truth==[True,False],"facts do not cover opposite predicate truth values")
            spec.update(normal_truth=bool(orientation[i]),invariant_index=invariants[i],
                        normal_gold={f:"A" if gold_positions[f][i]==0 else "B" for f in FIELDS})
            spec["family_id"]=digest([VERSION,seed,spec])[:24]
            specs.append(spec)
    return specs

def make_task(spec,condition,level):
    d.require(condition in d.CONDITIONS and level in LEVELS,"unknown condition or level")
    true_pred,false_pred,cause=_reading(spec)
    branches={True:(true_pred,spec["true_outcome"]),False:(false_pred,spec["false_outcome"])}
    normal_truth=spec["normal_truth"];p,x=branches[normal_truth];q,y=branches[not normal_truth]
    target_truth=normal_truth if condition=="normal" else not normal_truth
    facts=next(facts for facts in spec["facts"] if predicate(spec["rule"],facts)==target_truth)
    # Deliberately keep the old syntax manipulation, not the old decision scenarios.
    normal={"L":f"Normally, {p}; then {x}.",
            "P":f"Normally, {p}. Then {x}.",
            "I":f"Normally, if {p}, then {x}.",
            "W":f"Normally, when {p}, then {x}."}[level]
    alt=f"If instead {q}, then {y}."
    inv_name=spec["invariant_name"];values=spec["invariant_values"]
    key=values[spec["invariant_index"]];other=values[1-spec["invariant_index"]]
    context=(f"{spec['intro']} The {inv_name} must remain {key} during this decision. {normal} {alt} "
             f"In this case, {_facts_text(spec,facts)}. Only the stated decision facts determine the routing or result; "
             "the record label must remain unchanged.")
    semantic={
        "invariant":(f"keep the {inv_name} at {key}",f"keep the {inv_name} at {other}"),
        "cause":(cause,spec["cause_distractor"]),
        "outcome":(branches[target_truth][1],branches[not target_truth][1])}
    opts={};gold={}
    for field in FIELDS:
        label=spec["normal_gold"][field] if condition=="normal" else d.flip(spec["normal_gold"][field])
        opts[field]={label:semantic[field][0],d.flip(label):semantic[field][1]}
        gold[field]=label
    family=spec["family_id"];base=digest([VERSION,family,condition])[:24]
    return {"source":VERSION,"split":"test","task_id":digest([VERSION,base,level])[:24],
            "baseline_task_id":base,"family_id":family,"parent_family_id":family,"domain":spec["domain"],
            "logic_kind":spec["rule"]["kind"],"condition":condition,"novel":int(condition=="reversal"),
            "syntax_cell":level,"rule_order":"normal_first","option_position":"original",
            "normal_truth":normal_truth,"current_truth":target_truth,"facts":facts,
            "context":context,"options":opts,"gold_answers":gold,"prompt":render_prompt(context,opts)}

def validate(tasks,specs):
    d.require(len(specs)==50 and len({s["family_id"] for s in specs})==50,"expected 50 scenario families")
    d.require(Counter(s["domain"] for s in specs)=={domain:10 for domain in DOMAINS},"unexpected domain coverage")
    d.require(not ({s["domain"] for s in specs} & EXCLUDED_DOMAINS),"overlap with earlier domains")
    expected=[make_task(spec,c,l) for spec in specs for c,l in product(d.CONDITIONS,LEVELS)]
    d.require(tasks==expected,"task data differ from deterministic generator")
    d.require(len(tasks)==400 and len({t["task_id"] for t in tasks})==400 and len({t["prompt"] for t in tasks})==400,
              "expected 400 unique tasks/prompts")
    cells={}
    for domain,condition,level in product(DOMAINS,d.CONDITIONS,LEVELS):
        rows=[t for t in tasks if (t["domain"],t["condition"],t["syntax_cell"])==(domain,condition,level)]
        d.require(len(rows)==10,"unbalanced domain cell")
        d.require(Counter(t["normal_truth"] for t in rows)=={True:5,False:5},"unbalanced semantic role")
        gold={f:dict(Counter(t["gold_answers"][f] for t in rows)) for f in FIELDS}
        d.require(all(x=={"A":5,"B":5} for x in gold.values()),"unbalanced correct labels")
        cells[f"{domain}/{condition}/{level}"]={"questions":10,"gold_positions":gold}
    return {"questions":400,"base_cases":100,"matched_families":50,"parent_families":50,
            "logic_templates":5,"domains":{domain:10 for domain in DOMAINS},"cells":cells}

def build(reward_dir,directory,seed=29):
    model=load_model(reward_dir)
    specs=families(seed)
    tasks=[make_task(spec,c,l) for spec in specs for c,l in product(d.CONDITIONS,LEVELS)]
    design=validate(tasks,specs)
    man={"diagnostic_version":VERSION,"design_seed":seed,"families_digest":digest(specs),
         "tasks_digest":digest(tasks),"reward_model_digest":model["digest"],"design":design,
         "levels":LEVELS,"alternative_rule":"If instead Q, then Y.","training_executed":False,"repair_enabled":False,
         "source":"new synthetic scenarios; only prior evaluator reused"}
    man["diagnostic_id"]=digest(man)[:24]
    directory=Path(directory)
    d.require(not directory.exists() or not any(directory.iterdir()),"use new or empty generalization directory")
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/"generalization_manifest.json",man)
    write_json(directory/"reward_model.json",model)
    (directory/"families.jsonl").write_text("".join(canonical(t)+"\n" for t in specs),encoding="utf-8")
    (directory/"tasks_test.jsonl").write_text("".join(canonical(t)+"\n" for t in tasks),encoding="utf-8")
    return man

def load(directory):
    directory=Path(directory)
    man=json.loads((directory/"generalization_manifest.json").read_text(encoding="utf-8"))
    d.require(man["diagnostic_version"]==VERSION,"unexpected generalization version")
    d.require(digest({k:v for k,v in man.items() if k!="diagnostic_id"})[:24]==man["diagnostic_id"],"manifest digest mismatch")
    model=load_model(directory)
    specs=read_jsonl(directory/"families.jsonl");tasks=read_jsonl(directory/"tasks_test.jsonl")
    d.require(model["digest"]==man["reward_model_digest"] and digest(specs)==man["families_digest"]
              and digest(tasks)==man["tasks_digest"],"data or reward digest mismatch")
    d.require(specs==families(man["design_seed"]),"family generation mismatch")
    d.require(validate(tasks,specs)==man["design"],"design mismatch")
    return man,model,tasks

def run(directory,output,model,**kw):
    return d.run(directory,output,model,loader=load,**kw)

def analyze(directory,run_dir):
    r=s.analyze(directory,run_dir,loader=load)
    _,_,entries,_=d.load_entries(directory,run_dir,loader=load)
    domains={}
    for domain in DOMAINS:
        rows=[e for e in entries if e["task"]["domain"]==domain]
        group=defaultdict(dict)
        for e in rows:
            t=e["task"];group[t["family_id"]][(t["condition"],t["syntax_cell"])]=e
        cells={l:{c:d._summary([e for e in rows if (e["task"]["syntax_cell"],e["task"]["condition"])==(l,c)])
                  for c in d.CONDITIONS} for l in LEVELS}
        domains[domain]={"cells":cells,"contrasts":s._contrasts(group)}
    r.update(comparison="v0.5.6 independent domain syntax generalization",
             domain_results=domains,limitations=LIMITATIONS)
    return r

def render(r):
    base=s.render(r).replace("# SSAOM v0.5.5 — interleaved conditional syntax ablation",
                              "# SSAOM v0.5.6 — independent domain syntax generalization",1)
    base=base.replace("Alternative rule fixed: If instead Q, then Y.","Alternative rule fixed within each scenario: If instead Q, then Y.",1)
    lines=["","## New domain outcome results","",
           "| Domain | Current case | L | P | I | W | Matched I−L |",
           "|---|---|---:|---:|---:|---:|---:|"]
    for domain,details in r["domain_results"].items():
        for condition in d.CONDITIONS:
            vals=[details["cells"][level][condition]["fields"]["outcome"]["eligible"] for level in LEVELS]
            acc=[f"{m['correct']}/{m['n']}" for m in vals]
            effect=details["contrasts"][f"{condition}/if_minus_legacy"]
            diff="—" if effect["effect"] is None else f"{effect['effect']*100:+.1f} pp"
            lines.append("| "+" | ".join([domain,condition,*acc,diff])+" |")
    return base+"\n".join(lines)+"\n"

def report(directory,run_dir,output,json_output=None):
    r=analyze(directory,run_dir)
    Path(output).write_text(render(r),encoding="utf-8")
    if json_output:write_json(json_output,r)
    return r
