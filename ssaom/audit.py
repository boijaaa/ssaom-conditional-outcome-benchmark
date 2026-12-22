"""Check source diversity of reviewed training exports; no quality guarantee."""
from pathlib import Path
from collections import defaultdict,Counter
import json
from .collect import read_jsonl
from .review import SPLITS

def audit(directory):
    root=Path(directory)
    manifest=json.loads((root/"manifest.json").read_text(encoding="utf-8"))
    rows=read_jsonl(root/"audit.jsonl")
    fam=defaultdict(set)
    for r in rows: fam[r["split"]].add(r["family_id"])
    overlap=any(fam[a]&fam[b] for i,a in enumerate(SPLITS) for b in SPLITS[i+1:])
    checked={}
    for kind in ("sft","dpo"):
        checked[kind]={s:len(read_jsonl(root/f"{kind}_{s}.jsonl")) for s in SPLITS}
        if checked[kind]!=manifest[f"{kind}_by_split"]: raise ValueError("training file counts differ from manifest")
    reasons=[]
    if overlap: reasons.append("family overlap between splits")
    if len(fam["train"])<2: reasons.append("less than two reviewed training families: pipeline pilot only")
    if not fam["validation"] or not fam["test"]: reasons.append("missing reviewed validation/test families")
    return {"counts":checked,"reviewed_families_by_split":{s:len(fam[s]) for s in SPLITS},
            "split_family_overlap":overlap,"source_counts":dict(Counter(r["source"] for r in rows)),
            "warnings":reasons,"generalization_verified":False,
            "note":"Even multiple families and holdouts do not prove sufficient diversity or semantic correctness."}
