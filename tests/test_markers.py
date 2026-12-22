"""Synthetic fixtures only; no empirical LLM results."""
import copy
import json
import tempfile
import unittest
from pathlib import Path

from ssaom import diagnostic as d, framing as f, markers as m
from ssaom.collect import canonical
from test_diagnostic import MockClient

ROOT=Path(__file__).resolve().parents[1]/"examples"
NEUTRAL=ROOT/"framing-test-400"
DATA=ROOT/"markers-test-1200"

class MarkerMock(MockClient):
    def __init__(self,tasks,harm):
        super().__init__(tasks);self.harm=harm
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt]
        answer=dict(t["gold_answers"])
        if t["condition"]=="normal" and self.harm(t):
            answer["outcome"]=d.flip(answer["outcome"])
        return {"response_text":canonical(answer),"done_reason":"stop"}

class Markers(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man,cls.reward,cls.tasks=m.load(DATA)
        cls.neutral_man,_,cls.neutral=f.load(NEUTRAL)
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.root=Path(self.temp.name)
        self.old=self.root/"neutral";self.new=self.root/"markers"
    def tearDown(self):self.temp.cleanup()
    def neutral_run(self,**kwargs):
        return f.run(NEUTRAL,self.old,"test:mock",client=MockClient(self.neutral),progress=False,**kwargs)
    def marker_run(self,harm=lambda t:False,**kwargs):
        return m.run(DATA,self.new,"test:mock",client=MarkerMock(self.tasks,harm),progress=False,**kwargs)
    def comparison(self,scope="pilot"):
        return m.compare(DATA,self.new,NEUTRAL,self.old,scope)
    def test_exact_reconstruction(self):
        recovered,design=m.validate(self.tasks)
        self.assertEqual(recovered,self.neutral)
        self.assertEqual(design,self.neutral_man["design"])
        for t in self.tasks:
            base=m.reconstruct(t)
            self.assertEqual(t["options"],base["options"])
            self.assertEqual(t["gold_answers"],base["gold_answers"])
            self.assertEqual(t["context"].split(" In this case, ")[1],base["context"].split(" In this case, ")[1])
            self.assertEqual("Normally, if " in t["context"],bool(t["normally_marker"]))
            self.assertEqual("If instead " in t["context"],bool(t["instead_marker"]))
    def test_deterministic_build(self):
        self.assertEqual(m.build(NEUTRAL,self.root/"rebuilt"),self.man)
        for p in DATA.iterdir():
            self.assertEqual(p.read_bytes(),(self.root/"rebuilt"/p.name).read_bytes())
    def test_pilot_schedule_first(self):
        ordered=d.schedule(self.tasks,17)
        self.assertEqual(len(ordered),1200)
        self.assertTrue(all(t["pilot"] for t in ordered[:300]))
        self.assertFalse(any(t["pilot"] for t in ordered[300:]))
        self.assertEqual({x["marker_cell"] for x in ordered[:300]},set(m.NEW_CELLS))
        for t in ordered:
            self.assertEqual(d.generation_seed(t,17),d.generation_seed(m.reconstruct(t),17))
    def test_mutated_row_rejected(self):
        bad=copy.deepcopy(self.tasks);bad[0]["normally_marker"]=0
        with self.assertRaises(ValueError):m.validate(bad)
    def test_dry_run(self):
        r=m.run(DATA,self.new,"test:mock",dry_run=True)
        self.assertEqual(r["pilot_tasks"],300);self.assertEqual(r["scope_scheduled"],300)
        self.assertFalse(self.new.exists())
    def test_resume_pilot_boundary(self):
        self.assertEqual(self.marker_run(max_new=12)["completed"],12)
        r=self.marker_run()
        self.assertEqual(r["completed"],300);self.assertEqual(r["scope_remaining"],0)
        self.assertEqual(self.marker_run()["new_responses"],0)
        self.assertEqual(self.marker_run(scope="full",max_new=5)["completed"],305)
    def test_normally_only_effect(self):
        self.neutral_run();self.marker_run(lambda t:t["normally_marker"]==1)
        r=self.comparison()
        self.assertTrue(r["complete"])
        self.assertEqual(r["source"],"injected_test_client")
        c=r["contrasts"]
        self.assertEqual(c["normal/normally_main"]["effect"],-1)
        self.assertEqual(c["normal/instead_main"]["effect"],0)
        self.assertEqual(c["normal/interaction"]["effect"],0)
        self.assertEqual(c["normal/normally_main"]["matched_blocks"],50)
        self.assertEqual(r["transitions_vs_D"]["A"]["outcome"]["normal"]["correct_to_wrong"],50)
        self.assertEqual(r["transitions_vs_D"]["C"]["outcome"]["normal"]["reference_accuracy"],1)
    def test_instead_only_effect(self):
        self.neutral_run();self.marker_run(lambda t:t["instead_marker"]==1)
        r=self.comparison()
        self.assertEqual(r["contrasts"]["normal/normally_main"]["effect"],0)
        self.assertEqual(r["contrasts"]["normal/instead_main"]["effect"],-1)
        self.assertEqual(r["contrasts"]["normal/interaction"]["effect"],0)
    def test_both_marker_interaction(self):
        self.neutral_run();self.marker_run(lambda t:t["marker_cell"]=="A")
        r=self.comparison()
        self.assertEqual(r["contrasts"]["normal/normally_main"]["effect"],-.5)
        self.assertEqual(r["contrasts"]["normal/instead_main"]["effect"],-.5)
        self.assertEqual(r["contrasts"]["normal/interaction"]["effect"],-1)
        self.assertEqual(r["contrasts"]["normal/normally_only_vs_D"]["effect"],0)
        self.assertEqual(r["contrasts"]["normal/instead_only_vs_D"]["effect"],0)
    def test_full_scope(self):
        self.neutral_run();self.marker_run(lambda t:t["marker_cell"]=="C",scope="full")
        r=self.comparison("full")
        self.assertTrue(r["complete"])
        self.assertEqual(r["completed_new"],1200)
        self.assertEqual(r["completed_reference"],400)
        self.assertEqual(r["contrasts"]["normal/instead_only_vs_D"]["effect"],-1)
        self.assertEqual(r["contrasts"]["normal/instead_only_vs_D"]["matched_blocks"],50)
        self.assertEqual(r["transitions_vs_D"]["C"]["outcome"]["normal"]["correct_to_wrong"],200)
        self.assertEqual(len(r["cells"]),32)
    def test_incomplete_scope_not_imputed(self):
        self.neutral_run();self.marker_run(max_new=1)
        r=self.comparison()
        self.assertFalse(r["complete"])
        self.assertEqual(r["completed_new"],1)
        self.assertIsNone(r["contrasts"]["normal/interaction"]["effect"])
        self.assertEqual(r["contrasts"]["normal/interaction"]["matched_blocks"],0)
    def test_reject_seed_mismatch(self):
        self.neutral_run(max_new=1);self.marker_run(max_new=1,seed=19)
        with self.assertRaisesRegex(ValueError,"seed"):self.comparison()
    def test_render(self):
        self.neutral_run(max_new=1);self.marker_run(max_new=1)
        r=m.report(DATA,self.new,NEUTRAL,self.old,self.root/"report.md",self.root/"report.json")
        self.assertIn("INCOMPLETE",(self.root/"report.md").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((self.root/"report.json").read_text()),r)
    def test_pilot_not_full(self):
        self.neutral_run();self.marker_run()
        r=self.comparison("full")
        self.assertFalse(r["complete"])
        self.assertEqual(r["completed_new"],300)
        self.assertEqual(r["contrasts"]["normal/normally_main"]["matched_blocks"],0)

if __name__=="__main__":unittest.main()
