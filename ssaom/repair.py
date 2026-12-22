"""Recover truncated jobs without changing the original experimental ledger.

The resulting run mixes generation budgets and is exploratory only.
"""
from __future__ import annotations
from pathlib import Path
import json
import sys
import time
from .collect import read_jsonl, canonical, digest, write_json, append_row, validate_settings
from .ollama import Ollama, OllamaError

def repair(source_dir,output_dir,num_predict=1024,port=11434,timeout=300,client=None,progress=True):
    source=Path(source_dir); output=Path(output_dir)
    if source.resolve()==output.resolve(): raise ValueError("repair requires a separate output directory")
    original=json.loads((source/"run_manifest.json").read_text(encoding="utf-8"))
    if original.get("repair"): raise ValueError("repair from the original non-repaired run, not a repair run")
    if original.get("kind")!="probes": raise ValueError("repair supports probe runs only")
    raw=read_jsonl(source/"observations.jsonl")
    if any(x.get("run_id")!=original["run_id"] for x in raw): raise ValueError("mixed original run IDs")
    completed=[x for x in raw if x.get("status") in ("ok","truncated")]
    if len(completed)!=original["jobs"] or len({x["job_id"] for x in completed})!=len(completed):
        raise ValueError("original run must contain one completed record for each planned job")
    if any(x.get("model_digest")!=original["model"]["digest"] for x in completed):
        raise ValueError("original model digest mismatch")
    bad=[r for r in completed if r["status"]=="truncated"]
    good=[r for r in completed if r["status"]=="ok"]
    if not bad: raise ValueError("source has no truncated observations")
    old_settings=original["generation"]
    if num_predict<=old_settings["num_predict"]: raise ValueError("repair budget must exceed original budget")
    settings={**old_settings,"num_predict":num_predict}; validate_settings(settings)
    client=client or Ollama(port,timeout)
    model=original["model"]["name"]
    current=client.require_model(model)
    if current["digest"]!=original["model"]["digest"]: raise ValueError("local model digest changed since original run")
    manifest={k:v for k,v in original.items() if k!="run_id"}
    manifest["schema_version"]="0.3.1"
    manifest["repair"]={"parent_run_id":original["run_id"],"source_ledger_digest":digest(raw),
                        "original_generation":old_settings,"retry_generation":settings,
                        "retained_ok":len(good),"retry_job_ids":[r["job_id"] for r in bad],
                        "mixed_generation_budgets":True,"exploratory_only":True}
    manifest["run_id"]=digest(manifest)[:24]
    output.mkdir(parents=True,exist_ok=True)
    manifest_path=output/"run_manifest.json"; ledger=output/"observations.jsonl"
    if manifest_path.exists():
        if json.loads(manifest_path.read_text(encoding="utf-8"))!=manifest:
            raise ValueError("repair manifest mismatch; use a new directory")
    else:
        if list(output.iterdir()): raise ValueError("new repair output directory must be empty")
        # Source is copied for audit, never rewritten.
        write_json(output/"source_run_manifest.json",original)
        (output/"source_observations.jsonl").write_text("".join(canonical(x)+"\n" for x in raw),encoding="utf-8")
        write_json(manifest_path,manifest)
    rows=read_jsonl(ledger) if ledger.exists() else []
    all_ids={r["job_id"] for r in completed}; done={}
    for row in rows:
        if row.get("run_id")!=manifest["run_id"] or row.get("job_id") not in all_ids:
            raise ValueError("mixed repair ledger")
        if row.get("status") in ("ok","truncated"):
            if row["job_id"] in done: raise ValueError("duplicate completed repair record")
            done[row["job_id"]]=row
    # Retained records can be idempotently restored after a partial write.
    for row in good:
        if row["job_id"] not in done:
            saved={**row,"run_id":manifest["run_id"],"original_run_id":original["run_id"],
                   "generation":old_settings,"repair_status":"retained"}
            append_row(ledger,saved); done[row["job_id"]]=saved
    retries=0; failures=0
    for row in bad:
        job=row["job_id"]
        if job in done: continue
        if progress: print(f"Retry {job}: num_predict={num_predict} (same prompt/seed/model)",file=sys.stderr,flush=True)
        start=time.monotonic()
        # Carry only experimental metadata; never carry old result/status.
        base={k:v for k,v in row.items() if k not in ("run_id","status","text","done_reason","metadata","elapsed_seconds","error","generation","repair_status")}
        base.update({"run_id":manifest["run_id"],"original_run_id":original["run_id"],
                     "generation":settings,"repair_status":"retried","previous_done_reason":row.get("done_reason")})
        try:
            result=client.generate(model,row["prompt"],settings,row["seed"])
            if not result["response_text"].strip(): raise OllamaError("empty public response")
            reason=result.get("done_reason")
            status="ok" if reason=="stop" else "truncated" if reason=="length" else "unknown_stop"
            new={**base,"status":status,"text":result["response_text"],"done_reason":reason,
                 "metadata":result.get("metadata",{}),"elapsed_seconds":round(time.monotonic()-start,3)}
        except OllamaError as exc:
            new={**base,"status":"error","error":str(exc),"elapsed_seconds":round(time.monotonic()-start,3)}
            append_row(ledger,new); failures+=1
            if progress: print(f"Stopped: {exc}",file=sys.stderr,flush=True)
            break
        append_row(ledger,new); retries+=1
        if status in ("ok","truncated"): done[job]=new
        else: failures+=1; break
        if progress: print(f"  {status}: {new['elapsed_seconds']} s",file=sys.stderr,flush=True)
    return {"run_id":manifest["run_id"],"parent_run_id":original["run_id"],"retained":len(good),
            "retry_jobs":len(bad),"new_retries":retries,"completed":len(done),
            "accepted_complete":sum(r["status"]=="ok" for r in done.values()),
            "remaining":original["jobs"]-len(done),"failed_this_call":failures,
            "mixed_generation_budgets":True,"exploratory_only":True,"output_dir":str(output)}
