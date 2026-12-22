"""Test-only synthetic response patterns, never empirical benchmark results."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from ssaom import diagnostic as d, framing as f, markers as m, syntax as s
from ssaom.collect import canonical
from test_diagnostic import MockClient

ROOT=Path(__file__).resolve().parents[1]/"examples"
SOURCE=ROOT/"framing-test-400"
DATA=ROOT/"syntax-test-400"

class SyntaxMock(MockClient):
    def __init__(self,tasks,fail_levels):
        super().__init__(tasks);self.fail_levels=set(fail_levels)
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt]
        ans=dict(t["gold_answers"])
        if t["condition"]=="normal" and t["syntax_cell"] in self.fail_levels:
            ans["outcome"]=d.flip(ans["outcome"])
        self.calls.append((t["baseline_task_id"],seed))
        return {"response_text":canonical(ans),"done_reason":"stop"}

class Syntax(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man,cls.reward,cls.tasks=s.load(DATA)
        _,_,neutral=f.load(SOURCE)
        cls.bases=[t for t in neutral if m.is_pilot(t)]
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name);self.out=self.root/"run"
    def tearDown(self):self.temp.cleanup()
    def run_mock(self,fail_levels=(),**kwargs):
        client=SyntaxMock(self.tasks,fail_levels)
        r=s.run(DATA,self.out,"test:mock",client=client,progress=False,**kwargs)
        return r,client
    def test_exact_anchors(self):
        bases,design=s.validate(self.tasks)
        self.assertEqual(bases,self.bases)
        self.assertEqual(design["questions"],400)
        for base in bases:
            self.assertEqual(s.variant(base,"L")["prompt"],f.reconstruct(base)["prompt"])
            self.assertEqual(s.variant(base,"I")["prompt"],m.variant(base,"A")["prompt"])
    def test_only_rule_edited(self):
        for t in self.tasks:
            base=s.reconstruct(t)
            self.assertEqual(t["options"],base["options"])
            self.assertEqual(t["gold_answers"],base["gold_answers"])
            self.assertEqual(t["context"].split(" In this case, ")[1],base["context"].split(" In this case, ")[1])
            self.assertEqual(t["context"].split("If instead ")[1],f.reconstruct(base)["context"].split("If instead ")[1])
            self.assertEqual(d.generation_seed(t,17),d.generation_seed(base,17))
    def test_deterministic_build(self):
        self.assertEqual(s.build(SOURCE,self.root/"rebuilt"),self.man)
        for p in DATA.iterdir():
            self.assertEqual(p.read_bytes(),(self.root/"rebuilt"/p.name).read_bytes())
    def test_mutation_rejected(self):
        bad=copy.deepcopy(self.tasks);bad[0]["options"]["outcome"]["A"]+=" extra"
        with self.assertRaises(ValueError):s.validate(bad)
    def test_corrupt_data_rejected(self):
        new=self.root/"rebuilt";s.build(SOURCE,new)
        p=new/"tasks_test.jsonl";p.write_text(p.read_text().replace("Normally","Usually",1))
        with self.assertRaises(ValueError):s.load(new)
    def test_fresh_interleaved_schedule(self):
        ordered=d.schedule(self.tasks,17)
        self.assertEqual(len(ordered),400)
        self.assertEqual(set(t["syntax_cell"] for t in ordered[:20]),set(s.LEVELS))
        self.assertEqual(len({t["task_id"] for t in ordered}),400)
        self.assertTrue(all(t["source"]==s.VERSION for t in ordered))
    def test_dry_run(self):
        r=s.run(DATA,self.out,"test:mock",dry_run=True)
        self.assertEqual(r["tasks"],400);self.assertFalse(self.out.exists())
    def test_resume(self):
        r,_=self.run_mock(max_new=7);self.assertEqual(r["completed"],7)
        r,_=self.run_mock(max_new=2);self.assertEqual(r["completed"],9)
        with self.assertRaises(ValueError):self.run_mock(seed=19,max_new=1)
        self.assertFalse(s.analyze(DATA,self.out)["complete"])
    def test_explicit_condition_hypothesis(self):
        self.run_mock(("L","P"))
        r=s.analyze(DATA,self.out)
        self.assertTrue(r["complete"])
        self.assertEqual(r["source"],"injected_test_client")
        c=r["contrasts"]
        self.assertEqual(c["normal/if_minus_legacy"]["effect"],1)
        self.assertEqual(c["normal/period_minus_legacy"]["effect"],0)
        self.assertEqual(c["normal/when_minus_if"]["effect"],0)
        self.assertEqual(c["normal/if_minus_legacy"]["matched_blocks"],50)
        self.assertEqual(c["reversal/if_minus_legacy"]["effect"],0)
        self.assertEqual(r["transitions"]["if_minus_legacy"]["outcome"]["normal"]["wrong_to_correct"],50)
    def test_punctuation_hypothesis(self):
        self.run_mock(("L",))
        c=s.analyze(DATA,self.out)["contrasts"]
        self.assertEqual(c["normal/period_minus_legacy"]["effect"],1)
        self.assertEqual(c["normal/if_minus_period"]["effect"],0)
    def test_if_specific_hypothesis(self):
        self.run_mock(("L","P","W"))
        c=s.analyze(DATA,self.out)["contrasts"]
        self.assertEqual(c["normal/when_minus_if"]["effect"],-1)
        self.assertEqual(c["normal/if_minus_legacy"]["effect"],1)
    def test_no_imputation(self):
        self.run_mock(max_new=1)
        r=s.analyze(DATA,self.out)
        self.assertFalse(r["complete"])
        self.assertEqual(r["completed"],1)
        self.assertIsNone(r["contrasts"]["normal/if_minus_legacy"]["effect"])
        self.assertEqual(r["contrasts"]["normal/if_minus_legacy"]["matched_blocks"],0)
    def test_report(self):
        self.run_mock(max_new=1)
        r=s.report(DATA,self.out,self.root/"report.md",self.root/"report.json")
        self.assertIn("INCOMPLETE",(self.root/"report.md").read_text())
        self.assertEqual(json.loads((self.root/"report.json").read_text()),r)

if __name__=="__main__":unittest.main()
