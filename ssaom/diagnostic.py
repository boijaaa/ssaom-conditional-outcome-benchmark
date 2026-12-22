"""Matched factorial diagnosis of the frozen v0.5.1 benchmark.

No learning, prompt repair, or hidden traces. The baseline is not modified.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import json
import random
import re
import sys
import time

from .baseline import load_baseline, validate_tasks, render_prompt, wilson, _percentile
from .collect import canonical, digest, read_jsonl, write_json
from .ollama import Ollama, OllamaError
from .reward import load_model, score
from .reward_run import atomic_append
from .review import FIELDS

VERSION = "order-position-v0.5.2"
ORDERS = ("normal_first", "reversal_first")
POSITIONS = ("original", "swapped")
CELLS = tuple(product(ORDERS, POSITIONS))
CONDITIONS = ("normal", "reversal")
RULES = re.compile(r"(Normally, [^.]+\.)( )(If instead [^.]+\.)(?= In this case, )")

def require(ok, message):
    if not ok:
        raise ValueError(message)

def flip(label):
    return {"A":"B", "B":"A"}[label]

def swap_rules(context):
    matches = list(RULES.finditer(context))
    require(len(matches) == 1, "expected exactly one normal/reversal rule pair before current case")
    m = matches[0]
    return context[:m.start()] + m[3] + m[2] + m[1] + context[m.end():]

def variant(base, order, position):
    require((order, position) in CELLS, "invalid diagnostic factor")
    context = base["context"] if order == ORDERS[0] else swap_rules(base["context"])
    labels = ("A", "B")
    opts = {f:{k:base["options"][f][flip(k) if position == "swapped" else k] for k in labels}
            for f in FIELDS}
    keys = {f:flip(base["gold_answers"][f]) if position == "swapped" else base["gold_answers"][f]
            for f in FIELDS}
    return {**base, "task_id":digest([VERSION, base["task_id"], order, position])[:24],
            "source":VERSION, "baseline_task_id":base["task_id"], "rule_order":order,
            "option_position":position, "context":context, "options":opts,
            "gold_answers":keys, "prompt":render_prompt(context, opts)}

def validate(tasks):
    require(len(tasks) == 400 and len({t["task_id"] for t in tasks}) == 400, "expected 400 unique tasks")
    require(len({t["prompt"] for t in tasks}) == 400, "duplicate prompts")
    by_base = defaultdict(list)
    for t in tasks:
        by_base[t["baseline_task_id"]].append(t)
    require(len(by_base) == 100, "expected 100 baseline cases")
    originals = []
    for bid, group in by_base.items():
        require(len(group)==4 and {(t["rule_order"],t["option_position"]) for t in group}==set(CELLS), "incomplete factorial block")
        orig = next(t for t in group if (t["rule_order"],t["option_position"])==CELLS[0])
        base = {k:v for k,v in orig.items() if k not in ("baseline_task_id","rule_order","option_position")}
        base.update(task_id=bid,source="baseline-100-v0.5.1")
        for t in group:
            require(t==variant(base,t["rule_order"],t["option_position"]), "unexpected mutation outside the two factors")
        originals.append(base)
    stats = validate_tasks(originals)
    cells = {}
    for condition,order,pos in product(CONDITIONS,ORDERS,POSITIONS):
        rows=[t for t in tasks if (t["condition"],t["rule_order"],t["option_position"])==(condition,order,pos)]
        require(len(rows)==50, "unbalanced factorial cell")
        balance={f:dict(Counter(t["gold_answers"][f] for t in rows)) for f in FIELDS}
        require(all(b=={"A":25,"B":25} for b in balance.values()), "unbalanced labels")
        cells[f"{condition}/{order}/{pos}"]={"questions":50,"gold_positions":balance,
                                             "domains":dict(Counter(t["domain"] for t in rows))}
    return originals, {"questions":400,"baseline_cases":100,"matched_families":50,
                       "parent_families":20,"cells":cells,"baseline_design":stats}

def build(source_dir, directory):
    baseline, model, bases = load_baseline(source_dir)
    tasks = [variant(b,o,p) for b in bases for o,p in CELLS]
    reconstructed, design = validate(tasks)
    require(reconstructed == bases, "baseline reconstruction mismatch")
    m = {"diagnostic_version":VERSION,"baseline_id":baseline["baseline_id"],
         "baseline_tasks_digest":baseline["tasks_digest"],"reward_model_digest":model["digest"],
         "tasks_digest":digest(tasks),"design":design,
         "training_executed":False,"repair_enabled":False,
         "manipulation":"Swap only the two complete rule sentences or all three A/B option pairs; preserve current clause and semantic answers.",
         "limitation":"Reordering original sentences also changes their discourse context (including If instead); not a pure token-distance intervention."}
    m["diagnostic_id"]=digest(m)[:24]
    directory=Path(directory)
    if directory.exists() and any(directory.iterdir()):
        raise ValueError("use a new or empty diagnostic directory")
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/"diagnostic_manifest.json",m)
    write_json(directory/"reward_model.json",model)
    (directory/"tasks_test.jsonl").write_text("".join(canonical(t)+"\n" for t in tasks),encoding="utf-8")
    return m

def load(directory):
    directory=Path(directory)
    m=json.loads((directory/"diagnostic_manifest.json").read_text(encoding="utf-8"))
    require(m["diagnostic_version"]==VERSION,"unknown diagnostic version")
    require(digest({k:v for k,v in m.items() if k!="diagnostic_id"})[:24]==m["diagnostic_id"],"manifest digest mismatch")
    model=load_model(directory)
    tasks=read_jsonl(directory/"tasks_test.jsonl")
    require(model["digest"]==m["reward_model_digest"] and digest(tasks)==m["tasks_digest"],"data or reward digest mismatch")
    bases,design=validate(tasks)
    require(design==m["design"] and digest(bases)==m["baseline_tasks_digest"],"baseline or design mismatch")
    return m,model,tasks

def schedule(tasks,seed):
    # Randomize across all cells; use same per-case generation seed for each of its four variants.
    selected=list(tasks)
    rng=random.Random(seed)
    if selected and selected[0].get("source")=="marker-ablation-v0.5.4":
        # A complete fixed-presentation cohort first, then the counterbalanced extension.
        pilot=[t for t in selected if t["pilot"]]
        rest=[t for t in selected if not t["pilot"]]
        rng.shuffle(pilot);rng.shuffle(rest)
        return pilot+rest
    rng.shuffle(selected)
    return selected

def generation_seed(task,seed):
    return int(digest([seed,task["baseline_task_id"]])[:8],16)%2147483647

def plan(m,tasks,model,seed,num_predict,think):
    require(isinstance(seed,int) and num_predict>0 and think in ("default","off"),"invalid generation settings")
    result={"diagnostic_id":m["diagnostic_id"],"reward_model_digest":m["reward_model_digest"],
            "model_name":model,"seed":seed,"tasks":len(tasks),"schedule_digest":digest(schedule(tasks,seed)),
            "settings":{"temperature":0.0,"num_ctx":4096,"num_predict":num_predict,"think":think},
            "generation_seed_policy":"same baseline-task seed within all four variants",
            "training_executed":False,"repair_enabled":False}
    if m["diagnostic_version"]=="predicate-outcome-dissociation-v0.5.9":result["generation_seed_policy"]="same frozen v0.5.7 fact-case seed across all arms and presentations"
    if m["diagnostic_version"]=="branch-salience-v0.5.8":result["generation_seed_policy"]="same baseline-task seed across all 20 presentation variants; v0.5.7 fact-case seeds retained"
    if m["diagnostic_version"]=="semantic-syntax-interaction-v0.5.7":result["generation_seed_policy"]="same baseline-task seed across all 16 presentation variants"
    if m["diagnostic_version"]=="marker-ablation-v0.5.4":
        result.update(generation_seed_policy="same baseline-task seed across all marker/order/position variants",
                      pilot_tasks=sum(t["pilot"] for t in tasks),schedule_policy="shuffle fixed original presentation cohort first, then remaining presentations")
    return result

def read_ledger(path,manifest,tasks):
    ids={t["task_id"]:t for t in tasks}
    done={}; counts=Counter()
    for row in read_jsonl(path) if path.exists() else []:
        tid=row["task_id"]; status=row["status"]
        require(row["run_id"]==manifest["run_id"] and tid in ids,"mixed diagnostic ledger")
        require(tid not in done,"observation after terminal response")
        require(status in ("ok","truncated","unknown_stop","error"),"invalid attempt status")
        counts[status]+=1
        if status!="error":
            require(isinstance(row.get("text"),str) and row["text"].strip(),"missing public response")
            reason=row.get("done_reason")
            expected="ok" if reason=="stop" else "truncated" if reason=="length" else "unknown_stop"
            require(status==expected,"stop reason mismatch")
        if status in ("ok","truncated"):
            done[tid]=row
    return done,dict(counts)

def run(directory,output,model,seed=17,port=11434,timeout=300,max_new=0,num_predict=128,think="default",dry_run=False,client=None,progress=True,*,loader=load,max_total=None):
    require(max_new>=0,"max_new must be nonnegative")
    m,_,tasks=loader(directory)
    p=plan(m,tasks,model,seed,num_predict,think)
    if dry_run:
        return {**p,"dry_run":True}
    injected=client is not None
    client=client or Ollama(port,timeout)
    info=client.require_model(model)
    require(info["name"]==model and bool(info["digest"]),"model identity mismatch")
    manifest={**p,"model":info,"source":"injected_test_client" if injected else "local_ollama_public_response"}
    manifest["run_id"]=digest(manifest)[:24]
    out=Path(output);out.mkdir(parents=True,exist_ok=True)
    mp=out/"run_manifest.json";ledger=out/"diagnostic_observations.jsonl"
    if mp.exists():
        require(json.loads(mp.read_text(encoding="utf-8"))==manifest,"run manifest mismatch (model/settings/data changed)")
    else:
        require(not any(out.iterdir()),"use a new or empty diagnostic run directory")
        write_json(mp,manifest)
    done,_=read_ledger(ledger,manifest,tasks)
    scheduled=schedule(tasks,seed)
    scope_tasks=scheduled if max_total is None else scheduled[:max_total]
    pending=[t for t in scope_tasks if t["task_id"] not in done]
    new=fail=0
    for t in pending[:max_new or len(pending)]:
        row={"run_id":manifest["run_id"],"task_id":t["task_id"]}
        if progress:
            print(f"[{len(done)+1}/{len(tasks)}] {t['task_id']} {t['condition']} {t['rule_order']} {t['option_position']}" + (f" marker={t['marker_cell']}" if "marker_cell" in t else (f" syntax={t['syntax_cell']}" if "syntax_cell" in t else "")),file=sys.stderr,flush=True)
        start=time.monotonic()
        try:
            gen=client.generate(model,t["prompt"],p["settings"],generation_seed(t,seed))
            text=gen["response_text"]
            if not isinstance(text,str) or not text.strip():
                raise OllamaError("empty public response")
            reason=gen.get("done_reason")
            status="ok" if reason=="stop" else "truncated" if reason=="length" else "unknown_stop"
            row.update(status=status,text=text,done_reason=reason,elapsed_seconds=round(time.monotonic()-start,3))
        except OllamaError as exc:
            row.update(status="error",error=str(exc))
        atomic_append(ledger,row)
        if row["status"] in ("ok","truncated"):
            done[t["task_id"]]=row;new+=1
        else:
            fail+=1;break
    result={"run_id":manifest["run_id"],"source":manifest["source"],"scheduled":len(tasks),
            "completed":len(done),"new_responses":new,"remaining":len(tasks)-len(done),"failed_this_call":fail}
    if max_total is not None:
        result.update(scope_scheduled=len(scope_tasks),scope_completed=sum(t["task_id"] in done for t in scope_tasks))
        result["scope_remaining"]=result["scope_scheduled"]-result["scope_completed"]
    return result

def _metric(values):
    n=len(values);k=sum(values)
    return {"correct":k,"n":n,"rate":k/n if n else None,"wilson95":wilson(k,n)}

def _field(e,f):
    return e["score"].get("fields",{}).get(f,{}) if not e["score"].get("extra_keys") else {}

def _eligible(e,f):
    return _field(e,f).get("status") in ("matched","conflict")

def _correct(e,f):
    return int(_field(e,f).get("status")=="matched")

def _summary(entries):
    complete=[e for e in entries if e["completed"]]
    scored=[e for e in entries if e["score"].get("status")=="scored"]
    outcomes=[e for e in entries if _eligible(e,"outcome")]
    fields={}
    for f in FIELDS:
        valid=[e for e in entries if _eligible(e,f)]
        fields[f]={"eligible":_metric([_correct(e,f) for e in valid]),
                   "strict_completed":_metric([_correct(e,f) for e in complete]),
                   "selected_A":_metric([_field(e,f)["given"]=="A" for e in valid]),
                   "by_gold":{k:_metric([_correct(e,f) for e in valid if e["task"]["gold_answers"][f]==k])
                              for k in ("A","B")}}
    def chose_reversal(e):
        return bool(_correct(e,"outcome")) == (e["task"]["condition"]=="reversal")
    normal=[e for e in outcomes if e["task"]["condition"]=="normal"]
    return {"planned":len(entries),"completed":len(complete),"scored":len(scored),
            "pending":len(entries)-len(complete),"abstained":len(complete)-len(scored),
            "fields":fields,
            "exact_match":_metric([e["score"]["exact_match"] for e in scored]),
            "exact_strict_completed":_metric([e["score"].get("exact_match") is True for e in complete]),
            "mean_reward":sum(e["score"]["reward"] for e in scored)/len(scored) if scored else None,
            "selected_reversal":_metric([chose_reversal(e) for e in outcomes]),
            "selected_last_rule":_metric([chose_reversal(e)==(e["task"]["rule_order"]=="normal_first") for e in outcomes]),
            "conditional_reopening":_metric([not _correct(e,"outcome") for e in normal])}

def _paired_ci(records,seed=17,replicates=2000):
    """Paired effects: resample parent families within domain; keep whole blocks."""
    by_domain=defaultdict(lambda:defaultdict(list))
    for domain,parent,value in records:
        by_domain[domain][parent].append(value)
    if len({(d,p) for d,p,_ in records})<2:
        return None
    blocks={d:[(sum(v),len(v)) for _,v in sorted(g.items())] for d,g in by_domain.items()}
    rng=random.Random(seed);samples=[]
    for _ in range(replicates):
        total=n=0
        for _,group in sorted(blocks.items()):
            for _ in group:
                s,k=rng.choice(group);total+=s;n+=k
        samples.append(total/n)
    return [_percentile(samples,.025),_percentile(samples,.975)]

def _effect(records,planned):
    n=len(records)
    return {"matched_blocks":n,"planned_blocks":planned,
            "parent_families":len({(d,p) for d,p,_ in records}),
            "effect":sum(v for _,_,v in records)/n if n else None,
            "cluster_bootstrap95":_paired_ci(records)}

def _contrasts(entries):
    groups=defaultdict(dict)
    for e in entries:
        t=e["task"]
        groups[t["family_id"]][(t["condition"],t["rule_order"],t["option_position"])]=e
    # Only complete, outcome-eligible eight-cell family blocks contribute to any
    # contrast. All contrasts share a fixed cohort to avoid differential attrition.
    effects=defaultdict(list)
    for group in groups.values():
        if len(group)!=8 or not all(_eligible(e,"outcome") for e in group.values()):
            continue
        t=next(iter(group.values()))["task"]
        def acc(c,o,p):return _correct(group[(c,ORDERS[o],POSITIONS[p])],"outcome")
        stats={}
        for c in CONDITIONS:
            a,b,d,e=acc(c,0,0),acc(c,0,1),acc(c,1,0),acc(c,1,1)
            stats[c]={"order":((d+e)-(a+b))/2,"position":((b+e)-(a+d))/2,
                      "order_x_position":(e-d)-(b-a),"accuracy":(a+b+d+e)/4}
            for name,value in stats[c].items():
                effects[f"{c}/{name}"].append((t["domain"],t["parent_family_id"],value))
            # semantic consistency across position and rule order; correct/incorrect
            # encodes semantic branch selection because the outcome alternatives are binary.
            effects[f"{c}/position_semantic_consistency"].append((t["domain"],t["parent_family_id"],((a==b)+(d==e))/2))
            effects[f"{c}/order_semantic_consistency"].append((t["domain"],t["parent_family_id"],((a==d)+(b==e))/2))
        for name in ("order","position","order_x_position"):
            effects[f"overall/{name}"].append((t["domain"],t["parent_family_id"],(stats["normal"][name]+stats["reversal"][name])/2))
            effects[f"condition_x_{name}"].append((t["domain"],t["parent_family_id"],stats["reversal"][name]-stats["normal"][name]))
        effects["condition_gap_reversal_minus_normal"].append((t["domain"],t["parent_family_id"],stats["reversal"]["accuracy"]-stats["normal"]["accuracy"]))
        for oi,pi in product(range(2),repeat=2):
            effects[f"condition_gap/{ORDERS[oi]}/{POSITIONS[pi]}"].append((t["domain"],t["parent_family_id"],acc("reversal",oi,pi)-acc("normal",oi,pi)))
    names=[f"{c}/{k}" for c in CONDITIONS for k in ("order","position","order_x_position","accuracy","position_semantic_consistency","order_semantic_consistency")]
    names += [f"overall/{k}" for k in ("order","position","order_x_position")]
    names += [f"condition_x_{k}" for k in ("order","position","order_x_position")]
    names += ["condition_gap_reversal_minus_normal"] + [f"condition_gap/{o}/{p}" for o,p in CELLS]
    return {k:_effect(effects[k],len(groups)) for k in names}

def load_entries(directory,run_dir,*,loader=load,scorer=score):
    m,model,tasks=loader(directory)
    run_dir=Path(run_dir)
    man=json.loads((run_dir/"run_manifest.json").read_text(encoding="utf-8"))
    require(digest({k:v for k,v in man.items() if k!="run_id"})[:24]==man["run_id"],"run manifest digest mismatch")
    expected=plan(m,tasks,man["model_name"],man["seed"],man["settings"]["num_predict"],man["settings"]["think"])
    require(all(man.get(k)==v for k,v in expected.items()),"run plan mismatch")
    require(man["model"]["name"]==man["model_name"] and bool(man["model"]["digest"]),"invalid model identity")
    require(man["source"] in ("local_ollama_public_response","injected_test_client"),"unknown run provenance")
    done,statuses=read_ledger(run_dir/"diagnostic_observations.jsonl",man,tasks)
    entries=[]
    for t in tasks:
        r=done.get(t["task_id"])
        s=scorer(t,r["text"],model) if r and r["status"]=="ok" else {}
        entries.append({"task":t,"completed":r is not None,"score":s})
    return m,man,entries,statuses

def analyze(directory,run_dir,*,loader=load):
    m,man,entries,statuses=load_entries(directory,run_dir,loader=loader)
    cells={}
    for c,o,p in product(CONDITIONS,ORDERS,POSITIONS):
        cells[f"{c}/{o}/{p}"]=_summary([e for e in entries if (e["task"]["condition"],e["task"]["rule_order"],e["task"]["option_position"])==(c,o,p)])
    return {"diagnostic_id":m["diagnostic_id"],"run_id":man["run_id"],"model":man["model"],
            "source":man["source"],"settings":man["settings"],"complete":all(e["completed"] for e in entries),
            "attempt_statuses":statuses,"overall":_summary(entries),"cells":cells,
            "contrasts":_contrasts(entries),
            "limitations":["All 400 prompts derive from 100 baseline cases and 20 parent families; not 400 independent reasoning structures.",
             "Contrasts are on outcome accuracy, restricted to families with all eight outcome choices valid; inspect missingness and abstentions.",
             "Bootstrap: 2,000 parent-family resamples stratified by domain, preserving pairing; percentile intervals are exploratory, not multiplicity-adjusted.",
             "Cell Wilson intervals are descriptive per-prompt intervals, not dependence-adjusted.",
             "Rule swaps preserve exact sentences including Normally and If instead, but alter discourse context: not a pure recency manipulation.",
             "All three field option pairs are jointly swapped; direct outcome position versus cross-field effects are not separately identified.",
             "Conditional Reopening is a binary normal-condition error proxy. No conclusion about internal cognition or novelty follows."]}

def render(result):
    def pct(x):return "—" if x is None else f"{x*100:.1f}%"
    def fmt(m):return f"{m['correct']}/{m['n']} ({pct(m['rate'])})"
    def pp(x):return "—" if x is None else f"{x*100:+.1f} pp"
    def ci(x):return "—" if x is None else f"{pp(x[0])} to {pp(x[1])}"
    r=result["overall"]
    lines=["# SSAOM v0.5.2 — order × option position diagnosis","",
           f"**{'COMPLETE' if result['complete'] else 'INCOMPLETE'} — {result['source']}**","",
           f"- Diagnostic: `{result['diagnostic_id']}`",f"- Run: `{result['run_id']}`",
           f"- Model: `{result['model']['name']}` / `{result['model']['digest']}`",
           f"- Settings: `{canonical(result['settings'])}`",
           f"- Planned {r['planned']}; completed {r['completed']}; scored {r['scored']}; pending {r['pending']}; abstained {r['abstained']}",
           f"- Exact match (scored): {fmt(r['exact_match'])}; mean reward: {r['mean_reward']}",
           "", "## Condition × order × position","",
           "| Condition / order / position | Completed | Invariant | Cause | Outcome | Outcome strict | Chose A (outcome) | Chose reversal | Chose last rule | CR proxy |",
           "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|"]
    for key,s in result["cells"].items():
        fields=s["fields"]
        lines.append("| "+" | ".join([key,f"{s['completed']}/{s['planned']}",*(fmt(fields[f]["eligible"]) for f in FIELDS),
                     fmt(fields["outcome"]["strict_completed"]),fmt(fields["outcome"]["selected_A"]),
                     fmt(s["selected_reversal"]),fmt(s["selected_last_rule"]),fmt(s["conditional_reopening"])])+" |")
    lines += ["","## Matched outcome contrasts","",
              "Order = reversal-first minus normal-first; position = swapped minus original; interaction = difference of position effects across orders. Condition interaction = reversal minus normal. Consistency and accuracy are proportions; all other effects are signed percentage-point differences.",
              "", "| Contrast | Matched eight-cell families | Parent families | Estimate | Parent bootstrap 95% |","|---|---:|---:|---:|---:|"]
    for key,s in result["contrasts"].items():
        is_rate=key.endswith(("/accuracy","_consistency"))
        estimate=pct(s["effect"]) if is_rate else pp(s["effect"])
        interval=s["cluster_bootstrap95"]
        rendered_ci=("—" if interval is None else f"{pct(interval[0])} to {pct(interval[1])}") if is_rate else ci(interval)
        lines.append(f"| {key} | {s['matched_blocks']}/{s['planned_blocks']} | {s['parent_families']} | {estimate} | {rendered_ci} |")
    lines += ["","## Limitations",""]+["- "+s for s in result["limitations"]]
    return "\n".join(lines)+"\n"

def report(directory,run_dir,output,json_output=None):
    r=analyze(directory,run_dir)
    Path(output).write_text(render(r),encoding="utf-8")
    if json_output:
        write_json(json_output,r)
    return r
