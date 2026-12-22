"""Observable predicate/branch/outcome dissociation on frozen v0.5.8 anchors."""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import json

from . import diagnostic as d, interaction as i, salience as s
from .baseline import CHOICE_HEADER
from .collect import canonical, digest, read_jsonl, write_json
from .review import FIELDS
from .reward import load_model, score as core_score, parse_response

VERSION="predicate-outcome-dissociation-v0.5.9"
SOURCE_ID="13c491ede86444a2af30d7c7"
ARMS=("baseline","probe","truth_oracle","branch_oracle")
STAGES=("first_truth","second_truth","applied_rule")
RESPONSE_SCHEMA={**{k:["A","B"] for k in FIELDS},
                 "first_truth":[True,False],"second_truth":[True,False],"applied_rule":["first","second"]}
STAGE_INSTRUCTION=(
    '\nReturn only a JSON object with exactly these keys in this order: '
    '"first_truth", "second_truth", "applied_rule", "invariant", "cause", "outcome". '
    'For first_truth and second_truth, give JSON booleans true or false for the condition of the first '
    'and second rule as they appear in the text (not whether the result is desirable). '
    'For applied_rule, give "first" or "second" for the rule that applies to the current case. '
    'For invariant, cause, and outcome, give "A" or "B". No explanation.'
)
LIMITATIONS=[
    "96 frozen v0.5.8 explicit-If prompts with both markers, both-direct or both-negated scope, both rule orders and both current roles; 12 parents, two Boolean types, three contexts. No asymmetrical negation, marker-absent or new-domain generalization in this release.",
    "Four freshly interleaved arms: exact baseline; probe with extra truth and applied-rule responses; truth oracle adds correct externally computed predicate truth values to the probe; branch oracle adds the correct physical rule index instead. Neither oracle gives an outcome option key or outcome sentence.",
    "Probe outputs are observable commitments, not a trace of a hidden sequential computation. Joint correctness, consistency and oracle rescue cannot establish a latent causal mechanism. Extra requested fields may themselves alter performance.",
    "Oracle cues deliberately simplify the task by revealing intermediate information (truth values imply the applicable rule in these complementary binary cases). Cue wording/length also change; truth versus branch cues are distinct renderings, not isolated interventions on internal states.",
    "Rule names first/second refer to physical sentence order, not normal/reversal labels. Outcome consistency uses the known truth-to-outcome mapping; consistency is distinct from correctness.",
    "Core exact match/reward retain the original three-field evaluator. Full-response accuracy is reported separately for the six-field arms; not comparable to baseline as a six-field metric.",
    "Paired primary effects require all four arms and eight base cases outcome-eligible within each parent. Strict sensitivity counts invalid completed outcomes as wrong. Pairwise transitions use eligible pairs and can have a different cohort.",
    "Same per-fact generation seeds and fixed settings; 96 exact prompt anchors regenerated. Parent bootstrap stratified by fixed domain (2,000 draws), 12 clusters, exploratory intervals unadjusted for multiplicity. No inference repair or model training."
]

def _anchors(specs):
    assign=s.assignments(specs)
    return [s.make_task(spec,assign[spec["family_id"]],(True,True,neg,neg,order,role))
            for spec in specs for neg,order,role in product((False,True),s.AXES["rule_order"],s.AXES["condition"])]

def stage_gold(base):
    # Independently compute actual first rule truth from the known role and order.
    correct_first=(base["condition"]=="normal") == (base["rule_order"]=="normal_first")
    return {"first_truth":correct_first,"second_truth":not correct_first,
            "applied_rule":"first" if correct_first else "second"}

def variant(base,arm):
    d.require(arm in ARMS,"unknown dissociation arm")
    stage=stage_gold(base)
    context=base["context"]
    if arm=="truth_oracle":
        context+=(" Verified condition evaluations for this case: the first rule's condition is "
                  +str(stage["first_truth"]).lower()+"; the second rule's condition is "
                  +str(stage["second_truth"]).lower()+".")
    elif arm=="branch_oracle":
        context+=" Verified applicable rule for this case: the "+stage["applied_rule"]+" rule."
    gold=dict(base["gold_answers"])
    schema={k:list(RESPONSE_SCHEMA[k]) for k in FIELDS}
    if arm=="baseline":
        prompt=base["prompt"]
    else:
        gold.update(stage)
        schema={k:list(RESPONSE_SCHEMA[k]) for k in (*STAGES,*FIELDS)}
        prompt=context+CHOICE_HEADER+"\n".join(f"{f}: A = {base['options'][f]['A']}; B = {base['options'][f]['B']}" for f in FIELDS)+STAGE_INSTRUCTION
    return {**base,"source":VERSION,"task_id":digest([VERSION,base["task_id"],arm])[:24],
            "salience_task_id":base["task_id"],"arm":arm,"context":context,"prompt":prompt,
            "gold_answers":gold,"response_schema":schema}

def validate(tasks,specs):
    bases=_anchors(specs)
    d.require(len(bases)==96 and len({t["task_id"] for t in bases})==96,"anchor design mismatch")
    expected=[variant(base,arm) for base in bases for arm in ARMS]
    d.require(tasks==expected,"dissociation data differ from frozen generator")
    d.require(len(tasks)==384 and len({t["prompt"] for t in tasks})==384 and len({t["task_id"] for t in tasks})==384,"expected 384 unique prompts")
    for arm,scope,order,role in product(ARMS,("direct","both_negated"),s.AXES["rule_order"],d.CONDITIONS):
        rows=[t for t in tasks if (t["arm"],t["scope"],t["rule_order"],t["condition"])==(arm,scope,order,role)]
        d.require(len(rows)==12 and all(Counter(t["gold_answers"][f] for t in rows)=={"A":6,"B":6} for f in FIELDS),"unbalanced cell")
    for arm in ARMS[1:]:
        rows=[t for t in tasks if t["arm"]==arm]
        d.require(Counter(t["gold_answers"]["applied_rule"] for t in rows)=={"first":48,"second":48},"unbalanced branch answers")
    return {"questions":384,"parent_families":12,"base_presentations":96,"arms":list(ARMS),
            "questions_per_arm":96,"exact_prior_anchors":96,"cells_per_family":32,
            "scope_levels":["direct","both_negated"],"rule_orders":list(s.AXES["rule_order"]),
            "conditions":list(d.CONDITIONS),"source_truth_assignment":s.assignments(specs)}

def build(source_dir,directory):
    source,model,old=s.load(source_dir)
    d.require(source["diagnostic_id"]==SOURCE_ID,"unexpected salience dataset")
    specs=i.families(37);bases=_anchors(specs)
    old_by_id={t["task_id"]:t for t in old}
    d.require(all(old_by_id.get(b["task_id"])==b for b in bases),"source anchors differ")
    tasks=[variant(base,arm) for base in bases for arm in ARMS]
    man={"diagnostic_version":VERSION,"source_diagnostic_id":SOURCE_ID,"families_digest":digest(specs),
         "base_digest":digest(bases),"tasks_digest":digest(tasks),"reward_model_digest":model["digest"],
         "design":validate(tasks,specs),"training_executed":False,"repair_enabled":False}
    man["diagnostic_id"]=digest(man)[:24]
    directory=Path(directory)
    d.require(not directory.exists() or not any(directory.iterdir()),"use new or empty dissociation directory")
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/"dissociation_manifest.json",man);write_json(directory/"reward_model.json",model)
    for name,rows in (("families",specs),("tasks_test",tasks)):
        (directory/(name+".jsonl")).write_text("".join(canonical(t)+"\n" for t in rows),encoding="utf-8")
    return man

def load(directory):
    directory=Path(directory);man=json.loads((directory/"dissociation_manifest.json").read_text(encoding="utf-8"))
    d.require(man["diagnostic_version"]==VERSION and man["source_diagnostic_id"]==SOURCE_ID,"unexpected dataset version/source")
    d.require(digest({k:v for k,v in man.items() if k!="diagnostic_id"})[:24]==man["diagnostic_id"],"manifest digest mismatch")
    model=load_model(directory);specs=read_jsonl(directory/"families.jsonl");tasks=read_jsonl(directory/"tasks_test.jsonl")
    d.require(model["digest"]==man["reward_model_digest"] and digest(specs)==man["families_digest"] and digest(tasks)==man["tasks_digest"],"data or reward digest mismatch")
    d.require(digest(_anchors(specs))==man["base_digest"] and validate(tasks,specs)==man["design"],"design mismatch")
    return man,model,tasks

def run(directory,output,model,**kw):
    return d.run(directory,output,model,loader=load,**kw)

def score(task,text,model):
    """Core score unchanged for baseline; extended fields checked with typed values."""
    if task["arm"]=="baseline":
        return core_score(task,text,model)
    obj,parse=parse_response(text)
    if obj is None:
        return {"status":"abstain_"+parse,"reward":None,"exact_match":None}
    gold=task["gold_answers"];fields={}
    extra=sorted(set(obj)-set(gold))
    for f,expected in gold.items():
        actual=obj.get(f)
        valid=any(type(actual) is type(a) and actual==a for a in task["response_schema"][f])
        status=("missing" if f not in obj else "unrecognized" if not valid else
                "matched" if actual==expected else "conflict")
        fields[f]={"status":status,"given":actual,"expected":expected}
    core_valid=not extra and all(fields[f]["status"] in ("matched","conflict") for f in FIELDS)
    vector=[int(fields[f]["status"]=="matched") for f in FIELDS] if core_valid else None
    return {"status":"scored" if core_valid else "abstain_incomplete_or_invalid",
            "fields":fields,"extra_keys":extra,"vector":vector,
            "reward":round(sum(model["normalized_weights"][f]*v for f,v in zip(FIELDS,vector)),12) if core_valid else None,
            "exact_match":all(vector) if core_valid else None}

def _valid(e,fields):return all(d._eligible(e,f) for f in fields)
def _all_correct(e,fields):return int(all(d._correct(e,f) for f in fields))
def _given(e,f):return d._field(e,f)["given"]
def _metrics(entries,fields):
    complete=[e for e in entries if e["completed"]]
    valid=[e for e in entries if _valid(e,fields)]
    return {"eligible":d._metric([_all_correct(e,fields) for e in valid]),
            "strict_completed":d._metric([_all_correct(e,fields) for e in complete])}

def _stage_summary(entries):
    truth=STAGES[:2];all_stage=(*truth,"applied_rule","outcome")
    joint=[e for e in entries if _valid(e,all_stage)]
    patterns=Counter()
    for e in joint:
        key=f"T{_all_correct(e,truth)}_B{d._correct(e,'applied_rule')}_O{d._correct(e,'outcome')}"
        patterns[key]+=1
    valid_truth=[e for e in entries if _valid(e,truth)]
    consistent_truth=[e for e in valid_truth if _given(e,"first_truth") != _given(e,"second_truth")]
    truth_branch=[e for e in consistent_truth if _valid(e,("applied_rule",))]
    branch_outcome=[e for e in entries if _valid(e,("applied_rule","outcome"))]
    # Determine whether the model's outcome matches its own selected branch,
    # regardless of whether it selected the correct branch.
    def follows_branch(e):
        t=e["task"];given=_given(e,"applied_rule")
        true_branch=t["gold_answers"]["applied_rule"]
        expected=t["gold_answers"]["outcome"] if given==true_branch else d.flip(t["gold_answers"]["outcome"])
        return int(_given(e,"outcome")==expected)
    conditional={}
    for label,fields in (("truth",truth),("branch",("applied_rule",))):
        valid=[e for e in entries if _valid(e,(*fields,"outcome"))]
        conditional[label]={k:d._metric([d._correct(e,"outcome") for e in valid if bool(_all_correct(e,fields))==v])
                            for k,v in (("correct",True),("incorrect",False))}
    return {"fields":{f:_metrics(entries,(f,)) for f in STAGES},
            "truth_pair":_metrics(entries,truth),
            "full_response_exact":_metrics(entries,(*STAGES,*FIELDS)),
            "joint_eligible":len(joint),
            "joint_patterns":{f"T{t}_B{b}_O{o}":patterns[f"T{t}_B{b}_O{o}"] for t,b,o in product((0,1),repeat=3)},
            "truth_pair_complementary":d._metric([_given(e,"first_truth")!=_given(e,"second_truth") for e in valid_truth]),
            "branch_follows_reported_truth":d._metric([_given(e,"applied_rule")==("first" if _given(e,"first_truth") else "second") for e in truth_branch]),
            "outcome_follows_reported_branch":d._metric([follows_branch(e) for e in branch_outcome]),
            "outcome_given":conditional}

def _summary(entries,arm):
    result=d._summary(entries)
    result["core_exact_match"]=result.pop("exact_match")
    result["core_exact_strict_completed"]=result.pop("exact_strict_completed")
    if arm!="baseline":result["stages"]=_stage_summary(entries)
    return result

PAIRS={"probe_minus_baseline":("baseline","probe"),"truth_oracle_minus_probe":("probe","truth_oracle"),
       "branch_oracle_minus_probe":("probe","branch_oracle"),
       "branch_oracle_minus_truth_oracle":("truth_oracle","branch_oracle")}
STRATA=(("overall",{}),("direct",{"scope":"direct"}),("both_negated",{"scope":"both_negated"}),
        ("normal",{"condition":"normal"}),("reversal",{"condition":"reversal"}),
        ("normal_first",{"rule_order":"normal_first"}),("exception_first",{"rule_order":"exception_first"}))
def _paired(groups,strict=False):
    rec=defaultdict(list)
    for rows in groups.values():
        if len(rows)!=32 or not all(e["completed"] and (strict or d._eligible(e,"outcome")) for e in rows):continue
        t=rows[0]["task"]
        for stratum,filters in STRATA:
            subset=[e for e in rows if all(e["task"][k]==v for k,v in filters.items())]
            avg={a:sum(d._correct(e,"outcome") for e in subset if e["task"]["arm"]==a)/sum(e["task"]["arm"]==a for e in subset) for a in ARMS}
            for name,(a,b) in PAIRS.items():rec[f"{stratum}/{name}"].append((t["domain"],t["parent_family_id"],avg[b]-avg[a]))
    return {f"{st}/{p}":d._effect(rec[f"{st}/{p}"],len(groups)) for st,_ in STRATA for p in PAIRS}

def _transitions(by_base):
    res={}
    for st,filters in STRATA:
        for name,(ref,tar) in PAIRS.items():
            pairs=[(v[ref],v[tar]) for v in by_base.values() if all(v[ref]["task"][k]==val for k,val in filters.items())]
            valid=[(a,b) for a,b in pairs if d._eligible(a,"outcome") and d._eligible(b,"outcome")]
            counts=Counter((d._correct(a,"outcome"),d._correct(b,"outcome")) for a,b in valid)
            n=len(valid);res[f"{st}/{name}"]={"planned_pairs":len(pairs),"eligible_pairs":n,
                "both_correct":counts[1,1],"wrong_to_right":counts[0,1],"right_to_wrong":counts[1,0],"both_wrong":counts[0,0],
                "delta":(counts[0,1]-counts[1,0])/n if n else None}
    return res

def analyze(directory,run_dir):
    man,rm,entries,statuses=d.load_entries(directory,run_dir,loader=load,scorer=score)
    groups=defaultdict(list);by_base=defaultdict(dict)
    for e in entries:
        t=e["task"];groups[t["family_id"]].append(e);by_base[t["salience_task_id"]][t["arm"]]=e
    arms={a:_summary([e for e in entries if e["task"]["arm"]==a],a) for a in ARMS}
    cells={f"{a}/{scope}/{order}/{role}":_summary([e for e in entries if (e["task"]["arm"],e["task"]["scope"],e["task"]["rule_order"],e["task"]["condition"])==(a,scope,order,role)],a)
           for a,scope,order,role in product(ARMS,("direct","both_negated"),s.AXES["rule_order"],d.CONDITIONS)}
    by_scope={a:{scope:_summary([e for e in entries if e["task"]["arm"]==a and e["task"]["scope"]==scope],a)
                 for scope in ("direct","both_negated")} for a in ARMS}
    cases={}
    for bid,rows in by_base.items():
        t=rows["baseline"]["task"]
        cases[bid]={"family_id":t["family_id"],"domain":t["domain"],"scope":t["scope"],"rule_order":t["rule_order"],"condition":t["condition"],
             "normal_truth":t["normal_truth"],"current_truth":t["current_truth"],
             "arms":{a:{"completed":e["completed"],"correct":{f:d._correct(e,f) if d._eligible(e,f) else None for f in e["task"]["gold_answers"]}} for a,e in rows.items()}}
    return {"comparison":"v0.5.9 predicate–outcome dissociation","diagnostic_id":man["diagnostic_id"],"run_id":rm["run_id"],
            "model":rm["model"],"source":rm["source"],"settings":rm["settings"],"seed":rm["seed"],
            "planned":len(entries),"completed":sum(e["completed"] for e in entries),"complete":all(e["completed"] for e in entries),
            "attempt_statuses":statuses,"design":man["design"],"arms":arms,"by_scope":by_scope,"cells":cells,
            "contrasts":_paired(groups),"strict_completed_contrasts":_paired(groups,True),
            "transitions":_transitions(by_base),"case_results":cases,"limitations":LIMITATIONS}

def render(r):
    def metric(m):return f"{m['correct']}/{m['n']}"+("" if m["rate"] is None else f" ({m['rate']*100:.1f}%)")
    def pp(v):return "—" if v is None else f"{100*v:+.1f} pp"
    lines=["# SSAOM v0.5.9 — predicate–outcome dissociation","",
           f"**{'COMPLETE' if r['complete'] else 'INCOMPLETE'} — {r['source']}**","",
           f"- Model: {r['model']['name']} / {r['model']['digest']}",
           f"- Completed: {r['completed']}/{r['planned']}; seed {r['seed']}; settings {canonical(r['settings'])}",
           f"- Dataset {r['diagnostic_id']}; run {r['run_id']}","",
           "## Core and stage performance","",
           "| Arm | Completed | Invariant | Cause | Outcome | Strict outcome | Core exact | Truth pair | Applied rule | Six-field exact |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for a,v in r["arms"].items():
        stages=v.get("stages")
        lines.append("| "+" | ".join([a,f"{v['completed']}/{v['planned']}",*(metric(v["fields"][f]["eligible"]) for f in FIELDS),
                metric(v["fields"]["outcome"]["strict_completed"]),metric(v["core_exact_match"]),
                *([metric(stages["truth_pair"]["eligible"]),metric(stages["fields"]["applied_rule"]["eligible"]),metric(stages["full_response_exact"]["eligible"])] if stages else ["—"]*3)])+" |")
    lines+=["","## Outcome by predicate scope","","| Arm | Direct | Both negated |","|---|---:|---:|"]
    for a,scopes in r["by_scope"].items():
        lines.append("| "+" | ".join([a,*(metric(scopes[k]["fields"]["outcome"]["eligible"]) for k in ("direct","both_negated"))])+" |")
    lines+=["","## Joint diagnostic response patterns (eligible)","",
            "T = both predicate truth labels correct; B = applied rule correct; O = outcome correct. These are observable responses, not hidden stages.",
            "| Arm | Joint eligible | T1 B1 O1 | T1 B1 O0 | T1 B0 O1 | T1 B0 O0 | T0 B1 O1 | T0 B1 O0 | T0 B0 O1 | T0 B0 O0 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for a in ARMS[1:]:
        x=r["arms"][a]["stages"]
        lines.append("| "+" | ".join([a,str(x["joint_eligible"]),*(str(x["joint_patterns"][f"T{t}_B{b}_O{o}"]) for t,b,o in product((1,0),repeat=3))])+" |")
    lines+=["","## Consistency of reported answers","",
            "| Arm | Complementary truth pair | Branch follows reported truth | Outcome follows reported branch |",
            "|---|---:|---:|---:|"]
    for a in ARMS[1:]:
        x=r["arms"][a]["stages"]
        lines.append("| "+" | ".join([a,*(metric(x[k]) for k in ("truth_pair_complementary","branch_follows_reported_truth","outcome_follows_reported_branch"))])+" |")
    for title,key in (("Paired eligible-family outcome contrasts","contrasts"),("Strict completed sensitivity","strict_completed_contrasts")):
        lines+=["",f"## {title}","","| Contrast | Matched parents | Effect | Bootstrap 95% |","|---|---:|---:|---:|"]
        for name,v in r[key].items():
            ci=v["cluster_bootstrap95"];lines.append(f"| {name} | {v['matched_blocks']}/{v['planned_blocks']} | {pp(v['effect'])} | "+("—" if ci is None else f"{pp(ci[0])} to {pp(ci[1])}")+" |")
    lines+=["","## Eligible matched transitions","","| Arm contrast | Pairs | Wrong→right | Right→wrong | Both correct | Both wrong |",
            "|---|---:|---:|---:|---:|---:|"]
    for k,v in r["transitions"].items():
        if k.startswith("overall/"):lines.append(f"| {k} | {v['eligible_pairs']}/{v['planned_pairs']} | {v['wrong_to_right']} | {v['right_to_wrong']} | {v['both_correct']} | {v['both_wrong']} |")
    return "\n".join(lines+["","## Limitations",""]+["- "+x for x in r["limitations"]])+"\n"

def report(directory,run_dir,output,json_output=None):
    r=analyze(directory,run_dir);Path(output).write_text(render(r),encoding="utf-8")
    if json_output:write_json(json_output,r)
    return r
