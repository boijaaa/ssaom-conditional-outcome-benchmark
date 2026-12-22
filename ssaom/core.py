"""Transparent English text diagnostics and user-defined constraint checks."""
from __future__ import annotations
import re
from collections import Counter

PRAISE = frozenset("brilliant ingenious ingenuity masterful genius delicious clever stunning fantastic perfect excellent amazing exquisite flawless".split())
AROUSAL = frozenset("adrenaline exhilarated uncontrollably ecstatic electrifying breathtaking obsessed fixated".split())
STRUCTURE = frozenset("causal causality constraint constraints reversal reversals foreshadowing payoff contradiction consistency coherent coherence trope tropes cliché cliche".split())
PLANNING = re.compile(r"\b(?:next steps?|i (?:will|should|need to|plan to)|factor(?:ing)? this|preserve)\b", re.I)
META_I = re.compile(r"\bI\s+(?:am\s+(?:analy[sz]ing|checking|evaluating|loving|considering|examining)|(?:will|should)\s+(?:write|preserve|analy[sz]e)|(?:think|notice|observe))\b", re.I)
CHAR_I = re.compile(r"\bI\s+(?:have\s+(?:weaponized|betrayed|used|manipulated)|betrayed|used|manipulated)\b|\bmy\s+(?:supposed personal growth|calculated cynicism|guilt)\b", re.I)
NEGATION = frozenset(("not", "never", "no", "isn't", "wasn't", "hardly"))
WORD = re.compile(r"[a-z]+(?:['’][a-z]+)?", re.I)
def tokens(text: str) -> list[str]:
    return [m.group().lower().replace("’", "'") for m in WORD.finditer(text)]

def _hits(words, lexicon):
    return [w for w in words if w in lexicon]

def _ratio(n, d):
    return n / d if d else None

def _repeat(words, n=5):
    grams = Counter(tuple(words[i:i+n]) for i in range(max(0, len(words)-n+1)))
    total = sum(grams.values())
    repeated = sum(count-1 for count in grams.values() if count > 1)
    return {"n": n, "repeat_fraction": _ratio(repeated,total),
            "examples": [{"phrase":" ".join(g),"count":c} for g,c in grams.most_common(5) if c>1]}

def analyze(text: str) -> dict:
    if not isinstance(text,str): raise ValueError("text must be a string")
    words=tokens(text); n=len(words)
    # A hit is an occurrence, not a claim that the author endorses praise.
    praise=_hits(words,PRAISE); arousal=_hits(words,AROUSAL)
    paragraphs=[p.strip() for p in re.split(r"\n\s*\n",text) if p.strip()]
    traces=[]; role_events=[]; prev=None
    for i,p in enumerate(paragraphs,1):
        pw=tokens(p)
        m=bool(META_I.search(p)); c=bool(CHAR_I.search(p))
        role="ambiguous" if m and c else "meta_candidate" if m else "character_candidate" if c else "unknown"
        mode=[]
        if _hits(pw,STRUCTURE): mode.append("structural")
        if _hits(pw,PRAISE): mode.append("evaluative")
        if _hits(pw,AROUSAL): mode.append("affective")
        if c: mode.append("simulative_candidate")
        if PLANNING.search(p): mode.append("planning_candidate")
        if role in ("meta_candidate","character_candidate"):
            if prev is not None and prev[1]!=role:
                role_events.append({"from_paragraph":prev[0],"to_paragraph":i,"from":prev[1],"to":role,
                                    "status":"candidate_shift_not_proven_confusion"})
            prev=(i,role)
        elif role=="ambiguous":
            prev=None  # do not infer across explicit ambiguity
        traces.append({"paragraph":i,"mode_candidates":mode,"role_candidate":role,
                       "praise_hits":_hits(pw,PRAISE),"arousal_hits":_hits(pw,AROUSAL)})
    return {"english_word_count":n, "lexicon_applicable":n>0,
            "praise":{"count":len(praise),"rate":_ratio(len(praise),n),"hits":dict(Counter(praise)),
                      "near_negation_count":sum(w in PRAISE and any(x in NEGATION for x in words[max(0,i-3):i]) for i,w in enumerate(words))},
            "arousal":{"count":len(arousal),"rate":_ratio(len(arousal),n),"hits":dict(Counter(arousal))},
            "structural_vocabulary":{"count":len(_hits(words,STRUCTURE)),"rate":_ratio(len(_hits(words,STRUCTURE)),n)},
            "repetition":_repeat(words),"paragraphs":traces,"role_shift_candidates":role_events,
            "limitations":["English lexical proxies; not semantic quality, true emotion, or internal states.",
                           "Quoted or negated words may count; role patterns are incomplete."]}

def check_constraints(text: str, criteria: list[dict]) -> dict:
    """Explicit regex checks, NOT semantic inference. Missing evidence is not a contradiction."""
    items=[]; seen=set()
    for c in criteria:
        cid=c["id"]
        if cid in seen: raise ValueError(f"duplicate criterion: {cid}")
        seen.add(cid)
        required=c.get("required",[]); forbidden=c.get("forbidden",[])
        if not required and not forbidden: raise ValueError(f"empty criterion: {cid}")
        def match(patterns):
            return [pattern for pattern in patterns if re.search(pattern,text,re.I|re.M)]
        met=match(required); violations=match(forbidden)
        status="violation" if violations else "matched" if len(met)==len(required) else "missing_evidence"
        items.append({"id":cid,"status":status,"matched_patterns":met,"forbidden_matches":violations})
    counts=Counter(i["status"] for i in items)
    return {"items":items,"matched":counts["matched"],"violation":counts["violation"],
            "missing_evidence":counts["missing_evidence"],"total":len(items),
            "coverage":_ratio(counts["matched"],len(items)),
            "method":"explicit_regex_proxy_requires_human_semantic_validation"}

def evaluate(text: str, criteria: list[dict] | None=None) -> dict:
    result=analyze(text)
    if criteria is not None: result["constraints"]=check_constraints(text,criteria)
    return result

def preference_candidates(record: dict) -> dict:
    """Conservative structural ranking. No automatic preference based on praise or emotion."""
    prompt=record["prompt"]; criteria=record["criteria"]; candidates=record["candidates"]
    if not isinstance(prompt,str) or not prompt.strip(): raise ValueError("non-empty prompt required")
    if not criteria: raise ValueError("ranking requires explicit criteria")
    if len(candidates)<2: raise ValueError("at least two candidates required")
    ids=[c["id"] for c in candidates]
    if len(set(ids))!=len(ids): raise ValueError("duplicate candidate id")
    reports=[]
    for c in candidates:
        if not isinstance(c["text"],str) or not c["text"].strip(): raise ValueError("empty candidate")
        reports.append({"id":c["id"],"text":c["text"],"diagnostics":evaluate(c["text"],criteria)})
    # A pair is proposed only for a fully matched candidate versus one with an explicit forbidden-pattern hit.
    good=[r for r in reports if r["diagnostics"]["constraints"]["matched"]==len(criteria)]
    bad=[r for r in reports if r["diagnostics"]["constraints"]["violation"]>0]
    pairs=[{"prompt":prompt,"chosen":g["text"],"rejected":b["text"],
            "chosen_id":g["id"],"rejected_id":b["id"],"review_required":True}
           for g in good for b in bad if g["text"]!=b["text"]]
    return {"id":record.get("id"),"candidates":reports,"proposed_pairs":pairs,
            "policy":"review-required; explicit rule match vs violation; no pair from missing evidence alone"}
