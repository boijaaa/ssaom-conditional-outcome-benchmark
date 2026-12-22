import tempfile
import unittest
import json
from pathlib import Path
from ssaom.dataset import write_dataset
from ssaom.collect import run,read_jsonl
from ssaom.review import prepare_probes,prepare_synthetic,decide,export,load_items
from test_collect import Fake

class Review(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name)
        self.data=self.root/"dataset"; self.items=self.root/"items.jsonl"; self.dec=self.root/"decisions.jsonl"
        write_dataset(self.data,2)
    def tearDown(self): self.temp.cleanup()
    def test_probe_mapping(self):
        run(self.data,self.root/"run","test-model",client=Fake(),progress=False)
        r=prepare_probes(self.data,self.root/"run",self.items)
        self.assertEqual(r["review_items"],16)
        rows=read_jsonl(self.items)
        self.assertEqual(sum(x["expected"]["verdict"]=="conflict" for x in rows),8)
        self.assertTrue(all(x["review_required"] for x in rows))
    def test_explicit_decisions_export(self):
        prepare_synthetic(self.data,self.items,limit=4)
        rows=read_jsonl(self.items)
        decide(self.items,self.dec,rows[0]["review_id"],"reference_preferred","test explicit conflict","tester")
        decide(self.items,self.dec,rows[1]["review_id"],"both_valid","test both valid","tester")
        decide(self.items,self.dec,rows[2]["review_id"],"reject_both","test reject both","tester")
        r=export(self.items,self.dec,self.root/"export")
        self.assertEqual(r["pending_excluded"],1)
        self.assertEqual(r["dpo_by_split"]["train"],1)
        self.assertEqual(r["sft_by_split"]["train"],2)
        self.assertEqual(len(read_jsonl(self.root/"export"/"dpo_train.jsonl")),1)
    def test_no_unreviewed_export(self):
        prepare_synthetic(self.data,self.items,limit=2)
        with self.assertRaisesRegex(ValueError,"no explicit"):
            export(self.items,self.dec,self.root/"export")
    def test_mutated_item_refused(self):
        prepare_synthetic(self.data,self.items,limit=1)
        row=read_jsonl(self.items)[0]; row["candidate"]="changed"
        self.items.write_text(json.dumps(row)+"\n")
        with self.assertRaisesRegex(ValueError,"content changed"):
            load_items(self.items)
    def test_review_requires_reason(self):
        prepare_synthetic(self.data,self.items,limit=1)
        rid=read_jsonl(self.items)[0]["review_id"]
        with self.assertRaisesRegex(ValueError,"reason"):
            decide(self.items,self.dec,rid,"reference_preferred","","tester")
    def test_holdout_preserved(self):
        prepare_synthetic(self.data,self.items,split="test",limit=1)
        rid=read_jsonl(self.items)[0]["review_id"]
        decide(self.items,self.dec,rid,"reference_preferred","test","tester")
        report=export(self.items,self.dec,self.root/"export")
        self.assertEqual(report["dpo_by_split"],{"train":0,"validation":0,"test":1})
