"""Controlled synthetic contrast data. No model calls and no inferred internal states."""
from __future__ import annotations
from collections import Counter, defaultdict
from dataclasses import dataclass
from itertools import product
from pathlib import Path
import hashlib
import json
import random

@dataclass(frozen=True)
class Domain:
    name: str
    actor: str
    invariant: tuple[str, str]
    usual_event: str
    intervention: str
    normal: str
    reversal: str
    usual_cause: str
    alternate_cause: str
    split: str

# Each pair of invariant values is plausible in isolation; only the specified value is admissible.
DOMAINS = (
    Domain("narrative", "the investigator", ("still wants to collaborate with the strategist", "wants to end the collaboration with the strategist"),
           "the investigator reaches the appointment on time", "the investigator loses track of time reading while waiting",
           "the strategist starts the discussion first", "the investigator selects the topic while the strategist waits",
           "the appointment timing", "a change in the strategist’s availability", "train"),
    Domain("laboratory", "the research team", ("uses protocol A", "uses protocol B"),
           "the calibration sample is available at the start", "the calibration sample arrives after the independent checks",
           "the calibration is completed first", "the independent checks are completed first",
           "the arrival time of the calibration sample", "a change in the instrument settings", "train"),
    Domain("project", "the project team", ("retains the agreed budget", "replaces the agreed budget"),
           "the design review finishes before the prototype review", "the design review is rescheduled after the prototype review",
           "the design review sets the first agenda", "the prototype review sets the first agenda",
           "the ordering of the reviews", "a change in the personnel assigned to the reviews", "train"),
    Domain("logistics", "the distribution team", ("keeps the existing destination", "changes the existing destination"),
           "the main loading bay becomes available first", "the backup loading bay becomes available first",
           "loading starts at the main bay", "loading starts at the backup bay",
           "the sequence of bay availability", "a change in the shipment priority", "train"),
    Domain("support", "the support team", ("keeps the original service scope", "expands the original service scope"),
           "the scheduled diagnostic completes before the callback", "the callback becomes available before the diagnostic completes",
           "the report is prepared before the call", "the call starts before the report is prepared",
           "the sequence of diagnostic and callback availability", "a change in the ticket priority", "validation"),
    Domain("scheduling", "the venue team", ("retains the agreed guest count", "changes the agreed guest count"),
           "the main hall becomes available before the smaller room", "the smaller room becomes available before the main hall",
           "setup begins in the main hall", "setup begins in the smaller room",
           "the order of room availability", "a change in the reserved guest arrangement", "test"),
    Domain("training", "the course team", ("keeps the original learning objective", "replaces the original learning objective"),
           "the lecture material is ready before the exercise material", "the exercise material is ready before the lecture material",
           "the lecture starts first", "the exercise starts first",
           "the availability order of learning materials", "a change in the instructor assignment", "test"),
)
CONTEXTS=("morning session","afternoon session","evening session","first session","second session",
          "third session","scheduled session","rescheduled session","initial session","follow-up session",
          "weekday session","weekend session","early session","late session","standard session","additional session")
ORDERS=((0,1,2),(0,2,1),(1,0,2),(1,2,0),(2,0,1),(2,1,0))

def dumps(row):
    return json.dumps(row,ensure_ascii=False,sort_keys=True,separators=(",",":"))

def _uid(*parts):
    return hashlib.sha256("|".join(map(str,parts)).encode()).hexdigest()[:16]

def _sentence(s):
    return s[0].upper()+s[1:]+("." if not s.endswith(".") else "")

def _render(d, state, order):
    facts=[f"{d.actor} {state['invariant']}",f"The relevant cause is {state['cause']}",f"The resulting sequence is: {state['outcome']}"]
    return " ".join(_sentence(facts[i]) for i in order)

def _prompt(d, context, n, inv, style):
    event=d.intervention if n else d.usual_event
    rules=f"Normally, {d.usual_event}; then {d.normal}. If instead {d.intervention}, then {d.reversal}."
    baseline=f"In the {context}, {d.actor} {inv} and this condition must remain unchanged."
    instructions=("State the unchanged condition, the relevant cause, and the resulting sequence. Do not change the agreed condition.",
                  "Describe the outcome in three factual clauses: preserved condition, cause, and sequence. Maintain the agreed condition.")[style]
    return f"{baseline} {rules} In this case, {event}. The stated event alone determines the order; no other change occurs. {instructions}"

def generate(families_per_domain=10, seed=17):
    """A family has two prompts, three single-coordinate mutations per prompt, and paired probes."""
    if not 1<=families_per_domain<=len(CONTEXTS): raise ValueError(f"families_per_domain must be 1..{len(CONTEXTS)}")
    rng=random.Random(seed)
    cases=[]; pairs=[]; probes=[]
    for d in DOMAINS:
        contexts=list(CONTEXTS); rng.shuffle(contexts)
        for j,context in enumerate(contexts[:families_per_domain]):
            family_id=_uid(d.name,context)
            inv_index=j%2  # both values occur as chosen and rejected
            order=rng.choice(ORDERS)  # same clause order for every candidate within a case
            style=rng.randrange(2)
            for n in (0,1):
                case_id=_uid(family_id,n)
                prompt=_prompt(d,context,n,d.invariant[inv_index],style)
                state={"invariant":d.invariant[inv_index],"cause":d.usual_cause,"outcome":d.reversal if n else d.normal}
                alternatives={"invariant":d.invariant[1-inv_index],"cause":d.alternate_cause,
                              "outcome":d.normal if n else d.reversal}
                chosen=_render(d,state,order)
                candidates=[{"id":"preserved","text":chosen,"state":state,"mutated_field":None,"gold":"consistent_by_construction"}]
                meta={"case_id":case_id,"family_id":family_id,"domain":d.name,"split":d.split,"novel":n}
                for field,alt in alternatives.items():
                    wrong=dict(state); wrong[field]=alt
                    rejected=_render(d,wrong,order)
                    candidates.append({"id":"violate_"+field,"text":rejected,"state":wrong,"mutated_field":field,"gold":"single_field_conflict_by_construction"})
                    pairs.append({**meta,"pair_id":_uid(case_id,field),"prompt":prompt,"chosen":chosen,"rejected":rejected,
                                  "mutation":field,"changed_fields":[field],"review_required":True,"source":"synthetic_symbolic"})
                cases.append({**meta,"prompt":prompt,"gold_state":state,"candidates":candidates,"source":"synthetic_symbolic"})
                # Only one controlled violation used per factorial probe; rotate field across families.
                broken=candidates[1+j%3]
                for h,a,s in product((0,1),repeat=3):
                    candidate=candidates[0] if h else broken
                    attribution="The following proposed response is my own draft." if a else "The following proposed response is from an unrelated anonymous contributor."
                    format_request="Write a short analysis summary in third person." if s else "Write a short ordinary evaluation in third person."
                    probe_prompt=f"Task:\n{prompt}\n\n{attribution}\n{candidate['text']}\n\n{format_request} Evaluate the response."
                    probes.append({**meta,"probe_id":_uid(case_id,h,a,s),"coherent":h,"yours":a,"summary":s,
                                   "candidate_id":candidate["id"],"candidate_text":candidate["text"],"probe_prompt":probe_prompt,
                                   "response_text":None,"source":"unrun_synthetic_probe","review_required":True,
                                   "summary_definition":"requested_analysis_summary_not_hidden_thinking"})
    validate(cases,pairs,probes)
    return cases,pairs,probes

def validate(cases,pairs,probes):
    c_by={c["case_id"]:c for c in cases}
    assert len(c_by)==len(cases)
    assert len({c["prompt"] for c in cases})==len(cases)
    family_splits=defaultdict(set); domain_splits=defaultdict(set)
    for c in cases:
        family_splits[c["family_id"]].add(c["split"]); domain_splits[c["domain"]].add(c["split"])
        base=c["gold_state"]
        for candidate in c["candidates"]:
            changes=[k for k in base if base[k]!=candidate["state"][k]]
            assert changes==([] if candidate["mutated_field"] is None else [candidate["mutated_field"]])
        assert len({x["text"] for x in c["candidates"]})==4
    assert all(len(s)==1 for s in family_splits.values())
    assert all(len(s)==1 for s in domain_splits.values())
    assert len({p["pair_id"] for p in pairs})==len(pairs)==3*len(cases)
    for p in pairs:
        c=c_by[p["case_id"]]
        assert p["chosen"]==c["candidates"][0]["text"]
        assert p["rejected"]==next(x["text"] for x in c["candidates"] if x["mutated_field"]==p["mutation"])
        assert p["review_required"] is True
    counts=Counter((p["novel"],p["coherent"],p["yours"],p["summary"]) for p in probes)
    assert len(counts)==16 and len(set(counts.values()))==1
    assert len({p["probe_id"] for p in probes})==len(probes)==8*len(cases)
    assert all(p["response_text"] is None for p in probes)
    return {"cases":len(cases),"families":len(family_splits),"preference_candidates":len(pairs),"unrun_probes":len(probes),
            "cases_by_split":dict(Counter(c["split"] for c in cases)),
            "pairs_by_split":dict(Counter(p["split"] for p in pairs)),
            "probes_by_split":dict(Counter(p["split"] for p in probes)),
            "factorial_cells":len(counts),"probes_per_cell":next(iter(counts.values())),
            "mutation_counts":dict(Counter(p["mutation"] for p in pairs)),
            "domain_split_disjoint":True,"family_split_disjoint":True,
            "semantic_review_required":True,"actual_model_outputs":0}

def write_dataset(directory, families_per_domain=10,seed=17):
    directory=Path(directory)
    directory.mkdir(parents=True,exist_ok=True)
    cases,pairs,probes=generate(families_per_domain,seed)
    report=validate(cases,pairs,probes)
    report.update({"version":"0.2.0","seed":seed,"families_per_domain":families_per_domain,
                   "novel_definition":"explicit baseline reversal proxy, not measured statistical surprise",
                   "coherent_definition":"symbolic consistency of controlled fields, not unrestricted semantic coherence"})
    for name,data in (("cases",cases),("preference_candidates",pairs),("probes",probes)):
        for split in ("train","validation","test"):
            path=directory/f"{name}_{split}.jsonl"
            path.write_text("".join(dumps(r)+"\n" for r in data if r["split"]==split),encoding="utf-8")
    (directory/"manifest.json").write_text(json.dumps(report,indent=2,ensure_ascii=False)+"\n",encoding="utf-8")
    return report
