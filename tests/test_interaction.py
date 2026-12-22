"""Synthetic fixtures only; no empirical inference is executed."""
from pathlib import Path
from collections import Counter, defaultdict
import itertools
import copy
import json
import tempfile
import unittest
from ssaom import interaction as x, diagnostic as d
from ssaom.collect import canonical, read_jsonl
from ssaom.review import FIELDS
from test_diagnostic import MockClient

ROOT=Path(__file__).resolve().parents[1]/"examples"
DATA=ROOT/"interaction-test-384"

class InteractionMock(MockClient):
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt];ans=dict(t["gold_answers"])
        # All outcomes correct except legacy+negated+normal (one eighth).
        if t["syntax_cell"]=="L" and t["scope"]=="negated" and t["condition"]=="normal":
            ans["outcome"]=d.flip(ans["outcome"])
        self.calls.append((t["baseline_task_id"],seed))
        return {"response_text":canonical(ans),"done_reason":"stop"}

class InvalidMock(InteractionMock):
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt]
        if t["task_id"]==self.first:return {"response_text":"no valid choice","done_reason":"stop"}
        return super().generate(model,prompt,settings,seed)

class Interaction(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man,cls.model,cls.tasks=x.load(DATA);cls.specs=read_jsonl(DATA/"families.jsonl")
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.out=self.root/"run"
    def tearDown(self):self.tmp.cleanup()
    def mock_run(self,**kw):
        return x.run(DATA,self.out,"test:mock",client=InteractionMock(self.tasks),progress=False,**kw)
    def test_design_and_roles(self):
        self.assertEqual(x.validate(self.tasks,self.specs)["questions"],384)
        groups=defaultdict(list)
        for t in self.tasks:groups[t["baseline_task_id"]].append(t)
        self.assertEqual(len(groups),24)
        for rows in groups.values():
            self.assertEqual(len(rows),16)
            self.assertEqual(Counter(t["condition"] for t in rows),{"normal":8,"reversal":8})
            self.assertTrue(all(t["gold_answers"]==rows[0]["gold_answers"] and t["options"]==rows[0]["options"] and t["facts"]==rows[0]["facts"] for t in rows))
            self.assertEqual(len({d.generation_seed(t,17) for t in rows}),1)
    def test_independent_boolean_gold(self):
        specs={s["family_id"]:s for s in self.specs}
        for t in self.tasks:
            a,b=t["facts"]["bits"];s=specs[t["family_id"]]
            truth=(a and b) if s["logic_kind"]=="and" else (a != b)
            self.assertEqual(truth,t["current_truth"])
            self.assertEqual(t["options"]["outcome"][t["gold_answers"]["outcome"]],s["true_outcome"] if truth else s["false_outcome"])
            self.assertNotIn("gold_answers",t["prompt"])
        for s in self.specs:
            for truth in (False,True):
                self.assertEqual(x.predicate_text(s,truth,"negated"),"it is not the case that "+x.predicate_text(s,not truth,"direct"))
            for bits in itertools.product((False,True),repeat=2):
                a,b=bits
                positive=(a and b) if s["logic_kind"]=="and" else a!=b
                negative=(not a or not b) if s["logic_kind"]=="and" else a==b
                self.assertEqual(positive,not negative)
                self.assertEqual(x.predicate(s["logic_kind"],bits),positive)
    def test_rule_order_is_only_swap(self):
        for s in self.specs:
            a=x.make_task(s,"I","negated","normal_first",True,False)
            b=x.make_task(s,"I","negated","exception_first",True,False)
            start=a["context"].index("Normally,");end=a["context"].index(" In this case,")
            normal,alternative=a["context"][start:end].split(" If instead ")
            self.assertEqual(b["context"],a["context"][:start]+"If instead "+alternative+" "+normal+a["context"][end:])
            self.assertEqual(a["gold_answers"],b["gold_answers"])
    def test_rebuild(self):
        p=self.root/"new";self.assertEqual(x.build(ROOT/"generalization-test-400",p),self.man)
        for f in DATA.iterdir():self.assertEqual(f.read_bytes(),(p/f.name).read_bytes())
    def test_mutation_rejected(self):
        rows=copy.deepcopy(self.tasks);rows[0]["normal_truth"]=not rows[0]["normal_truth"]
        with self.assertRaises(ValueError):x.validate(rows,self.specs)
    def test_dry_run(self):
        r=x.run(DATA,self.out,"test:mock",dry_run=True);self.assertEqual(r["tasks"],384);self.assertFalse(self.out.exists())
    def test_planted_interaction(self):
        self.mock_run();r=x.report(DATA,self.out,self.root/"report.md",self.root/"report.json")
        self.assertEqual(r["source"],"injected_test_client")
        self.assertTrue(r["complete"]);self.assertEqual(r["overall"]["fields"]["outcome"]["eligible"]["correct"],336)
        c=r["contrasts"]
        self.assertEqual(c["if_minus_legacy"]["effect"],.25)
        self.assertEqual(c["if_minus_legacy/scope=direct"]["effect"],0)
        self.assertEqual(c["if_minus_legacy/scope=negated"]["effect"],.5)
        self.assertEqual(c["syntax_x_scope"]["effect"],.5)
        self.assertEqual(c["syntax_x_role"]["effect"],-.5)
        self.assertEqual(c["syntax_x_order"]["effect"],0)
        self.assertEqual(c["if_minus_legacy"]["matched_blocks"],12)
        self.assertEqual(c,r["strict_completed_contrasts"])
        self.assertEqual(json.loads((self.root/"report.json").read_text()),r)
        self.assertEqual(len(r["family_outcomes"]),12)
    def test_ineligible_strict_sensitivity(self):
        client=InvalidMock(self.tasks);client.first=self.tasks[0]["task_id"]
        x.run(DATA,self.out,"test:mock",client=client,progress=False)
        r=x.analyze(DATA,self.out)
        self.assertEqual(r["contrasts"]["if_minus_legacy"]["matched_blocks"],11)
        self.assertEqual(r["strict_completed_contrasts"]["if_minus_legacy"]["matched_blocks"],12)
        self.assertEqual(r["overall"]["fields"]["outcome"]["eligible"]["n"],383)
    def test_resume_partial(self):
        self.mock_run(max_new=4);self.mock_run(max_new=3)
        r=x.analyze(DATA,self.out);self.assertFalse(r["complete"]);self.assertEqual(r["completed"],7)
        self.assertIsNone(r["contrasts"]["if_minus_legacy"]["effect"])
        self.assertIsNone(r["strict_completed_contrasts"]["if_minus_legacy"]["effect"])
        with self.assertRaises(ValueError):self.mock_run(seed=99,max_new=1)

if __name__=="__main__":unittest.main()
