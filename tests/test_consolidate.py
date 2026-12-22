from pathlib import Path
import json
import copy
import unittest
from ssaom import consolidate as c

ROOT=Path(__file__).resolve().parents[1]
class Consolidation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):cls.report=c.integrate(ROOT)
    def test_frozen_totals(self):
        r=self.report
        self.assertEqual(r["dataset_configurations"],9)
        self.assertEqual(r["dataset_rows"],4148)
        self.assertEqual(r["exact_distinct_prompts"],3656)
        self.assertEqual(r["archived_reports"],14)
        self.assertEqual(r["completed_generation_requests_reported"],5296)
        self.assertEqual(r["new_model_requests"],0)
        self.assertEqual(sum(r["completed_by_model"].values()),5296)
    def test_anchor_replay(self):
        r=self.report["anchor_replay"]
        self.assertEqual(r["ministral-3:8b"]["three_runs"]["patterns"],{"000":27,"111":69})
        self.assertEqual(r["qwen3:4b-instruct-2507-q4_K_M"]["three_runs"]["patterns"],{"000":29,"111":67})
        for v in r.values():self.assertEqual(v["three_runs"]["agreement"],96)
    def test_report_identity_and_reference_count(self):
        r=json.loads((ROOT/"results/v054/marker-pilot.json").read_text())
        ids={k:v["dataset_id"] for k,v in self.report["datasets"].items()}
        self.assertEqual(c._summary("v054",r,ids)["completed"],300)
        r["neutral_diagnostic_id"]="wrong"
        with self.assertRaises(ValueError):c._summary("v054",r,ids)
    def test_saved_report(self):
        self.assertEqual(self.report,json.loads((ROOT/"consolidated_results.json").read_text()))
if __name__=="__main__":unittest.main()
