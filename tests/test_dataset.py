import json
import tempfile
import unittest
from pathlib import Path
from collections import Counter
from ssaom.dataset import generate, validate, write_dataset

class Dataset(unittest.TestCase):
    def test_counts_and_balance(self):
        c,p,q=generate()
        r=validate(c,p,q)
        self.assertEqual((r["families"],r["cases"],r["preference_candidates"],r["unrun_probes"]),(70,140,420,1120))
        self.assertEqual(r["factorial_cells"],16)
        self.assertEqual(r["probes_per_cell"],70)
        self.assertEqual(r["mutation_counts"],{"invariant":140,"cause":140,"outcome":140})
    def test_seed_reproducibility(self):
        self.assertEqual(generate(2,9),generate(2,9))
        self.assertNotEqual(generate(2,9),generate(2,10))
    def test_gold_pair_single_change(self):
        cases,pairs,probes=generate(2)
        for case in cases:
            gold=case["gold_state"]
            for x in case["candidates"][1:]:
                self.assertEqual(sum(gold[k]!=x["state"][k] for k in gold),1)
    def test_holdout(self):
        c,_,_=generate(3)
        domains={s:{x["domain"] for x in c if x["split"]==s} for s in ("train","validation","test")}
        self.assertFalse(domains["train"]&domains["validation"])
        self.assertFalse(domains["train"]&domains["test"])
        self.assertFalse(domains["test"]&domains["validation"])
    def test_output_reverse_balanced(self):
        c,p,q=generate(2)
        self.assertEqual(Counter(x["novel"] for x in p if x["mutation"]=="outcome"),{0:14,1:14})
    def test_all_probes_unrun(self):
        self.assertTrue(all(x["response_text"] is None and x["source"]=="unrun_synthetic_probe" for x in generate(2)[2]))
    def test_disk(self):
        with tempfile.TemporaryDirectory() as tmp:
            report=write_dataset(tmp,2)
            self.assertEqual(json.loads((Path(tmp)/"manifest.json").read_text()),report)
            rows=[]
            for s in ("train","validation","test"):
                rows+= [json.loads(x) for x in (Path(tmp)/f"preference_candidates_{s}.jsonl").read_text().splitlines()]
            self.assertEqual(len(rows),report["preference_candidates"])
            self.assertTrue(all(x["review_required"] for x in rows))
    def test_invalid(self):
        with self.assertRaises(ValueError): generate(0)
        with self.assertRaises(ValueError): generate(17)
