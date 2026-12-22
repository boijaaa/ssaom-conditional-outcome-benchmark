"""Structured reward model for explicit controlled state choices.

A trained pairwise linear layer atop a known-answer verifier, not a neural
natural-language reward model. Unknown/invalid values abstain.
"""
from __future__ import annotations
from collections import Counter
from itertools import combinations
from pathlib import Path
import json
import math
from .collect import canonical,digest,read_jsonl,write_json
from .review import FIELDS,SPLITS

def build_tasks(dataset):
    tasks=[]
    for split in SPLITS:
        for case in read_jsonl(Path(dataset)/f"cases_{split}.jsonl"):
            if case["split"]!=split: raise ValueError("split mismatch")
            gold=case["gold_state"]; options={}; key={}
            for f in FIELDS:
                wrong=next(c["state"][f] for c in case["candidates"] if c["mutated_field"]==f)
                if wrong==gold[f]: raise ValueError("identical alternate")
                # Balance position across the two cases of a family, independent of correctness.
                order=(int(digest([case["family_id"],f])[:8],16)+case["novel"])%2
                correct="A" if order==0 else "B"; other="B" if correct=="A" else "A"
                options[f]={correct:gold[f],other:wrong}; key[f]=correct
            choices="\n".join(f"{f}: A = {options[f]['A']}; B = {options[f]['B']}" for f in FIELDS)
            prompt=case["prompt"]+"\n\nChoose exactly one option for each field based on the current case:\n"+choices+'\nReturn only a JSON object with keys "invariant", "cause", "outcome" and values "A" or "B". No explanation.'
            tasks.append({"task_id":case["case_id"],"family_id":case["family_id"],"domain":case["domain"],"split":split,
                          "novel":case["novel"],"prompt":prompt,"options":options,"gold_answers":key,
                          "source":"synthetic_closed_choice_task"})
    if len({t["task_id"] for t in tasks})!=len(tasks): raise ValueError("duplicate task IDs")
    for attr in ("family_id","domain"):
        seen={}
        for t in tasks:
            if t[attr] in seen and seen[t[attr]]!=t["split"]: raise ValueError(f"split leakage: {attr}")
            seen[t[attr]]=t["split"]
    return tasks

class DuplicateKey(ValueError): pass
def _unique_object(pairs):
    obj={}
    for k,v in pairs:
        if k in obj: raise DuplicateKey("duplicate JSON key")
        obj[k]=v
    return obj

def parse_response(text):
    """Strict JSON; permit a single fenced JSON block, not prose extraction."""
    if not isinstance(text,str): return None,"invalid"
    text=text.strip()
    if text.startswith("```"):
        lines=text.splitlines()
        if len(lines)>=3 and lines[0].lower() in ("```","```json") and lines[-1]=="```":
            text="\n".join(lines[1:-1])
    try: obj=json.loads(text,object_pairs_hook=_unique_object)
    except (ValueError,TypeError): return None,"invalid_json"
    if not isinstance(obj,dict): return None,"invalid_schema"
    return obj,"parsed"

def analyze_answers(task,answers):
    expected=task["gold_answers"]
    if not isinstance(answers,dict): return {"fields":{},"status":"abstain_invalid_schema","vector":None}
    invalid_extra=sorted(set(answers)-set(FIELDS))
    fields={}
    for f in FIELDS:
        actual=answers.get(f)
        if f not in answers: status="missing"
        elif not isinstance(actual,str) or actual not in ("A","B"): status="unrecognized"
        else: status="matched" if actual==expected[f] else "conflict"
        fields[f]={"status":status,"given":actual,"expected":expected[f],"expected_value":task["options"][f][expected[f]]}
    valid=not invalid_extra and all(x["status"] in ("matched","conflict") for x in fields.values())
    vector=[int(fields[f]["status"]=="matched") for f in FIELDS] if valid else None
    return {"fields":fields,"extra_keys":invalid_extra,"status":"scored" if valid else "abstain_incomplete_or_invalid",
            "vector":vector}

def score(task,text,model):
    obj,parse_status=parse_response(text)
    if obj is None: return {"task_id":task["task_id"],"status":"abstain_"+parse_status,"reward":None,"exact_match":None}
    check=analyze_answers(task,obj)
    vector=check["vector"]
    if vector is None: return {"task_id":task["task_id"],**check,"reward":None,"exact_match":None}
    weights=model["normalized_weights"]
    reward=sum(weights[f]*v for f,v in zip(FIELDS,vector))
    return {"task_id":task["task_id"],**check,"reward":round(reward,12),"exact_match":all(vector)}

def _flip(key,fields):
    return {f:("B" if v=="A" else "A") if f in fields else v for f,v in key.items()}

def _fit_weight(count,l2):
    # Each training difference is a unit vector. The 3-coordinate Bradley–Terry
    # likelihood separates, so a stable one-dimensional bisection suffices.
    lo,hi=0.,max(1.,count/l2)
    for _ in range(80):
        mid=(lo+hi)/2
        g=count/(1+math.exp(min(mid,700)))-l2*mid
        if g>0: lo=mid
        else: hi=mid
    return (lo+hi)/2

def train(dataset,directory,l2=1.):
    if not math.isfinite(l2) or l2<=0: raise ValueError("l2 must be finite and positive")
    tasks=build_tasks(dataset)
    train_tasks=[t for t in tasks if t["split"]=="train"]
    if not train_tasks: raise ValueError("no training tasks")
    counts=dict.fromkeys(FIELDS,0)
    for task in train_tasks:
        assert analyze_answers(task,task["gold_answers"])["vector"]==[1,1,1]
        for f in FIELDS:
            wrong=analyze_answers(task,_flip(task["gold_answers"],[f]))["vector"]
            assert wrong is not None and sum(wrong)==2
            counts[f]+=1
    raw={f:_fit_weight(counts[f],l2) for f in FIELDS}
    total=sum(raw.values())
    model={"model_type":"structured_pairwise_reward_v1","training_source":"synthetic_symbolic_single_field_conflicts",
           "features":list(FIELDS),"l2":l2,"raw_weights":raw,"normalized_weights":{f:w/total for f,w in raw.items()},
           "training_pairs":sum(counts.values()),"training_families":len({t["family_id"] for t in train_tasks}),
           "uses_observed_text_preferences":False,"neural_llm_trained":False}
    model["digest"]=digest(model)
    report={"model":model,"splits":{},"limitations":["Ground truth state is supplied to the verifier; this is not free-text semantic evaluation.",
            "Training labels are generated by the same symbolic construction as the verifier; synthetic accuracy is a sanity check, not LLM performance.",
            "Balanced single-field mutation data yields equal weights by construction."]}
    for split in SPLITS:
        ts=[t for t in tasks if t["split"]==split]
        total_pairs=0; good=0; combo_pairs=0; combo_good=0; baseline_good=0
        for task in ts:
            correct=score(task,canonical(task["gold_answers"]),model)["reward"]
            for size in range(1,4):
                for subset in combinations(FIELDS,size):
                    alt=score(task,canonical(_flip(task["gold_answers"],subset)),model)["reward"]
                    combo_pairs+=1; combo_good+=correct>alt
                    if size==1:
                        total_pairs+=1; good+=correct>alt; baseline_good+=sum(analyze_answers(task,task["gold_answers"])["vector"])>sum(analyze_answers(task,_flip(task["gold_answers"],subset))["vector"])
        report["splits"][split]={"tasks":len(ts),"domains":sorted({t["domain"] for t in ts}),
                                  "families":len({t["family_id"] for t in ts}),
                                  "single_mutation_pairs":total_pairs,"reward_correct":good,
                                  "uniform_baseline_correct":baseline_good,
                                  "all_nonempty_mutations":combo_pairs,"all_mutations_correct":combo_good}
    directory=Path(directory)
    if directory.exists() and any(directory.iterdir()): raise ValueError("use a new or empty reward directory")
    directory.mkdir(parents=True,exist_ok=True)
    write_json(directory/"reward_model.json",model)
    write_json(directory/"reward_report.json",report)
    for split in SPLITS:
        (directory/f"tasks_{split}.jsonl").write_text("".join(canonical(t)+"\n" for t in tasks if t["split"]==split),encoding="utf-8")
    return report

def load_model(directory):
    model=json.loads((Path(directory)/"reward_model.json").read_text(encoding="utf-8"))
    stored=model.get("digest")
    if digest({k:v for k,v in model.items() if k!="digest"})!=stored: raise ValueError("reward model digest mismatch")
    if model.get("model_type")!="structured_pairwise_reward_v1": raise ValueError("unknown reward model type")
    weights=model["normalized_weights"]
    if set(weights)!=set(FIELDS) or any(not math.isfinite(v) or v<=0 for v in weights.values()) or abs(sum(weights.values())-1)>1e-8:
        raise ValueError("invalid reward weights")
    return model

def demo(directory,split="test"):
    model=load_model(directory)
    tasks=read_jsonl(Path(directory)/f"tasks_{split}.jsonl")
    if not tasks: raise ValueError("no tasks in split")
    t=tasks[0]; bad=_flip(t["gold_answers"],["outcome"])
    return {"task_id":t["task_id"],"prompt":t["prompt"],"correct_example":t["gold_answers"],
            "correct_score":score(t,canonical(t["gold_answers"]),model),
            "wrong_example":bad,"wrong_score":score(t,canonical(bad),model),
            "missing_example_score":score(t,'{"cause":"A"}',model)}
