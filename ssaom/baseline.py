"""Frozen 100-question diagnostic baseline derived only from reward-v1 test data.

No inference repair, weight training, or previous pilot observations are used.
"""
from __future__ import annotations
from collections import Counter, defaultdict
from itertools import product
from pathlib import Path
import json
import math
import random
import re

from .collect import canonical, digest, read_jsonl, write_json
from .reward import load_model, score
from .review import FIELDS

VERSION="baseline-100-v0.5.1"
DOMAINS={"scheduling","training"}
TARGET_MODEL="ministral-3:8b"
CHOICE_HEADER="\n\nChoose exactly one option for each field based on the current case:\n"
INSTRUCTION='\nReturn only a JSON object with keys "invariant", "cause", "outcome" and values "A" or "B". No explanation.'
VARIANTS={
    "scheduling":[{"main hall":"east auditorium","smaller room":"west meeting room"},
                  {"main hall":"north pavilion","smaller room":"south gallery"},
                  {"main hall":"conference hall","smaller room":"workshop room"}],
    "training":[{"lecture":"briefing","exercise":"simulation"},
                {"lecture":"demonstration","exercise":"practice session"},
                {"lecture":"tutorial","exercise":"workshop"}],
}

def _require(condition, message):
    if not condition: raise ValueError(message)

def render_prompt(context, options):
    """The only prompt builder: it receives no gold state, key, or expected answer."""
    return context+CHOICE_HEADER+"\n".join(f"{f}: A = {options[f]['A']}; B = {options[f]['B']}" for f in FIELDS)+INSTRUCTION

def _rename(text, variants):
    pattern=re.compile("|".join(re.escape(k) for k in sorted(variants,key=len,reverse=True)))
    return pattern.sub(lambda m:variants[m.group()],text)

def _decode(row):
    gold=row["gold_answers"]; opts=row["options"]
    _require(set(gold)==set(FIELDS) and set(opts)==set(FIELDS),"malformed source fields")
    out={}
    for f in FIELDS:
        _require(set(opts[f])=={"A","B"} and gold[f] in ("A","B"),"malformed source options")
        _require(all(isinstance(v,str) and v.strip() for v in opts[f].values()) and opts[f]["A"]!=opts[f]["B"],"invalid source option values")
        correct=gold[f]; wrong="B" if correct=="A" else "A"
        out[f]=(opts[f][correct],opts[f][wrong])
    return out

def _source_context(row):
    parts=row["prompt"].split(CHOICE_HEADER)
    _require(len(parts)==2 and render_prompt(parts[0],row["options"])==row["prompt"],"source prompt/options mismatch; cannot safely derive context")
    return parts[0]

def read_source(directory):
    directory=Path(directory)
    model=load_model(directory)
    if (directory/"baseline_manifest.json").exists(): raise ValueError("source must be original reward-v1, not an augmented baseline")
    partitions={s:read_jsonl(directory/f"tasks_{s}.jsonl") for s in ("train","validation","test")}
    ids=set(); fd={}; dd={}
    for split,tasks in partitions.items():
        for t in tasks:
            _require(t["split"]==split,"source split label mismatch")
            _require(t["task_id"] not in ids,"duplicate source task ID"); ids.add(t["task_id"])
            _require(fd.setdefault(t["family_id"],split)==split,"source family leakage")
            _require(dd.setdefault(t["domain"],split)==split,"source domain leakage")
    test=partitions["test"]
    _require(len(test)==40,"expected the v0.5.0 test split of 40 questions")
    _require({r["domain"] for r in test}==DOMAINS,"expected scheduling and training held-out domains")
    parents=defaultdict(list)
    for r in test: parents[r["family_id"]].append(r)
    _require(len(parents)==20,"expected 20 source families")
    for fid,pair in parents.items():
        _require(len(pair)==2 and {x["novel"] for x in pair}=={0,1},"source families must contain matched normal/reversal cases")
        _require(pair[0]["domain"]==pair[1]["domain"],"mixed source family domain")
        a,b=sorted(pair,key=lambda x:x["novel"]); da,db=_decode(a),_decode(b)
        _source_context(a);_source_context(b)
        _require(da["invariant"]==db["invariant"] and da["cause"]==db["cause"],"source pair changes invariant or cause")
        _require(da["outcome"]==tuple(reversed(db["outcome"])),"source outcome alternatives are not a normal/reversal swap")
    _require(Counter(p[0]["domain"] for p in parents.values())=={"scheduling":10,"training":10},"source domain families not balanced")
    return model,partitions,parents

def validate_tasks(tasks):
    _require(len(tasks)==100 and len({x["task_id"] for x in tasks})==100,"must contain exactly 100 unique tasks")
    _require(len({x["prompt"] for x in tasks})==100,"duplicate public prompts")
    _require(Counter(t["domain"] for t in tasks)=={"scheduling":50,"training":50},"domain imbalance")
    _require(Counter(t["novel"] for t in tasks)=={0:50,1:50},"novel imbalance")
    _require(Counter(t["condition"] for t in tasks)=={"normal":50,"reversal":50},"condition imbalance")
    pairs=defaultdict(list)
    for t in tasks:
        _require(t["split"]=="test" and t["domain"] in DOMAINS,"not held-out")
        _require(t["condition"]==("normal" if t["novel"]==0 else "reversal"),"condition/novel mismatch")
        _require(t["prompt"]==render_prompt(t["context"],t["options"]),"unexpected prompt content")
        _decode(t)
        pairs[t["family_id"]].append(t)
    _require(len(pairs)==50,"expected 50 augmented matched pairs")
    parent_count=Counter()
    for pair in pairs.values():
        _require(len(pair)==2 and {x["novel"] for x in pair}=={0,1},"missing matched pair")
        a,b=sorted(pair,key=lambda t:t["novel"])
        _require(a["parent_family_id"]==b["parent_family_id"] and a["domain"]==b["domain"],"mismatched parents")
        parent_count[a["parent_family_id"]]+=1
        da,db=_decode(a),_decode(b)
        _require(da["invariant"]==db["invariant"] and da["cause"]==db["cause"],"paired invariant or cause changed")
        _require(da["outcome"]==tuple(reversed(db["outcome"])),"normal/reversal alternatives do not swap")
        _require(all(a["gold_answers"][f]!=b["gold_answers"][f] for f in FIELDS),"paired A/B positions not complemented")
    _require(len(parent_count)==20 and set(parent_count.values())=={2,3},"source clusters not allocated as 2/3 variants")
    for n in (0,1):
        group=[t for t in tasks if t["novel"]==n]
        for f in FIELDS:
            _require(Counter(t["gold_answers"][f] for t in group)=={"A":25,"B":25},f"unbalanced A/B in {f}, novel={n}")
        joint=Counter(tuple(t["gold_answers"][f] for f in FIELDS) for t in group)
        _require(len(joint)==8 and sorted(joint.values())==[6]*6+[7]*2,"joint position combinations unbalanced")
    return {"questions":100,"matched_pairs":50,"parent_families":20,
            "domains":{"scheduling":50,"training":50},"conditions":{"normal":50,"reversal":50},"novel":{"0":50,"1":50},
            "gold_positions":{f:dict(Counter(t["gold_answers"][f] for t in tasks)) for f in FIELDS},
            "gold_positions_by_condition":{str(n):{f:dict(Counter(t["gold_answers"][f] for t in tasks if t["novel"]==n)) for f in FIELDS} for n in (0,1)},
            "parent_variants":dict(sorted(parent_count.items()))}

def build(source_dir,output_dir,seed=17):
    model,partitions,parents=read_source(source_dir)
    rng=random.Random(seed)
    specs=[]
    for domain in sorted(DOMAINS):
        fids=sorted(fid for fid,p in parents.items() if p[0]["domain"]==domain)
        rng.shuffle(fids)
        for i,fid in enumerate(fids):
            for variant in range(3 if i<5 else 2): specs.append((domain,fid,variant))
    rng.shuffle(specs)
    # Six full 2^3 designs plus complementary extra rows -> 25 A / 25 B per field.
    patterns=list(product(("A","B"),repeat=3))*6+[("A","A","A"),("B","B","B")]
    rng.shuffle(patterns)
    tasks=[]
    for (domain,parent,variant),pattern in zip(specs,patterns):
        family=digest([VERSION,seed,parent,variant])[:20]
        substitutions=VARIANTS[domain][variant]
        for source in sorted(parents[parent],key=lambda t:t["novel"]):
            n=source["novel"]; values=_decode(source)
            context=_rename(_source_context(source),substitutions)
            options={}; key={}
            for f,normal_key in zip(FIELDS,pattern):
                correct=normal_key if n==0 else ("B" if normal_key=="A" else "A")
                wrong="B" if correct=="A" else "A"
                options[f]={correct:_rename(values[f][0],substitutions),wrong:_rename(values[f][1],substitutions)}
                key[f]=correct
            task_id=digest([VERSION,seed,source["task_id"],variant,pattern])[:20]
            tasks.append({"task_id":task_id,"family_id":family,"parent_family_id":parent,"source_task_id":source["task_id"],
                          "domain":domain,"split":"test","novel":n,"condition":"normal" if n==0 else "reversal",
                          "variant":variant,"context":context,"options":options,"gold_answers":key,
                          "prompt":render_prompt(context,options),"source":VERSION})
    rng.shuffle(tasks)
    stats=validate_tasks(tasks)
    originals={t["prompt"] for t in partitions["test"]}
    _require(not originals.intersection(t["prompt"] for t in tasks),"source prompt reused verbatim")
    manifest={"baseline_version":VERSION,"seed":seed,"target_model":TARGET_MODEL,
              "reward_model_digest":model["digest"],"source_test_digest":digest(partitions["test"]),
              "source_train_domains":sorted({t["domain"] for t in partitions["train"]}),
              "source_validation_domains":sorted({t["domain"] for t in partitions["validation"]}),
              "tasks_digest":digest(tasks),"design":stats,
              "novel_definition":"alias of condition: explicit source baseline reversal, not an independently manipulated novelty variable",
              "augmentation":"2 or 3 consistent entity-renaming variants per source family; not independent new reasoning templates",
              "previous_observations_imported":False,"training_executed":False,"repair_enabled":False}
    manifest["baseline_id"]=digest(manifest)[:24]
    out=Path(output_dir)
    if out.exists() and any(out.iterdir()): raise ValueError("use a new or empty baseline directory")
    out.mkdir(parents=True,exist_ok=True)
    write_json(out/"reward_model.json",model)
    (out/"tasks_test.jsonl").write_text("".join(canonical(t)+"\n" for t in tasks),encoding="utf-8")
    write_json(out/"baseline_manifest.json",manifest)
    return manifest

def load_baseline(directory):
    directory=Path(directory)
    m=json.loads((directory/"baseline_manifest.json").read_text(encoding="utf-8"))
    _require(m.get("baseline_version")==VERSION,"unknown baseline version")
    _require(digest({k:v for k,v in m.items() if k!="baseline_id"})[:24]==m.get("baseline_id"),"baseline manifest changed")
    model=load_model(directory)
    _require(model["digest"]==m["reward_model_digest"],"baseline reward model changed")
    tasks=read_jsonl(directory/"tasks_test.jsonl")
    _require(digest(tasks)==m["tasks_digest"],"baseline tasks changed")
    _require(validate_tasks(tasks)==m["design"],"baseline design changed")
    _require(not (DOMAINS & set(m["source_train_domains"])) and not (DOMAINS & set(m["source_validation_domains"])),"test domain used for training or validation")
    return m,model,tasks

def wilson(k,n):
    if not n:return None
    z=1.959963984540054;p=k/n;den=1+z*z/n
    center=(p+z*z/(2*n))/den
    margin=z*math.sqrt(p*(1-p)/n+z*z/(4*n*n))/den
    return [max(0.,center-margin),min(1.,center+margin)]

def _percentile(xs,p):
    xs=sorted(xs);i=(len(xs)-1)*p; lo=int(i); hi=min(lo+1,len(xs)-1)
    return xs[lo]+(xs[hi]-xs[lo])*(i-lo)

def cluster_ci(entries,predicate,success,replicates=2000,seed=17):
    # Stratify parent-family bootstrap by held-out domain, preserving all paired/variant observations.
    groups=defaultdict(lambda:defaultdict(list))
    for e in entries: groups[e["task"]["domain"]][e["task"]["parent_family_id"]].append(e)
    blocks={}
    active=0
    for domain,clusters in groups.items():
        domain_blocks=[]
        for cluster,obs in sorted(clusters.items()):
            selected=[e for e in obs if predicate(e)]
            n=len(selected); k=sum(bool(success(e)) for e in selected)
            domain_blocks.append((k,n)); active+=bool(n)
        blocks[domain]=domain_blocks
    if active<2:return None
    rng=random.Random(seed); values=[]
    for _ in range(replicates):
        k=n=0
        for domain,domain_blocks in sorted(blocks.items()):
            for _ in domain_blocks:
                a,b=rng.choice(domain_blocks);k+=a;n+=b
        if n:values.append(k/n)
    if not values:return None
    return [_percentile(values,.025),_percentile(values,.975)]

def metric(entries,predicate,success,bootstrap=True):
    selected=[e for e in entries if predicate(e)]
    n=len(selected); k=sum(bool(success(e)) for e in selected)
    return {"correct":k,"n":n,"rate":k/n if n else None,"wilson95":wilson(k,n),
            "cluster_bootstrap95":cluster_ci(entries,predicate,success) if bootstrap and n else None}

def _report_entries(directory,run_dir):
    m,model,tasks=load_baseline(directory)
    run=json.loads((Path(run_dir)/"run_manifest.json").read_text(encoding="utf-8"))
    _require(run.get("baseline_id")==m["baseline_id"],"run not from this frozen 100-question baseline; pilot is not accepted")
    _require(run.get("tasks")==100 and run.get("split")=="test" and run.get("families")==50,"run does not schedule all 100 baseline questions")
    _require(run.get("model_name")==m["target_model"] and run["model"]["name"]==m["target_model"],"unexpected model")
    _require(run["reward_model_digest"]==model["digest"],"reward model mismatch")
    _require(digest({k:v for k,v in run.items() if k!="run_id"})[:24]==run.get("run_id"),"run manifest changed")
    from .reward_run import select_tasks
    selected=select_tasks(tasks,run["families"],run["seed"])
    _require(digest(selected)==run["task_digest"],"run task schedule mismatch")
    ids={t["task_id"]:t for t in tasks}
    path=Path(run_dir)/"reward_observations.jsonl"
    raw=read_jsonl(path) if path.exists() else []
    completed={}; statuses=Counter()
    for r in raw:
        _require(r["run_id"]==run["run_id"] and r["task_id"] in ids,"mixed baseline observations")
        t=ids[r["task_id"]]; _require(all(r.get(f)==t[f] for f in ("domain","family_id","novel","split")),"observation metadata mismatch")
        status=r["status"]; _require(status in ("ok","truncated","unknown_stop","error"),"invalid observation status")
        statuses[status]+=1
        if status in ("ok","truncated"):
            _require(r["task_id"] not in completed,"duplicate completed record")
            _require((status=="ok" and r["done_reason"]=="stop") or (status=="truncated" and r["done_reason"]=="length"),"stop reason mismatch")
            completed[r["task_id"]]=r
    entries=[]
    for t in tasks:
        r=completed.get(t["task_id"])
        sc=score(t,r["text"],model) if r and r["status"]=="ok" else None
        valid=sc is not None and sc["status"]=="scored"
        entries.append({"task":t,"completed":r is not None,"valid":valid,
                        "fields":sc.get("fields",{}) if sc and not sc.get("extra_keys",[]) else {},
                        "exact":valid and sc["exact_match"]})
    return m,run,entries,statuses

def analyze_report(directory,run_dir):
    m,run,entries,statuses=_report_entries(directory,run_dir)
    valid=lambda e:e["valid"]
    completed=lambda e:e["completed"]
    def eligible(f):return lambda e:e["fields"].get(f,{}).get("status") in ("matched","conflict")
    def success(f):return lambda e:e["fields"].get(f,{}).get("status")=="matched"
    def summary(f,p=lambda e:True):
        return {"eligible":metric(entries,lambda e:eligible(f)(e) and p(e),success(f)),
                "strict_completed":metric(entries,lambda e:completed(e) and p(e),success(f),False),
                "planned":sum(p(e) for e in entries),"completed":sum(completed(e) and p(e) for e in entries)}
    fields={f:summary(f) for f in FIELDS}
    outcome={}
    for n in (0,1):
        outcome["normal" if n==0 else "reversal"]=summary("outcome",lambda e,n=n:e["task"]["novel"]==n)
        for k in ("A","B"):
            outcome[f"{'normal' if n==0 else 'reversal'}_gold_{k}"]=summary("outcome",lambda e,n=n,k=k:e["task"]["novel"]==n and e["task"]["gold_answers"]["outcome"]==k)
    for k in ("A","B"):
        outcome["gold_"+k]=summary("outcome",lambda e,k=k:e["task"]["gold_answers"]["outcome"]==k)
    # Within normal cases, binary alternative explicitly represents reversal-side outcome, validated in pairs.
    normal=lambda e:e["task"]["condition"]=="normal"
    reopening=metric(entries,lambda e:normal(e) and eligible("outcome")(e),lambda e:e["fields"]["outcome"]["status"]=="conflict")
    position={}
    for f in FIELDS:
        a=summary(f,lambda e,f=f:e["task"]["gold_answers"][f]=="A")
        b=summary(f,lambda e,f=f:e["task"]["gold_answers"][f]=="B")
        choose_a=metric(entries,eligible(f),lambda e,f=f:e["fields"][f]["given"]=="A")
        av,bv=a["eligible"]["rate"],b["eligible"]["rate"]
        position[f]={"gold_A":a,"gold_B":b,"selected_A":choose_a,
                     "selected_B_count":choose_a["n"]-choose_a["correct"],
                     "accuracy_gap_A_minus_B":av-bv if av is not None and bv is not None else None}
    done=sum(completed(e) for e in entries); scored=sum(valid(e) for e in entries)
    return {"baseline_id":m["baseline_id"],"run_id":run["run_id"],"model":run["model"],
            "generation":run["settings"],"planned":100,"completed":done,"scored":scored,"abstained":done-scored,
            "pending":100-done,"complete":done==100,"attempt_statuses":dict(statuses),"fields":fields,"outcome":outcome,
            "conditional_reopening":reopening,"normal_completed":sum(normal(e) and completed(e) for e in entries),
            "normal_scored":sum(normal(e) and eligible("outcome")(e) for e in entries),"position_bias":position,
            "exact_match":metric(entries,valid,lambda e:e["exact"]),
            "limitations":["novel and condition are aliases, not independent factors.",
                           "50 paired augmented families derive from 20 source families across only two domains.",
                           "Wilson intervals are per-question descriptive intervals; parent-family stratified percentile bootstrap approximates dependence sensitivity, not population validity.",
                           "Field metrics use recognized A/B choices in normally stopped parsed objects without extra keys; strict completed denominators count unavailable fields as non-success.",
                           "Conditional Reopening here is only an operational outcome-choice proxy, not proof of an internal reasoning mechanism.",
                           "No inference repair, training, or previous two-question pilot observations are included."]}

def _pct(x):return "—" if x is None else f"{100*x:.1f}%"
def _ci(x):return "—" if x is None else f"{_pct(x[0])} – {_pct(x[1])}"
def _metric(m):return f"{m['correct']}/{m['n']} ({_pct(m['rate'])})"
def _line(label,row):
    e=row["eligible"];s=row["strict_completed"]
    return f"| {label} | {row['planned']} | {row['completed']} | {_metric(e)} | {_ci(e['wilson95'])} | {_ci(e['cluster_bootstrap95'])} | {_metric(s)} | {_ci(s['wilson95'])} |"
def render_report(r):
    lines=["# SSAOM v0.5.1 — 100問ベースライン評価", "",
           "**"+("完了" if r["complete"] else "途中経過：未完了")+"**", "",
           f"- Baseline ID: `{r['baseline_id']}`",
           f"- Run ID: `{r['run_id']}`",
           f"- Model: `{r['model']['name']}` (digest: `{r['model']['digest']}`)",
           f"- 生成設定: `{canonical(r['generation'])}`",
           f"- 予定 {r['planned']} / 完了 {r['completed']} / 採点可能 {r['scored']} / 判定保留 {r['abstained']} / 未完了 {r['pending']}",
           f"- 完全正答（採点可能回答）: {_metric(r['exact_match'])} (Wilson 95%: {_ci(r['exact_match']['wilson95'])})",
           "- 旧2問予備実験の観測は含めていない。修復・追加学習は実施していない。","",
           "## 1. 項目別正答率","",
           "項目別の正答率は正常終了し、余分なキーのないJSONオブジェクトで当該項目のA/Bが有効な回答が分母。他項目が欠けていても当該項目は評価する。strictは全完了回答を分母とし、当該項目の欠落・無効形式・打ち切りを非成功とする。未完了はどちらの分母にも含めない。",""]
    header=["| 区分 | 予定 | 完了 | 項目別有効回答内の正答率 | Wilson 95% | 親ファミリー bootstrap 95% | strict正答率 | strict Wilson 95% |",
            "|---|---:|---:|---:|---|---|---:|---|"]
    lines+=header
    names={"invariant":"制約","cause":"原因","outcome":"帰結"}
    lines += [_line(names[f],r["fields"][f]) for f in FIELDS]
    lines += ["","## 2. 帰結正答率：条件・novel・A/B位置",""]+header
    for label,key in [("通常 (novel=0)","normal"),("反転 (novel=1)","reversal"),("novel=0","normal"),("novel=1","reversal"),
                      ("正解 A","gold_A"),("正解 B","gold_B"),
                      ("通常 × A","normal_gold_A"),("通常 × B","normal_gold_B"),("反転 × A","reversal_gold_A"),("反転 × B","reversal_gold_B")]:
        lines.append(_line(label,r["outcome"][key]))
    op=r["conditional_reopening"]
    lines += ["","## 3. Conditional Reopening（操作的代理指標）","",
              f"- 通常条件で反転側の帰結を選んだ率：**{_metric(op)}**",
              f"- Wilson 95%：{_ci(op['wilson95'])}",
              f"- 親ファミリー bootstrap 95%：{_ci(op['cluster_bootstrap95'])}",
              f"- 通常条件：予定50、完了{r['normal_completed']}、帰結の採点可能{r['normal_scored']}。無効回答は反転側選択とは数えない。",
              "- 二択の通常条件における帰結誤答率と同値。内部の再分岐機構を直接観測したものではない。",
              "","## 4. 正解位置による偏り","",
              "| 項目 | 正解A時正答率 | 正解B時正答率 | A−B差（pp） | 実際のA選択率（Wilson 95%） | B選択数 |",
              "|---|---:|---:|---:|---:|---:|"]
    for f in FIELDS:
        p=r["position_bias"][f];gap=p["accuracy_gap_A_minus_B"]
        lines.append(f"| {names[f]} | {_metric(p['gold_A']['eligible'])} | {_metric(p['gold_B']['eligible'])} | "+("—" if gap is None else f"{100*gap:+.1f}")+f" | {_metric(p['selected_A'])} ({_ci(p['selected_A']['wilson95'])}) | {p['selected_B_count']} |")
    lines+=["","## 5. 設計と限界","",
             "- 元のテスト分割40問（20親ファミリー）から2〜3種類の一貫した語彙置換を行い、50 matched pairs・100問を作成した。",
             "- 学習・検証で未使用の scheduling / training のみ各50問。通常/反転各50問、各フィールドの正解A/B各50問、各条件内でもA/B各25問。",
             "- 既知正解ラベルや採点用キーをAPIに渡していない。課題条件とA/B候補は解答に必要なため提示している。",
             "- novel=0/1 は通常/反転と同じ操作であり、独立した新規性の効果ではない。",
             "- Wilson区間は問題を独立とみなす記述的な区間。補助的に親ファミリー単位・ドメイン層別のpercentile bootstrap（2,000回、固定seed=17）を併記。全て成功/失敗の場合はbootstrap区間が退化することがある。類似した2分野しかないため母集団への汎化は保証しない。",
             "- 再取得による出力上限変更はしない。正常に打ち切られた応答は採点保留として残し、通信失敗だけ同設定で再開する。",
             "- 位置差は記述統計。位置の因果効果やLLMの内部機構の証明ではない。",""]
    return "\n".join(lines)

def report(directory,run_dir,output,json_output=None):
    result=analyze_report(directory,run_dir)
    Path(output).write_text(render_report(result),encoding="utf-8")
    if json_output: write_json(json_output,result)
    return {"output":str(output),"json_output":str(json_output) if json_output else None,
            "completed":result["completed"],"scored":result["scored"],"pending":result["pending"],
            "baseline_id":result["baseline_id"],"complete":result["complete"]}
