import tempfile
import unittest
from pathlib import Path
from ssaom.dataset import write_dataset
from ssaom.collect import run,summarize,read_jsonl
from ssaom.repair import repair
from test_collect import Fake

class OneTruncated(Fake):
    def generate(self,model,prompt,settings,seed):
        self.calls+=1
        return {"response_text":"The causal reversal is brilliant.","done_reason":"length" if self.calls==1 else "stop","metadata":{}}

class Repair(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
        self.source=self.root/"original"; self.dest=self.root/"repaired"
        write_dataset(self.root/"dataset",2)
        run(self.root/"dataset",self.source,"test-model",client=OneTruncated(),progress=False,num_predict=512)
    def tearDown(self): self.temp.cleanup()
    def test_repair_keeps_data(self):
        old=(self.source/"observations.jsonl").read_bytes()
        fake=Fake()
        result=repair(self.source,self.dest,1024,client=fake,progress=False)
        self.assertEqual(fake.calls,1)
        self.assertEqual(result["retained"],15)
        self.assertEqual(result["accepted_complete"],16)
        self.assertEqual(old,(self.source/"observations.jsonl").read_bytes())
        rows=read_jsonl(self.dest/"observations.jsonl")
        self.assertEqual(sum(x["generation"]["num_predict"]==512 for x in rows),15)
        self.assertEqual(sum(x["generation"]["num_predict"]==1024 for x in rows),1)
        retry=repair(self.source,self.dest,1024,client=fake,progress=False)
        self.assertEqual(retry["new_retries"],0)
        self.assertEqual(fake.calls,1)
    def test_export_requires_explicit_acceptance(self):
        repair(self.source,self.dest,1024,client=Fake(),progress=False)
        with self.assertRaisesRegex(ValueError,"allow-mixed-budget"):
            summarize(self.dest,fit_input=self.root/"fit.jsonl")
        report=summarize(self.dest,fit_input=self.root/"fit.jsonl",allow_mixed_budget=True)
        self.assertEqual(report["fit_input_rows"],16)
        self.assertTrue(report["mixed_generation_budgets"])
        self.assertTrue(all(r["exploratory_only"] for r in read_jsonl(self.root/"fit.jsonl")))
    def test_partial_report(self):
        report=summarize(self.source)
        self.assertEqual(len(report["observed_factorial_cells"]),15)
        self.assertEqual(report["fit_input_rows"],0)
    def test_reject_same_dir(self):
        with self.assertRaisesRegex(ValueError,"separate output"):
            repair(self.source,self.source,1024,client=Fake(),progress=False)
    def test_reject_small_budget(self):
        with self.assertRaisesRegex(ValueError,"exceed"):
            repair(self.source,self.dest,512,client=Fake(),progress=False)
