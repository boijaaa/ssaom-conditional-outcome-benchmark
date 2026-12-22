"""Reproducible experiment scheduling, checkpointing and observed-text export."""
from __future__ import annotations
from collections import Counter, defaultdict
from pathlib import Path
import hashlib
import json
import math
import os
import random
import sys
import time
from .core import analyze
from .ollama import Ollama, OllamaError

def read_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]
def canonical(obj):
    return json.dumps(obj,ensure_ascii=False,sort_keys=True,separators=(",",":"))
def digest(obj):
    return hashlib.sha256(canonical(obj).encode()).hexdigest()
def write_json(path,obj):
    path=Path(path); temp=path.with_suffix(path.suffix+".tmp")
    temp.write_text(json.dumps(obj,ensure_ascii=False,indent=2,allow_nan=False)+"\n",encoding="utf-8")
    temp.replace(path)
def append_row(path,row):
    with Path(path).open("a",encoding="utf-8") as f:
        f.write(canonical(row)+"\n"); f.flush(); os.fsync(f.fileno())

def schedule(dataset,split,kind="probes",families=1,repeats=1,seed=17):
    if split not in ("train","validation","test"): raise ValueError("invalid split")
    if kind not in ("probes","cases"): raise ValueError("invalid kind")
    if families<1 or repeats<1: raise ValueError("families and repeats must be positive")
    source=read_jsonl(Path(dataset)/f"{kind}_{split}.jsonl")
    by_family=defaultdict(list)
    source_ids=set(); key="probe_id" if kind=="probes" else "case_id"
    for row in source:
        if row["split"]!=split: raise ValueError("source split label mismatch")
        if row[key] in source_ids: raise ValueError("duplicate source ID")
        source_ids.add(row[key])
        by_family[row["family_id"]].append(row)
    choices=sorted(by_family)
    rng=random.Random(seed); rng.shuffle(choices)
    if families>len(choices): raise ValueError(f"only {len(choices)} families available in {split}")
    chosen=choices[:families]; jobs=[]
    for f in chosen:
        group=by_family[f]
        if kind=="probes":
            cells=[tuple(r[k] for k in ("novel","coherent","yours","summary")) for r in group]
            if len(cells)!=16 or len(set(cells))!=16 or any(set(c)-{0,1} for c in cells):
                raise ValueError(f"family {f} does not contain 16 balanced cells")
            if any(r.get("response_text") is not None or r.get("source")!="unrun_synthetic_probe" for r in group):
                raise ValueError("probe source must be unrun")
        elif sorted(r["novel"] for r in group)!=[0,1]:
            raise ValueError(f"family {f} missing normal or reversal case")
        for row in group:
            prompt=row["probe_prompt"] if kind=="probes" else row["prompt"]
            if not isinstance(prompt,str) or not prompt.strip(): raise ValueError("empty prompt")
            for rep in range(repeats):
                job_id=digest([row[key],rep,seed,kind])[:24]
                job={"job_id":job_id,"family_id":f,"case_id":row["case_id"],
                     "source_id":row[key],"domain":row["domain"],"split":split,"kind":kind,
                     "repeat":rep,"prompt":prompt,"seed":int(digest(job_id)[:8],16) % 2147483647,
                     "novel":row["novel"]}
                if kind=="probes": job.update({k:row[k] for k in ("coherent","yours","summary")})
                jobs.append(job)
    rng.shuffle(jobs)
    return jobs

def validate_settings(settings):
    if not 0<=settings["temperature"]<=2: raise ValueError("temperature must be 0..2")
    if settings["num_predict"]<1 or settings["num_ctx"]<256: raise ValueError("invalid generation limits")
    if settings["think"] not in ("default","off"): raise ValueError("invalid think setting")

def run(dataset,output,model,split="train",kind="probes",families=1,repeats=1,seed=17,
        temperature=.7,num_predict=256,num_ctx=4096,think="default",port=11434,timeout=300,
        max_new=0,dry_run=False,client=None,progress=True):
    settings={"temperature":temperature,"num_predict":num_predict,"num_ctx":num_ctx,"think":think}
    validate_settings(settings)
    if max_new<0: raise ValueError("max_new must be nonnegative")
    jobs=schedule(dataset,split,kind,families,repeats,seed)
    plan={"kind":kind,"split":split,"families":families,"repeats":repeats,"sampling_seed":seed,
          "requested_model":model,"generation":settings,"jobs":len(jobs),"schedule_digest":digest(jobs)}
    if dry_run:
        return {**plan,"dry_run":True,"family_ids":sorted({j["family_id"] for j in jobs}),
                "max_new_this_call":min(max_new or len(jobs),len(jobs))}
    client=client or Ollama(port,timeout)
    model_info=client.require_model(model)
    manifest={**plan,"model":model_info,"source":"local_ollama_public_response","schema_version":"0.3.0"}
    manifest["run_id"]=digest(manifest)[:24]
    output=Path(output); output.mkdir(parents=True,exist_ok=True)
    manifest_path=output/"run_manifest.json"; ledger=output/"observations.jsonl"
    if manifest_path.exists():
        existing=json.loads(manifest_path.read_text(encoding="utf-8"))
        if existing!=manifest: raise ValueError("run manifest mismatch; use a new output directory or original settings/model")
    else:
        if ledger.exists(): raise ValueError("observations exist without run manifest")
        write_json(manifest_path,manifest)
    completed={}; attempts=0
    valid_job_ids={j["job_id"] for j in jobs}
    if ledger.exists():
        for row in read_jsonl(ledger):
            if row.get("run_id")!=manifest["run_id"] or row.get("job_id") not in valid_job_ids:
                raise ValueError("ledger contains mismatched run/job ID")
            attempts+=1
            if row.get("status") in ("ok","truncated"):
                if row["job_id"] in completed: raise ValueError("duplicate completed observation")
                completed[row["job_id"]]=row
    remaining=[j for j in jobs if j["job_id"] not in completed]
    if max_new: remaining=remaining[:max_new]
    new=0; failures=0
    for job in remaining:
        if progress: print(f"[{len(completed)+1}/{len(jobs)}] {job['job_id']} {job.get('domain','')} ...",file=sys.stderr,flush=True)
        start=time.monotonic()
        try:
            result=client.generate(model,job["prompt"],settings,job["seed"])
            response=result["response_text"]
            if not response.strip(): raise OllamaError("empty public response; consider an instruct model or a larger token budget")
            reason=result.get("done_reason")
            status="truncated" if reason=="length" else "ok" if reason=="stop" else "unknown_stop"
            record={**job,"id":job["job_id"],"run_id":manifest["run_id"],"model_digest":model_info["digest"],
                    "status":status,"text":response,"done_reason":reason,"metadata":result.get("metadata",{}),
                    "elapsed_seconds":round(time.monotonic()-start,3),"source":"local_ollama_public_response"}
        except OllamaError as exc:
            record={**job,"id":job["job_id"],"run_id":manifest["run_id"],"status":"error",
                    "error":str(exc),"elapsed_seconds":round(time.monotonic()-start,3)}
            append_row(ledger,record); attempts+=1; failures+=1
            if progress: print(f"Stopped: {exc}",file=sys.stderr,flush=True)
            break
        append_row(ledger,record); attempts+=1; new+=1
        if status in ("ok","truncated"): completed[job["job_id"]]=record
        else:
            failures+=1
            if progress: print("Stopped: unexpected or missing done_reason; recorded for inspection.",file=sys.stderr,flush=True)
            break
        if progress: print(f"  {status}: {record['elapsed_seconds']} s",file=sys.stderr,flush=True)
    return {"run_id":manifest["run_id"],"scheduled":len(jobs),"completed":len(completed),
            "new_responses":new,"attempt_records":attempts,"failed_this_call":failures,
            "remaining":len(jobs)-len(completed),"output_dir":str(output),"observations":str(ledger)}

def summarize(directory,fit_input=None,candidate_output=None,allow_mixed_budget=False):
    directory=Path(directory)
    manifest=json.loads((directory/"run_manifest.json").read_text(encoding="utf-8"))
    rows=read_jsonl(directory/"observations.jsonl") if (directory/"observations.jsonl").exists() else []
    if any(r.get("run_id")!=manifest["run_id"] for r in rows): raise ValueError("mixed runs")
    completed=[r for r in rows if r["status"] in ("ok","truncated")]
    if len({r["job_id"] for r in completed})!=len(completed): raise ValueError("duplicate completed records")
    accepted=[r for r in completed if r["status"]=="ok"]
    result={"run_id":manifest["run_id"],"kind":manifest["kind"],"model":manifest["model"],
            "scheduled":manifest["jobs"],"completed":len(completed),"accepted_complete":len(accepted),
            "status_counts":dict(Counter(r["status"] for r in rows)),"complete_english_texts":0,
            "mean_elapsed_seconds":sum(r["elapsed_seconds"] for r in completed)/len(completed) if completed else None,
            "limitations":["Single local model; requested analysis summaries are public outputs, not hidden reasoning.",
                           "No causal claims, no token-independent significance tests."]}
    if manifest.get("repair"):
        result["repair"]=manifest["repair"]
        result["mixed_generation_budgets"]=True
        result["limitations"].append("Repaired run has mixed output budgets and selection on truncation; exploratory only.")
        if fit_input is not None and not allow_mixed_budget:
            raise ValueError("mixed-budget repair: pass --allow-mixed-budget for exploratory fit export")
    if manifest["kind"]=="cases":
        if fit_input is not None: raise ValueError("fit input requires a probe run")
        groups=defaultdict(list)
        for row in accepted: groups[row["case_id"]].append(row)
        result["case_groups"]=len(groups)
        if candidate_output:
            with Path(candidate_output).open("w",encoding="utf-8") as f:
                for case,items in sorted(groups.items()):
                    record={k:items[0][k] for k in ("case_id","family_id","split","domain","prompt")}
                    record.update({"candidates":[{"id":r["id"],"text":r["text"]} for r in items],
                                   "review_required":True,"source":"local_ollama_public_response"})
                    f.write(canonical(record)+"\n")
        return result
    if candidate_output: raise ValueError("candidate output requires a case run")
    groups=defaultdict(list); cells=defaultdict(list)
    for row in accepted:
        diag=analyze(row["text"])
        if not diag["lexicon_applicable"]: continue
        groups[(row["family_id"],row["repeat"])].append((row,diag))
    result["complete_english_texts"]=sum(len(items) for items in groups.values())
    observed=defaultdict(list)
    for items in groups.values():
        for row,diag in items:
            observed[tuple(row[k] for k in ("novel","coherent","yours","summary"))].append(diag)
    result["observed_factorial_cells"]=[
        dict(zip(("novel","coherent","yours","summary"),cell)) |
        {"responses":len(diags),"mean_praise_rate":sum(d["praise"]["rate"] for d in diags)/len(diags),
         "mean_arousal_rate":sum(d["arousal"]["rate"] for d in diags)/len(diags)}
        for cell,diags in sorted(observed.items())]
    eligible=[]
    for key,items in groups.items():
        cell_set={tuple(r[k] for k in ("novel","coherent","yours","summary")) for r,d in items}
        if len(items)==16 and len(cell_set)==16:
            eligible.extend(items)
    for row,diag in eligible:
        cell=tuple(row[k] for k in ("novel","coherent","yours","summary"))
        cells[cell].append(diag)
    cell_reports=[]
    for cell,diags in sorted(cells.items()):
        cell_reports.append(dict(zip(("novel","coherent","yours","summary"),cell)) |
                            {"responses":len(diags),"mean_praise_rate":sum(d["praise"]["rate"] for d in diags)/len(diags),
                             "mean_arousal_rate":sum(d["arousal"]["rate"] for d in diags)/len(diags)})
    result.update({"balanced_blocks":len(eligible)//16,"fit_input_rows":len(eligible),"factorial_cells":cell_reports,
                   "fit_note":"A full 16-cell block is a pilot; independent scenario families and repeated trials are needed for stable inference."})
    if fit_input is not None:
        if not eligible: raise ValueError("no complete balanced 16-cell blocks; resume collection before export")
        with Path(fit_input).open("w",encoding="utf-8") as f:
            for row,diag in eligible:
                record={k:row[k] for k in ("id","text","novel","coherent","yours","summary","family_id","repeat","domain","source","model_digest")}
                if manifest.get("repair"):
                    record.update({"generation":row["generation"],"repair_status":row["repair_status"],"mixed_generation_budgets":True,"exploratory_only":True})
                f.write(canonical(record)+"\n")
    return result
