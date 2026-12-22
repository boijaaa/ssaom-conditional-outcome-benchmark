"""Injected fixtures only; these are not empirical LLM observations."""
from pathlib import Path
import copy
import json
import tempfile
import unittest

from ssaom import diagnostic as d, framing as f
from ssaom.collect import canonical
from test_diagnostic import MockClient

ROOT=Path(__file__).resolve().parents[1]/"examples"
LEGACY=ROOT/"diagnostic-test-400"
DATA=ROOT/"framing-test-400"

class Framing(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man,cls.model,cls.tasks=f.load(DATA)
        cls.legacy_man,_,cls.legacy=d.load(LEGACY)
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory()
        self.root=Path(self.temp.name)
        self.old=self.root/"old";self.new=self.root/"new"
    def tearDown(self):
        self.temp.cleanup()
    def run_old(self,mode="reversal",**kw):
        return d.run(LEGACY,self.old,"test:mock",client=MockClient(self.legacy,mode),progress=False,**kw)
    def run_new(self,mode="correct",**kw):
        return f.run(DATA,self.new,"test:mock",client=MockClient(self.tasks,mode),progress=False,**kw)
    def comparison(self):
        return f.compare(DATA,self.new,LEGACY,self.old)
    def test_exact_legacy_reconstruction(self):
        reconstructed,design=f.validate(self.tasks)
        self.assertEqual(reconstructed,self.legacy)
        self.assertEqual(design,self.legacy_man["design"])
        for a,b in zip(self.legacy,self.tasks):
            self.assertEqual(a["task_id"],b["legacy_task_id"])
            self.assertEqual(a["options"],b["options"])
            self.assertEqual(a["gold_answers"],b["gold_answers"])
            self.assertEqual(a["context"].split(" In this case, ")[1],b["context"].split(" In this case, ")[1])
            self.assertNotIn("Normally,",b["context"])
            self.assertNotIn("If instead",b["context"])
            self.assertEqual(b["context"].count("If "),2)
    def test_deterministic_build(self):
        self.assertEqual(f.build(LEGACY,self.root/"data"),self.man)
        for p in DATA.iterdir():
            self.assertEqual(p.read_bytes(),(self.root/"data"/p.name).read_bytes())
    def test_wrong_non_rule_text_rejected(self):
        tasks=copy.deepcopy(self.tasks)
        tasks[0]["context"]+=" extra words"
        with self.assertRaises(ValueError):f.validate(tasks)
    def test_corrupt_file_rejected(self):
        dest=self.root/"data";f.build(LEGACY,dest)
        path=dest/"tasks_test.jsonl";text=path.read_text();path.write_text(text.replace("then","thus",1))
        with self.assertRaises(ValueError):f.load(dest)
    def test_schedule_and_seeds_match(self):
        old=d.schedule(self.legacy,17);new=d.schedule(self.tasks,17)
        self.assertEqual([t["task_id"] for t in old],[t["legacy_task_id"] for t in new])
        self.assertEqual([d.generation_seed(t,17) for t in old],[d.generation_seed(t,17) for t in new])
    def test_dry_run(self):
        r=f.run(DATA,self.new,"test:mock",dry_run=True)
        self.assertEqual(r["tasks"],400)
        self.assertFalse(self.new.exists())
    def test_resume(self):
        self.assertEqual(self.run_new(max_new=7)["completed"],7)
        self.assertEqual(self.run_new(max_new=4)["completed"],11)
        with self.assertRaises(ValueError):self.run_new(seed=99,max_new=1)
        self.assertEqual(f.analyze(DATA,self.new)["overall"]["pending"],389)
    def test_neutral_outcome_improves_mock(self):
        self.run_old("reversal");self.run_new("correct")
        r=self.comparison()
        self.assertEqual(r["source"],"injected_test_client")
        self.assertEqual(r["contrasts"]["normal/accuracy_delta"]["matched_blocks"],50)
        self.assertEqual(r["contrasts"]["normal/accuracy_delta"]["effect"],1)
        self.assertEqual(r["contrasts"]["reversal/accuracy_delta"]["effect"],0)
        self.assertEqual(r["contrasts"]["condition_gap_reduction"]["effect"],1)
        self.assertEqual(r["contrasts"]["overall/accuracy_delta"]["effect"],.5)
        t=r["transitions"]["outcome"]["normal"]
        self.assertEqual(t["wrong_to_correct"],200)
        self.assertEqual(t["correct_to_wrong"],0)
    def test_reverse_direction(self):
        self.run_old("correct");self.run_new("reversal")
        r=self.comparison()
        self.assertEqual(r["contrasts"]["condition_gap_reduction"]["effect"],-1)
        self.assertEqual(r["transitions"]["outcome"]["normal"]["correct_to_wrong"],200)
    def test_same_model_settings_required(self):
        self.run_old(max_new=1);self.run_new(max_new=1,seed=19)
        with self.assertRaisesRegex(ValueError,"seed"):self.comparison()
    def test_incomplete_report_not_imputed(self):
        self.run_old(max_new=1);self.run_new(max_new=1)
        r=self.comparison()
        self.assertFalse(r["complete"])
        self.assertEqual(r["transitions"]["outcome"]["overall"]["eligible_pairs"],1)
        self.assertIsNone(r["contrasts"]["normal/accuracy_delta"]["effect"])
        self.assertEqual(r["contrasts"]["normal/accuracy_delta"]["matched_blocks"],0)
    def test_truncated_no_pairs(self):
        self.run_old(max_new=5);self.run_new("truncated",max_new=5)
        r=self.comparison()
        self.assertEqual(r["transitions"]["outcome"]["overall"]["eligible_pairs"],0)
        self.assertIsNone(r["transitions"]["outcome"]["overall"]["delta"])
    def test_report_rendering(self):
        self.run_old(max_new=1);self.run_new(max_new=1)
        r=f.report(DATA,self.new,self.root/"frame.md",self.root/"frame.json")
        self.assertIn("v0.5.3", (self.root/"frame.md").read_text(encoding="utf-8"))
        r=f.comparison_report(DATA,self.new,LEGACY,self.old,self.root/"pair.md",self.root/"pair.json")
        self.assertIn("16-cell", (self.root/"pair.md").read_text(encoding="utf-8"))
        self.assertEqual(json.loads((self.root/"pair.json").read_text()),r)
    def test_legacy_loader_rejects_framing_set(self):
        with self.assertRaises(OSError):d.load(DATA)

if __name__=="__main__":unittest.main()
