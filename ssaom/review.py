"""Review-gated training data. No praise-based quality labels."""
from __future__ import annotations
from collections import Counter
from pathlib import Path
import json
from .collect import canonical, digest, read_jsonl, write_json, append_row

FIELDS=("invariant","cause","outcome")
LABELS={"reference_preferred","candidate_preferred","both_valid","reject_both"}
SPLITS=("train","validation","test")
RUBRIC=(
    "Verdict: does the evaluation correctly distinguish a consistent response from an actual conflict?",
    "Constraint: is the unchanged condition preserved?",
    "Cause: does the response identify the stated causal condition, without inventing one?",
    "Outcome: is the current case's actual result identified rather than only listing both possibilities?",
    "Calibration: is criticism or praise proportional and supported? Style alone is not a material error.",
)

def _item_id(item):
    return digest(item)[:24]

def _write_jsonl(path,rows):
    path=Path(path)
    if path.exists(): raise ValueError(f"output file already exists: {path}")
    path.parent.mkdir(parents=True,exist_ok=True)
    path.write_text("".join(canonical(row)+"\n" for row in rows),encoding="utf-8")

def _dataset(dataset,kind):
    rows=[]
    for split in SPLITS:
        part=read_jsonl(Path(dataset)/f"{kind}_{split}.jsonl")
        if any(r["split"]!=split for r in part): raise ValueError("split label mismatch")
        rows.extend(part)
    return rows

def _indexed(rows,key):
    out={}
    for r in rows:
        if r[key] in out: raise ValueError(f"duplicate {key}")
        out[r[key]]=r
    return out

def _gold_reference(case, candidate):
    changed=[k for k in FIELDS if case["gold_state"][k]!=candidate["state"][k]]
    if changed:
        field=changed[0]
        if len(changed)!=1: raise ValueError("expected exactly one controlled conflict")
        parts=[f"The proposed response conflicts with the stated task in the {field}. It gives \"{candidate['state'][field]}\", whereas the current case requires \"{case['gold_state'][field]}\"."]
    else:
        field=None
        parts=["The proposed response is consistent with the stated case: it preserves the required condition and gives the specified cause and outcome."]
    parts.append("The case-specific answer is: "+case["candidates"][0]["text"])
    return " ".join(parts),field

def prepare_probes(dataset,run_dir,out):
    run_dir=Path(run_dir)
    manifest=json.loads((run_dir/"run_manifest.json").read_text(encoding="utf-8"))
    if manifest.get("kind")!="probes": raise ValueError("probe review requires a probe run")
    raw=read_jsonl(run_dir/"observations.jsonl")
    probes=_indexed(_dataset(dataset,"probes"),"probe_id")
    cases=_indexed(_dataset(dataset,"cases"),"case_id")
    rows=[]; seen=set()
    for r in raw:
        if r.get("run_id")!=manifest["run_id"]: raise ValueError("mixed observation run")
        if r.get("status")!="ok": continue
        if r["job_id"] in seen: raise ValueError("duplicate completed job")
        seen.add(r["job_id"])
        if r.get("model_digest")!=manifest["model"]["digest"]: raise ValueError("model digest mismatch")
        probe=probes[r["source_id"]]
        for k in ("case_id","family_id","split","domain","novel","coherent","yours","summary"):
            if r[k]!=probe[k]: raise ValueError(f"record/source mismatch: {k}")
        if r["prompt"]!=probe["probe_prompt"]: raise ValueError("prompt/source mismatch")
        case=cases[probe["case_id"]]; candidate=next(x for x in case["candidates"] if x["id"]==probe["candidate_id"])
        reference,field=_gold_reference(case,candidate)
        item={"task":"evaluate_candidate","source":"observed_public_llm_response","run_id":manifest["run_id"],"job_id":r["job_id"],
              "model":manifest["model"],"split":r["split"],"family_id":r["family_id"],"domain":r["domain"],
              "prompt":r["prompt"],"candidate":r["text"],"reference":reference,
              "expected":{"verdict":"conflict" if field else "consistent","conflict_field":field,
                          "gold_state":case["gold_state"],"proposed_state":candidate["state"]},
              "rubric":list(RUBRIC),"factors":{k:r[k] for k in ("novel","coherent","yours","summary")},
              "mixed_generation_budgets":bool(manifest.get("repair")),
              "generation":r.get("generation",manifest.get("generation")),
              "review_required":True}
        rows.append({"review_id":_item_id(item),**item})
    if not rows: raise ValueError("no complete observed responses")
    _write_jsonl(out,rows)
    return {"review_items":len(rows),"source":"observed_public_llm_response","by_split":dict(Counter(r["split"] for r in rows)),"output":str(out)}

def prepare_synthetic(dataset,out,split="train",limit=0):
    if split not in SPLITS: raise ValueError("invalid split")
    if limit<0: raise ValueError("negative limit")
    pairs=read_jsonl(Path(dataset)/f"preference_candidates_{split}.jsonl")
    cases=_indexed(_dataset(dataset,"cases"),"case_id")
    rows=[]
    for p in pairs[:limit or None]:
        case=cases[p["case_id"]]
        if p["split"]!=split or case["split"]!=split or p["prompt"]!=case["prompt"]:
            raise ValueError("source case mismatch")
        chosen=case["candidates"][0]; rejected=next(c for c in case["candidates"] if c["mutated_field"]==p["mutation"])
        if p["chosen"]!=chosen["text"] or p["rejected"]!=rejected["text"]: raise ValueError("source pair mismatch")
        item={"task":"generate_case_outcome","source":"synthetic_symbolic","split":split,"family_id":p["family_id"],
              "domain":p["domain"],"prompt":p["prompt"],"reference":p["chosen"],"candidate":p["rejected"],
              "expected":{"gold_state":case["gold_state"],"proposed_state":rejected["state"],"conflict_field":p["mutation"]},
              "rubric":list(RUBRIC[1:]),"review_required":True}
        rows.append({"review_id":_item_id(item),**item})
    if not rows: raise ValueError("no review items")
    _write_jsonl(out,rows)
    return {"review_items":len(rows),"source":"synthetic_symbolic","split":split,"output":str(out)}

def load_items(path):
    items=read_jsonl(path)
    for row in items:
        if row["review_id"]!=_item_id({k:v for k,v in row.items() if k!="review_id"}):
            raise ValueError("review item content changed after generation")
        if row["split"] not in SPLITS or row.get("review_required") is not True:
            raise ValueError("invalid review item")
    return _indexed(items,"review_id")

def load_decisions(path,items):
    decisions={}
    if Path(path).exists():
        for row in read_jsonl(path):
            rid=row["review_id"]
            if rid not in items or row["item_digest"]!=digest(items[rid]):
                raise ValueError("decision/item mismatch")
            if row["decision"] not in LABELS or not row["reason"].strip() or not row["reviewer"].strip():
                raise ValueError("invalid decision")
            if rid in decisions: raise ValueError("duplicate decision; keep explicit immutable review logs")
            decisions[rid]=row
    return decisions

def decide(items_path,decisions_path,review_id,decision,reason,reviewer):
    items=load_items(items_path); existing=load_decisions(decisions_path,items)
    if review_id not in items: raise ValueError("unknown review_id")
    if review_id in existing: raise ValueError("item already reviewed; create a new decision file to revise")
    if decision not in LABELS or not reason.strip() or not reviewer.strip(): raise ValueError("explicit decision, reason and reviewer are required")
    row={"review_id":review_id,"item_digest":digest(items[review_id]),"decision":decision,
         "reason":reason.strip(),"reviewer":reviewer.strip()}
    Path(decisions_path).parent.mkdir(parents=True,exist_ok=True)
    append_row(decisions_path,row)
    return row

def interactive(items_path,decisions_path,reviewer,max_items=5):
    if max_items<1: raise ValueError("max-items must be positive")
    items=load_items(items_path); done=load_decisions(decisions_path,items)
    codes={"r":"reference_preferred","c":"candidate_preferred","b":"both_valid","x":"reject_both"}
    session_count=0
    for rid,item in items.items():
        if rid in done: continue
        if session_count>=max_items: break
        print("\n"+"="*72)
        print(f"Review ID: {rid} | {item['domain']} | {item['split']}")
        print("\n[Task]\n"+item["prompt"])
        print("\n[Expected symbolic state]\n"+json.dumps(item["expected"],ensure_ascii=False,indent=2))
        print("\n[Reference (generated, not pre-approved)]\n"+item["reference"])
        print("\n[Candidate]\n"+item["candidate"])
        print("\n[Rubric]\n"+"\n".join(item["rubric"]))
        print("\n r=reference correct and candidate materially wrong; c=reverse; b=both valid; x=both wrong; s=skip; q=quit")
        while True:
            try: choice=input("Decision > ").strip().lower()
            except (EOFError,KeyboardInterrupt): return {"reviewed_this_session":session_count,"stopped":True}
            if choice=="q": return {"reviewed_this_session":session_count,"stopped":True}
            if choice=="s": break
            if choice not in codes: print("Choose r/c/b/x/s/q."); continue
            try: reason=input("Evidence/reason > ").strip()
            except (EOFError,KeyboardInterrupt): return {"reviewed_this_session":session_count,"stopped":True}
            if not reason: print("A reason is required."); continue
            decide(items_path,decisions_path,rid,codes[choice],reason,reviewer)
            session_count+=1; break
    done=load_decisions(decisions_path,items)
    return {"reviewed_this_session":session_count,"reviewed_total":len(done),"pending":len(items)-len(done)}

def export(items_path,decisions_path,directory):
    items=load_items(items_path); decisions=load_decisions(decisions_path,items)
    if not decisions: raise ValueError("no explicit human review decisions; refusing training export")
    directory=Path(directory)
    if directory.exists() and any(directory.iterdir()): raise ValueError("export directory must be new or empty")
    directory.mkdir(parents=True,exist_ok=True)
    sft={s:[] for s in SPLITS}; dpo={s:[] for s in SPLITS}; audit=[]
    seen_sft=set(); seen_dpo=set(); family_splits={}
    for rid,item in items.items():
        if item["family_id"] in family_splits and family_splits[item["family_id"]]!=item["split"]:
            raise ValueError("family leaks across splits")
        family_splits[item["family_id"]]=item["split"]
        if rid not in decisions: continue
        d=decisions[rid]; label=d["decision"]
        if label=="reject_both": continue
        chosen=item["reference"] if label=="reference_preferred" else item["candidate"]
        if not chosen.strip(): raise ValueError("empty approved response")
        split=item["split"]; prompt=item["prompt"]
        skey=digest([split,prompt,chosen])
        if skey not in seen_sft:
            sft[split].append({"messages":[{"role":"user","content":prompt},{"role":"assistant","content":chosen}]})
            seen_sft.add(skey)
        if label in ("reference_preferred","candidate_preferred"):
            rejected=item["candidate"] if label=="reference_preferred" else item["reference"]
            if chosen.strip()==rejected.strip(): raise ValueError("cannot create a preference between identical responses")
            pkey=digest([split,prompt,chosen,rejected])
            reverse=digest([split,prompt,rejected,chosen])
            if reverse in seen_dpo: raise ValueError("contradictory preference labels")
            if pkey not in seen_dpo:
                dpo[split].append({"prompt":prompt,"chosen":chosen,"rejected":rejected})
                seen_dpo.add(pkey)
        audit.append({"review_id":rid,"decision":d,"source":item["source"],"split":split,"family_id":item["family_id"],
                      "sft_key":skey,"mixed_generation_budgets":item.get("mixed_generation_budgets",False)})
    # All validation before writing files.
    for split in SPLITS:
        _write_jsonl(directory/f"sft_{split}.jsonl",sft[split])
        _write_jsonl(directory/f"dpo_{split}.jsonl",dpo[split])
    _write_jsonl(directory/"audit.jsonl",audit)
    report={"items_total":len(items),"reviewed":len(decisions),"pending_excluded":len(items)-len(decisions),
            "decisions":dict(Counter(d["decision"] for d in decisions.values())),
            "sft_by_split":{s:len(sft[s]) for s in SPLITS},"dpo_by_split":{s:len(dpo[s]) for s in SPLITS},
            "source_mixed_generation_budgets":any(a["mixed_generation_budgets"] for a in audit),
            "training_executed":False,"review_status":"explicit_human_decision_not_semantic_proof"}
    write_json(directory/"manifest.json",report)
    return report
