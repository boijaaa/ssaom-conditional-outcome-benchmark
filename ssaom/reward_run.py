"""Local-model reward check on closed-choice tasks, with resumable ledger."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import json
import time
import sys
import random
import os
from .collect import read_jsonl,write_json,append_row,digest,canonical
from .reward import load_model,score
from .ollama import Ollama,OllamaError

def select_tasks(tasks,families,seed):
    fam=sorted({t["family_id"] for t in tasks}); rng=random.Random(seed); rng.shuffle(fam)
    if families>len(fam): raise ValueError("not enough families")
    selected=[t for t in tasks if t["family_id"] in fam[:families]]
    rng.shuffle(selected)
    return selected

def atomic_append(path,row):
    """Full atomic checkpoint; old ledger survives interruption during write."""
    path=Path(path); tmp=path.with_name(path.name+".pending")
    old=path.read_bytes() if path.exists() else b""
    with tmp.open("wb") as f:
        f.write(old); f.write((canonical(row)+"\n").encode("utf-8")); f.flush(); os.fsync(f.fileno())
    os.replace(tmp,path)

def run(directory,output,model,split="test",families=1,seed=17,port=11434,timeout=300,max_new=0,num_predict=128,think="default",dry_run=False,client=None,progress=True):
    if split not in ("train","validation","test") or families<1 or max_new<0 or num_predict<1 or think not in ("default","off"):
        raise ValueError("invalid benchmark settings")
    for name in ("dissociation","salience","interaction"):
        if (Path(directory)/(name+"_manifest.json")).exists():
            raise ValueError("use "+name+"-run for this matched benchmark")
    if (Path(directory)/"generalization_manifest.json").exists():
        raise ValueError("use generalization-run for v0.5.6 independent domains")
    if (Path(directory)/"syntax_manifest.json").exists():
        raise ValueError("use syntax-run for v0.5.5 conditional syntax ablation")
    if (Path(directory)/"markers_manifest.json").exists():
        raise ValueError("use marker-run for v0.5.4 individual marker ablation")
    if (Path(directory)/"framing_manifest.json").exists():
        raise ValueError("use framing-run for v0.5.3 neutral framing")
    if (Path(directory)/"diagnostic_manifest.json").exists():
        raise ValueError("use diagnostic-run for the matched v0.5.2 design")
    reward_model=load_model(directory)
    tasks=read_jsonl(Path(directory)/f"tasks_{split}.jsonl")
    if any(t["split"]!=split for t in tasks) or len({t["task_id"] for t in tasks})!=len(tasks): raise ValueError("invalid task split or IDs")
    baseline=None
    if (Path(directory)/"baseline_manifest.json").exists():
        from .baseline import load_baseline
        baseline,reward_model,tasks=load_baseline(directory)
        if split!="test" or families!=50 or model!=baseline["target_model"]:
            raise ValueError("100-question baseline requires --split test --families 50 --model ministral-3:8b")
    selected=select_tasks(tasks,families,seed)
    settings={"temperature":0.0,"num_predict":num_predict,"num_ctx":4096,"think":think}
    plan={"reward_model_digest":reward_model["digest"],"split":split,"families":families,"model_name":model,
          "settings":settings,"seed":seed,"tasks":len(selected),"task_digest":digest(selected)}
    if baseline: plan["baseline_id"]=baseline["baseline_id"]
    if dry_run: return {**plan,"dry_run":True}
    client=client or Ollama(port,timeout)
    info=client.require_model(model); manifest={**plan,"model":info,"source":"local_ollama_closed_choice_public_response"}
    manifest["run_id"]=digest(manifest)[:24]
    output=Path(output); output.mkdir(parents=True,exist_ok=True)
    mp=output/"run_manifest.json"; ledger=output/"reward_observations.jsonl"
    if mp.exists():
        if json.loads(mp.read_text(encoding="utf-8"))!=manifest: raise ValueError("reward run manifest mismatch")
    else:
        if any(output.iterdir()): raise ValueError("use a new or empty reward run directory")
        write_json(mp,manifest)
    rows=read_jsonl(ledger) if ledger.exists() else []; done={}
    for r in rows:
        if r.get("run_id")!=manifest["run_id"] or r["task_id"] not in {t["task_id"] for t in selected}: raise ValueError("mixed reward run")
        if r["status"] in ("ok","truncated"):
            if r["task_id"] in done: raise ValueError("duplicate reward response")
            done[r["task_id"]]=r
    save_row=atomic_append if baseline else append_row
    pending=[t for t in selected if t["task_id"] not in done]
    if max_new: pending=pending[:max_new]
    fail=0; new=0
    for t in pending:
        base={"run_id":manifest["run_id"],"task_id":t["task_id"],"family_id":t["family_id"],"domain":t["domain"],"split":t["split"],"novel":t["novel"]}
        if progress: print(f"[{len(done)+1}/{len(selected)}] {t['task_id']} {t['domain']}",file=sys.stderr,flush=True)
        start=time.monotonic()
        try:
            generated=client.generate(model,t["prompt"],settings,int(digest([seed,t["task_id"]])[:8],16)%2147483647)
            text=generated["response_text"]
            if not text.strip(): raise OllamaError("empty public response")
            reason=generated.get("done_reason")
            status="ok" if reason=="stop" else "truncated" if reason=="length" else "unknown_stop"
            result=score(t,text,reward_model) if status=="ok" else {"status":"abstain_incomplete_generation","reward":None,"exact_match":None}
            row={**base,"status":status,"text":text,"done_reason":reason,"score":result,"elapsed_seconds":round(time.monotonic()-start,3)}
        except OllamaError as exc:
            save_row(ledger,{**base,"status":"error","error":str(exc)})
            fail+=1; break
        save_row(ledger,row);new+=1
        if status in ("ok","truncated"): done[t["task_id"]]=row
        else: fail+=1; break
    scored=[r for r in done.values() if r["score"]["reward"] is not None]
    mean=sum(r["score"]["reward"] for r in scored)/len(scored) if scored else None
    report={"run_id":manifest["run_id"],"scheduled":len(selected),"completed":len(done),"new_responses":new,"remaining":len(selected)-len(done),
            "failed_this_call":fail,"scored":len(scored),"abstained":len(done)-len(scored),
            "exact_matches":sum(r["score"]["exact_match"] is True for r in scored),
            "mean_reward_when_scored":mean,"split":split,"source":"actual_public_responses","training_executed":False}
    if baseline: report.update({"baseline_id":baseline["baseline_id"],"repair_enabled":False})
    write_json(output/"report.json",report)
    return report
