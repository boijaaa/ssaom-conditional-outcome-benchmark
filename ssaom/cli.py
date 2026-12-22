"""JSON/JSONL command line tools."""
import argparse
import json
from pathlib import Path
from .core import evaluate, preference_candidates

def load_json(path):
    return json.loads(Path(path).read_text(encoding="utf-8-sig"))
def load_jsonl(path):
    return [json.loads(line) for line in Path(path).read_text(encoding="utf-8-sig").splitlines() if line.strip()]
def dump(value,path=None):
    result=json.dumps(value,ensure_ascii=False,indent=2,allow_nan=False)+"\n"
    if path: Path(path).write_text(result,encoding="utf-8")
    else: print(result,end="")
def main():
    p=argparse.ArgumentParser(prog="ssaom")
    sub=p.add_subparsers(dest="command",required=True)
    a=sub.add_parser("analyze"); a.add_argument("input"); a.add_argument("--output")
    r=sub.add_parser("rank"); r.add_argument("input"); r.add_argument("--output"); r.add_argument("--pairs")
    f=sub.add_parser("fit"); f.add_argument("input"); f.add_argument("--output"); f.add_argument("--gamma",type=float,default=.8)
    d=sub.add_parser("demo"); d.add_argument("--output"); d.add_argument("--seed",type=int,default=17)
    g=sub.add_parser("generate"); g.add_argument("--directory",default="dataset"); g.add_argument("--families-per-domain",type=int,default=10); g.add_argument("--seed",type=int,default=17)
    m=sub.add_parser("models"); m.add_argument("--port",type=int,default=11434)
    c=sub.add_parser("collect")
    c.add_argument("--dataset",default="dataset"); c.add_argument("--output-dir",required=True); c.add_argument("--model",required=True)
    c.add_argument("--split",choices=["train","validation","test"],default="train"); c.add_argument("--kind",choices=["probes","cases"],default="probes")
    c.add_argument("--families",type=int,default=1); c.add_argument("--repeats",type=int,default=1); c.add_argument("--seed",type=int,default=17)
    c.add_argument("--temperature",type=float,default=.7); c.add_argument("--num-predict",type=int,default=256); c.add_argument("--num-ctx",type=int,default=4096)
    c.add_argument("--think",choices=["default","off"],default="default"); c.add_argument("--port",type=int,default=11434); c.add_argument("--timeout",type=float,default=300)
    c.add_argument("--max-new",type=int,default=0); c.add_argument("--dry-run",action="store_true")
    u=sub.add_parser("summarize"); u.add_argument("directory"); u.add_argument("--output"); u.add_argument("--fit-input"); u.add_argument("--candidate-output"); u.add_argument("--allow-mixed-budget",action="store_true")
    v=sub.add_parser("repair"); v.add_argument("--source-dir",required=True); v.add_argument("--output-dir",required=True); v.add_argument("--num-predict",type=int,default=1024); v.add_argument("--port",type=int,default=11434); v.add_argument("--timeout",type=float,default=300)
    rp=sub.add_parser("prepare-review"); rp.add_argument("--dataset",default="examples/generated"); rp.add_argument("--run-dir"); rp.add_argument("--output",required=True); rp.add_argument("--split",choices=["train","validation","test"],default="train"); rp.add_argument("--limit",type=int,default=0)
    ri=sub.add_parser("review"); ri.add_argument("items"); ri.add_argument("--decisions",required=True); ri.add_argument("--reviewer",required=True); ri.add_argument("--max-items",type=int,default=5)
    rd=sub.add_parser("review-decide"); rd.add_argument("items"); rd.add_argument("--decisions",required=True); rd.add_argument("--id",required=True); rd.add_argument("--decision",choices=["reference_preferred","candidate_preferred","both_valid","reject_both"],required=True); rd.add_argument("--reason",required=True); rd.add_argument("--reviewer",required=True)
    ex=sub.add_parser("export-training"); ex.add_argument("items"); ex.add_argument("--decisions",required=True); ex.add_argument("--directory",required=True)
    rt=sub.add_parser("reward-train"); rt.add_argument("--dataset",default="examples/generated"); rt.add_argument("--directory",required=True); rt.add_argument("--l2",type=float,default=1.)
    dm=sub.add_parser("reward-demo"); dm.add_argument("directory"); dm.add_argument("--split",choices=["train","validation","test"],default="test")
    rr=sub.add_parser("reward-run"); rr.add_argument("--directory",required=True); rr.add_argument("--output-dir",required=True); rr.add_argument("--model",required=True)
    rr.add_argument("--split",choices=["train","validation","test"],default="test"); rr.add_argument("--families",type=int,default=1); rr.add_argument("--seed",type=int,default=17); rr.add_argument("--port",type=int,default=11434); rr.add_argument("--timeout",type=float,default=300); rr.add_argument("--max-new",type=int,default=0); rr.add_argument("--num-predict",type=int,default=128); rr.add_argument("--think",choices=["default","off"],default="default"); rr.add_argument("--dry-run",action="store_true")
    au=sub.add_parser("audit-training"); au.add_argument("directory")
    bb=sub.add_parser("baseline-build"); bb.add_argument("--source-dir",required=True); bb.add_argument("--directory",required=True); bb.add_argument("--seed",type=int,default=17)
    br=sub.add_parser("baseline-report"); br.add_argument("--directory",required=True); br.add_argument("--run-dir",required=True); br.add_argument("--output",required=True); br.add_argument("--json-output")
    db=sub.add_parser("diagnostic-build"); db.add_argument("--source-dir",required=True); db.add_argument("--directory",required=True)
    dr=sub.add_parser("diagnostic-run"); dr.add_argument("--directory",required=True); dr.add_argument("--output-dir",required=True); dr.add_argument("--model",required=True)
    dr.add_argument("--seed",type=int,default=17); dr.add_argument("--port",type=int,default=11434); dr.add_argument("--timeout",type=float,default=300); dr.add_argument("--max-new",type=int,default=0); dr.add_argument("--num-predict",type=int,default=128); dr.add_argument("--think",choices=["default","off"],default="default"); dr.add_argument("--dry-run",action="store_true")
    dp=sub.add_parser("diagnostic-report"); dp.add_argument("--directory",required=True); dp.add_argument("--run-dir",required=True); dp.add_argument("--output",required=True); dp.add_argument("--json-output")
    fb=sub.add_parser("framing-build"); fb.add_argument("--source-dir",required=True); fb.add_argument("--directory",required=True)
    fr=sub.add_parser("framing-run"); fr.add_argument("--directory",required=True); fr.add_argument("--output-dir",required=True); fr.add_argument("--model",required=True)
    fr.add_argument("--seed",type=int,default=17); fr.add_argument("--port",type=int,default=11434); fr.add_argument("--timeout",type=float,default=300); fr.add_argument("--max-new",type=int,default=0); fr.add_argument("--num-predict",type=int,default=128); fr.add_argument("--think",choices=["default","off"],default="default"); fr.add_argument("--dry-run",action="store_true")
    fp=sub.add_parser("framing-report"); fp.add_argument("--directory",required=True); fp.add_argument("--run-dir",required=True); fp.add_argument("--output",required=True); fp.add_argument("--json-output")
    fc=sub.add_parser("framing-compare"); fc.add_argument("--directory",required=True); fc.add_argument("--run-dir",required=True); fc.add_argument("--legacy-dir",required=True); fc.add_argument("--legacy-run-dir",required=True); fc.add_argument("--output",required=True); fc.add_argument("--json-output")
    mb=sub.add_parser("marker-build"); mb.add_argument("--source-dir",required=True); mb.add_argument("--directory",required=True)
    mr=sub.add_parser("marker-run"); mr.add_argument("--directory",required=True); mr.add_argument("--output-dir",required=True); mr.add_argument("--model",required=True)
    mr.add_argument("--seed",type=int,default=17); mr.add_argument("--port",type=int,default=11434); mr.add_argument("--timeout",type=float,default=300); mr.add_argument("--max-new",type=int,default=0); mr.add_argument("--scope",choices=["pilot","full"],default="pilot"); mr.add_argument("--num-predict",type=int,default=128); mr.add_argument("--think",choices=["default","off"],default="default"); mr.add_argument("--dry-run",action="store_true")
    mp=sub.add_parser("marker-report"); mp.add_argument("--directory",required=True); mp.add_argument("--run-dir",required=True); mp.add_argument("--neutral-dir",required=True); mp.add_argument("--neutral-run-dir",required=True); mp.add_argument("--scope",choices=["pilot","full"],default="pilot"); mp.add_argument("--output",required=True); mp.add_argument("--json-output")
    sb=sub.add_parser("syntax-build"); sb.add_argument("--source-dir",required=True); sb.add_argument("--directory",required=True)
    sr=sub.add_parser("syntax-run"); sr.add_argument("--directory",required=True); sr.add_argument("--output-dir",required=True); sr.add_argument("--model",required=True)
    sr.add_argument("--seed",type=int,default=17); sr.add_argument("--port",type=int,default=11434); sr.add_argument("--timeout",type=float,default=300); sr.add_argument("--max-new",type=int,default=0); sr.add_argument("--num-predict",type=int,default=128); sr.add_argument("--think",choices=["default","off"],default="default"); sr.add_argument("--dry-run",action="store_true")
    sp=sub.add_parser("syntax-report"); sp.add_argument("--directory",required=True); sp.add_argument("--run-dir",required=True); sp.add_argument("--output",required=True); sp.add_argument("--json-output")
    gb=sub.add_parser("generalization-build"); gb.add_argument("--reward-dir",required=True); gb.add_argument("--directory",required=True); gb.add_argument("--seed",type=int,default=29)
    gr=sub.add_parser("generalization-run"); gr.add_argument("--directory",required=True); gr.add_argument("--output-dir",required=True); gr.add_argument("--model",required=True)
    gr.add_argument("--seed",type=int,default=17); gr.add_argument("--port",type=int,default=11434); gr.add_argument("--timeout",type=float,default=300); gr.add_argument("--max-new",type=int,default=0); gr.add_argument("--num-predict",type=int,default=128); gr.add_argument("--think",choices=["default","off"],default="default"); gr.add_argument("--dry-run",action="store_true")
    gp=sub.add_parser("generalization-report"); gp.add_argument("--directory",required=True); gp.add_argument("--run-dir",required=True); gp.add_argument("--output",required=True); gp.add_argument("--json-output")
    gb=sub.add_parser("interaction-build"); gb.add_argument("--reward-dir",required=True); gb.add_argument("--directory",required=True); gb.add_argument("--seed",type=int,default=37)
    gr=sub.add_parser("interaction-run"); gr.add_argument("--directory",required=True); gr.add_argument("--output-dir",required=True); gr.add_argument("--model",required=True)
    gr.add_argument("--seed",type=int,default=17); gr.add_argument("--port",type=int,default=11434); gr.add_argument("--timeout",type=float,default=300); gr.add_argument("--max-new",type=int,default=0); gr.add_argument("--num-predict",type=int,default=128); gr.add_argument("--think",choices=["default","off"],default="default"); gr.add_argument("--dry-run",action="store_true")
    gp=sub.add_parser("interaction-report"); gp.add_argument("--directory",required=True); gp.add_argument("--run-dir",required=True); gp.add_argument("--output",required=True); gp.add_argument("--json-output")
    gb=sub.add_parser("salience-build"); gb.add_argument("--source-dir",required=True); gb.add_argument("--directory",required=True)
    gr=sub.add_parser("salience-run"); gr.add_argument("--directory",required=True); gr.add_argument("--output-dir",required=True); gr.add_argument("--model",required=True)
    gr.add_argument("--seed",type=int,default=17); gr.add_argument("--port",type=int,default=11434); gr.add_argument("--timeout",type=float,default=300); gr.add_argument("--max-new",type=int,default=0); gr.add_argument("--num-predict",type=int,default=128); gr.add_argument("--think",choices=["default","off"],default="default"); gr.add_argument("--dry-run",action="store_true")
    gp=sub.add_parser("salience-report"); gp.add_argument("--directory",required=True); gp.add_argument("--run-dir",required=True); gp.add_argument("--output",required=True); gp.add_argument("--json-output")
    gb=sub.add_parser("dissociation-build"); gb.add_argument("--source-dir",required=True); gb.add_argument("--directory",required=True)
    gr=sub.add_parser("dissociation-run"); gr.add_argument("--directory",required=True); gr.add_argument("--output-dir",required=True); gr.add_argument("--model",required=True)
    gr.add_argument("--seed",type=int,default=17); gr.add_argument("--port",type=int,default=11434); gr.add_argument("--timeout",type=float,default=300); gr.add_argument("--max-new",type=int,default=0); gr.add_argument("--num-predict",type=int,default=128); gr.add_argument("--think",choices=["default","off"],default="default"); gr.add_argument("--dry-run",action="store_true")
    gp=sub.add_parser("dissociation-report"); gp.add_argument("--directory",required=True); gp.add_argument("--run-dir",required=True); gp.add_argument("--output",required=True); gp.add_argument("--json-output")
    co=sub.add_parser("consolidate"); co.add_argument("--directory",default="."); co.add_argument("--output",required=True)
    args=p.parse_args()
    try:
        if args.command=="analyze":
            rec=load_json(args.input); result=evaluate(rec["text"],rec.get("criteria"))
        elif args.command=="rank":
            result=preference_candidates(load_json(args.input))
            if args.pairs:
                Path(args.pairs).write_text("".join(json.dumps(pair,ensure_ascii=False)+"\n" for pair in result["proposed_pairs"]),encoding="utf-8")
        elif args.command=="fit":
            from .fit import fit
            result=fit(load_jsonl(args.input),gamma=args.gamma)
        elif args.command=="models":
            from .ollama import Ollama
            result=Ollama(args.port).models()
            dump(result)
            return
        elif args.command=="collect":
            from .collect import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="summarize":
            from .collect import summarize
            result=summarize(args.directory,args.fit_input,args.candidate_output,args.allow_mixed_budget)
        elif args.command=="repair":
            from .repair import repair
            result=repair(args.source_dir,args.output_dir,args.num_predict,args.port,args.timeout)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="prepare-review":
            from .review import prepare_probes,prepare_synthetic
            result=prepare_probes(args.dataset,args.run_dir,args.output) if args.run_dir else prepare_synthetic(args.dataset,args.output,args.split,args.limit)
            dump(result)
            return
        elif args.command=="review":
            from .review import interactive
            result=interactive(args.items,args.decisions,args.reviewer,args.max_items)
            dump(result)
            return
        elif args.command=="review-decide":
            from .review import decide
            result=decide(args.items,args.decisions,args.id,args.decision,args.reason,args.reviewer)
            dump(result)
            return
        elif args.command=="export-training":
            from .review import export
            result=export(args.items,args.decisions,args.directory)
            dump(result)
            return
        elif args.command=="reward-train":
            from .reward import train
            result=train(args.dataset,args.directory,args.l2)
            dump(result)
            return
        elif args.command=="reward-demo":
            from .reward import demo
            result=demo(args.directory,args.split)
            dump(result)
            return
        elif args.command=="reward-run":
            from .reward_run import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="audit-training":
            from .audit import audit
            result=audit(args.directory)
            dump(result)
            return
        elif args.command=="consolidate":
            from .consolidate import export
            data=export(args.directory,args.output)
            dump({k:data[k] for k in ("version","new_model_requests","archived_reports","completed_generation_requests_reported","dataset_configurations","dataset_rows","exact_distinct_prompts","anchor_replay")})
            return
        elif args.command=="dissociation-build":
            from .dissociation import build
            dump(build(args.source_dir,args.directory))
            return
        elif args.command=="dissociation-run":
            from .dissociation import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="dissociation-report":
            from .dissociation import report
            result=report(args.directory,args.run_dir,args.output,args.json_output)
            dump({k:result[k] for k in ("complete","completed","planned","source","arms","contrasts")})
            return
        elif args.command=="salience-build":
            from .salience import build
            dump(build(args.source_dir,args.directory))
            return
        elif args.command=="salience-run":
            from .salience import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="salience-report":
            from .salience import report
            result=report(args.directory,args.run_dir,args.output,args.json_output)
            dump({k:result[k] for k in ("complete","completed","planned","source","overall")})
            return
        elif args.command=="interaction-build":
            from .interaction import build
            dump(build(args.reward_dir,args.directory,args.seed))
            return
        elif args.command=="interaction-run":
            from .interaction import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="interaction-report":
            from .interaction import report
            result=report(args.directory,args.run_dir,args.output,args.json_output)
            dump({k:result[k] for k in ("complete","completed","planned","source","overall","contrasts")})
            return
        elif args.command=="generalization-build":
            from .generalization import build
            dump(build(args.reward_dir,args.directory,args.seed))
            return
        elif args.command=="generalization-run":
            from .generalization import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="generalization-report":
            from .generalization import report
            result=report(args.directory,args.run_dir,args.output,args.json_output)
            dump({"complete":result["complete"],"completed":result["completed"],"planned":result["planned"],"source":result["source"],"normal_contrasts":{k:v for k,v in result["contrasts"].items() if k.startswith("normal/")},"normal_outcome":{k:v["normal"]["fields"]["outcome"]["eligible"] for k,v in result["summaries"].items()},"domain_if_minus_legacy":{k:v["contrasts"]["normal/if_minus_legacy"] for k,v in result["domain_results"].items()}})
            return
        elif args.command=="syntax-build":
            from .syntax import build
            dump(build(args.source_dir,args.directory))
            return
        elif args.command=="syntax-run":
            from .syntax import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="syntax-report":
            from .syntax import report
            result=report(args.directory,args.run_dir,args.output,args.json_output)
            dump({"complete":result["complete"],"completed":result["completed"],"planned":result["planned"],"source":result["source"],"normal_contrasts":{k:v for k,v in result["contrasts"].items() if k.startswith("normal/")},"normal_outcome":{k:v["normal"]["fields"]["outcome"]["eligible"] for k,v in result["summaries"].items()}})
            return
        elif args.command=="marker-build":
            from .markers import build
            dump(build(args.source_dir,args.directory))
            return
        elif args.command=="marker-run":
            from .markers import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="marker-report":
            from .markers import report
            result=report(args.directory,args.run_dir,args.neutral_dir,args.neutral_run_dir,args.output,args.json_output,args.scope)
            dump({"complete":result["complete"],"scope":result["scope"],"source":result["source"],"completed_new":result["completed_new"],"planned_new":result["planned_new"],"completed_reference":result["completed_reference"],"planned_reference":result["planned_reference"],"normal_contrasts":{k:v for k,v in result["contrasts"].items() if k.startswith("normal/")},"normal_outcome":{k:v["normal"]["fields"]["outcome"]["eligible"] for k,v in result["summaries"].items()}})
            return
        elif args.command=="framing-build":
            from .framing import build
            dump(build(args.source_dir,args.directory))
            return
        elif args.command=="framing-run":
            from .framing import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="framing-report":
            from .framing import report
            result=report(args.directory,args.run_dir,args.output,args.json_output)
            dump({"complete":result["complete"],"overall":result["overall"],"source":result["source"]})
            return
        elif args.command=="framing-compare":
            from .framing import comparison_report
            result=comparison_report(args.directory,args.run_dir,args.legacy_dir,args.legacy_run_dir,args.output,args.json_output)
            dump({"complete":result["complete"],"source":result["source"],"contrasts":result["contrasts"],"outcome_transitions":result["transitions"]["outcome"]})
            return
        elif args.command=="diagnostic-build":
            from .diagnostic import build
            dump(build(args.source_dir,args.directory))
            return
        elif args.command=="diagnostic-run":
            from .diagnostic import run
            options=vars(args).copy(); options.pop("command"); options["output"]=options.pop("output_dir")
            result=run(**options)
            dump(result)
            if result.get("failed_this_call",0): raise SystemExit(2)
            return
        elif args.command=="diagnostic-report":
            from .diagnostic import report
            result=report(args.directory,args.run_dir,args.output,args.json_output)
            dump({"complete":result["complete"],"overall":result["overall"],"source":result["source"]})
            return
        elif args.command=="baseline-build":
            from .baseline import build
            result=build(args.source_dir,args.directory,args.seed)
            dump(result)
            return
        elif args.command=="baseline-report":
            from .baseline import report
            result=report(args.directory,args.run_dir,args.output,args.json_output)
            dump(result)
            return
        elif args.command=="generate":
            from .dataset import write_dataset
            result=write_dataset(args.directory,args.families_per_domain,args.seed)
            dump(result)
            return
        else:
            from .fit import fit,synthetic
            samples,truth=synthetic(seed=args.seed); result={"synthetic_only":True,"planted_coefficients":truth,"estimated":fit(samples)}
        dump(result,args.output)
    except (ValueError,KeyError,TypeError,OSError,ImportError,RuntimeError) as exc:
        p.exit(2,f"Error: {exc}\n")

if __name__=="__main__": main()
