"""Frozen fixture and planted-response tests, never real model inference."""
from pathlib import Path
from collections import Counter, defaultdict
import copy
import json
import tempfile
import unittest
from ssaom import salience as s, interaction as i, diagnostic as d
from ssaom.collect import read_jsonl, canonical
from ssaom.review import FIELDS
from test_diagnostic import MockClient

ROOT=Path(__file__).resolve().parents[1]/"examples"
DATA=ROOT/"salience-test-480"
SOURCE=ROOT/"interaction-test-384"

class PlantedMock(MockClient):
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt];choices=dict(t["gold_answers"])
        # The instead marker forces the exception choice on normal tasks;
        # when normal marker absent, everything else stays correct.
        if t["condition"]=="normal" and t["instead"]:
            choices["outcome"]=d.flip(choices["outcome"])
        self.calls.append((t["baseline_task_id"],seed))
        return {"response_text":canonical(choices),"done_reason":"stop"}

class ScopeMock(MockClient):
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt];choices=dict(t["gold_answers"])
        if t["condition"]=="normal" and t["normal_negated"]:
            choices["outcome"]=d.flip(choices["outcome"])
        return {"response_text":canonical(choices),"done_reason":"stop"}

class InvalidMock(PlantedMock):
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt]
        if t["task_id"]==self.first:return {"response_text":"invalid","done_reason":"stop"}
        return super().generate(model,prompt,settings,seed)

class Salience(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man,cls.model,cls.tasks=s.load(DATA)
        cls.specs=read_jsonl(DATA/"families.jsonl")
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.out=self.root/"run"
    def tearDown(self):self.tmp.cleanup()
    def run_mock(self,client=None,**kw):
        return s.run(DATA,self.out,"test:mock",client=client or PlantedMock(self.tasks),progress=False,**kw)
    def test_design(self):
        v=s.validate(self.tasks,self.specs)
        self.assertEqual((v["questions"],v["marker_panel_questions"],v["scope_panel_questions"],v["shared_questions"]),(480,384,192,96))
        self.assertEqual(len(s.CELLS),40)
        for c in s.CELLS:
            rows=[t for t in self.tasks if s.cell_key(t)==c]
            self.assertEqual(Counter(t["normal_truth"] for t in rows),{False:6,True:6})
            for f in FIELDS:self.assertEqual(Counter(t["gold_answers"][f] for t in rows),{"A":6,"B":6})
    def test_anchors_and_seed(self):
        old={t["task_id"]:t for t in i.load(SOURCE)[2]}
        anchors=[t for t in self.tasks if t["anchor_task_id"]]
        self.assertEqual(len(anchors),96)
        for t in anchors:
            a=old[t["anchor_task_id"]]
            self.assertEqual(t["prompt"],a["prompt"]);self.assertEqual(d.generation_seed(t,17),d.generation_seed(a,17))
        groups=defaultdict(list)
        for t in self.tasks:groups[t["baseline_task_id"]].append(t)
        self.assertEqual(len(groups),24)
        for rows in groups.values():
            self.assertEqual(len(rows),20)
            for t in rows:
                for key in ("facts","options","gold_answers","condition","normal_truth","current_truth"):
                    self.assertEqual(t[key],rows[0][key])
    def test_marker_individual_removal(self):
        spec=self.specs[0];nt=s.assignments(self.specs)[spec["family_id"]]
        for n,a in ((True,False),(False,True),(False,False)):
            t=s.make_task(spec,nt,(n,a,False,False,"normal_first","normal"))
            anchor=s.make_task(spec,nt,(True,True,False,False,"normal_first","normal"))
            context=anchor["context"]
            if not n:context=context.replace("Normally, if ","If ",1)
            if not a:context=context.replace("If instead ","If ",1)
            self.assertEqual(context,t["context"])
    def test_scope_individual_change(self):
        for spec in self.specs:
            nt=s.assignments(self.specs)[spec["family_id"]]
            for nn,an in ((True,False),(False,True),(True,True)):
                t=s.make_task(spec,nt,(True,True,nn,an,"normal_first","normal"))
                base=s.make_task(spec,nt,(True,True,False,False,"normal_first","normal"))
                ctx=base["context"]
                if nn:ctx=ctx.replace("Normally, if "+i.predicate_text(spec,nt,"direct"),"Normally, if "+i.predicate_text(spec,nt,"negated"),1)
                if an:ctx=ctx.replace("If instead "+i.predicate_text(spec,not nt,"direct"),"If instead "+i.predicate_text(spec,not nt,"negated"),1)
                self.assertEqual(ctx,t["context"])
    def test_rebuild_and_tampering(self):
        data=self.root/"data";self.assertEqual(s.build(SOURCE,data),self.man)
        for f in DATA.iterdir():self.assertEqual(f.read_bytes(),(data/f.name).read_bytes())
        rows=copy.deepcopy(self.tasks);rows[0]["normal_negated"]=True
        with self.assertRaises(ValueError):s.validate(rows,self.specs)
    def test_marker_planted(self):
        self.run_mock();r=s.report(DATA,self.out,self.root/"report.md",self.root/"report.json")
        self.assertTrue(r["complete"]);self.assertEqual(r["source"],"injected_test_client")
        marker=r["panels"]["marker"];scope=r["panels"]["scope"]
        self.assertEqual(marker["outcome_contrasts"]["instead"]["effect"],-.5)
        self.assertEqual(marker["exception_selection_contrasts"]["instead"]["effect"],.5)
        self.assertEqual(marker["outcome_contrasts"]["normally"]["effect"],0)
        self.assertEqual(marker["outcome_contrasts"]["instead_x_condition"]["effect"],1)
        self.assertEqual(scope["outcome_contrasts"]["normal_negated"]["effect"],0)
        self.assertEqual(marker["outcome_contrasts"],marker["strict_completed_contrasts"])
        self.assertEqual(r,json.loads((self.root/"report.json").read_text()))
        self.assertEqual(len(r["marker_cells"]),32);self.assertEqual(len(r["scope_cells"]),16)
    def test_scope_planted(self):
        self.run_mock(ScopeMock(self.tasks));r=s.analyze(DATA,self.out)
        scope=r["panels"]["scope"]
        self.assertEqual(scope["outcome_contrasts"]["normal_negated"]["effect"],-.5)
        self.assertEqual(scope["outcome_contrasts"]["exception_negated"]["effect"],0)
        self.assertEqual(scope["outcome_contrasts"]["normal_only_minus_exception_only"]["effect"],-.5)
        self.assertEqual(scope["exception_selection_contrasts"]["normal_negated"]["effect"],.5)
    def test_panel_specific_cohort(self):
        client=InvalidMock(self.tasks)
        client.first=next(t["task_id"] for t in self.tasks if t["scope_panel"] and not t["marker_panel"])
        self.run_mock(client);r=s.analyze(DATA,self.out)
        self.assertEqual(r["panels"]["marker"]["outcome_contrasts"]["instead"]["matched_blocks"],12)
        self.assertEqual(r["panels"]["scope"]["outcome_contrasts"]["normal_negated"]["matched_blocks"],11)
        self.assertEqual(r["panels"]["scope"]["strict_completed_contrasts"]["normal_negated"]["matched_blocks"],12)
    def test_dry_run_and_partial_resume(self):
        self.assertEqual(s.run(DATA,self.out,"test:mock",dry_run=True)["tasks"],480)
        self.assertFalse(self.out.exists())
        self.run_mock(max_new=4);self.run_mock(max_new=3)
        r=s.analyze(DATA,self.out);self.assertFalse(r["complete"]);self.assertEqual(r["completed"],7)
        self.assertIsNone(r["panels"]["marker"]["outcome_contrasts"]["instead"]["effect"])
        with self.assertRaises(ValueError):self.run_mock(max_new=1,seed=18)

if __name__=="__main__":unittest.main()
