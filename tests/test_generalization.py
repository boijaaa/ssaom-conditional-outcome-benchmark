"""No empirical responses: test fixtures validate the independent generator."""
from pathlib import Path
import copy
import itertools
import json
import tempfile
import unittest
from collections import Counter
from ssaom import generalization as g, diagnostic as d, syntax as s
from ssaom.collect import canonical, read_jsonl
from ssaom.review import FIELDS
from test_diagnostic import MockClient

ROOT=Path(__file__).resolve().parents[1]/"examples"
DATA=ROOT/"generalization-test-400"
REWARD=ROOT/"syntax-test-400"

class DomainMock(MockClient):
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt];ans=dict(t["gold_answers"])
        if t["domain"]==g.DOMAINS[0] and t["condition"]=="normal" and t["syntax_cell"] in ("L","P"):
            ans["outcome"]=d.flip(ans["outcome"])
        self.calls.append((t["baseline_task_id"],seed))
        return {"response_text":canonical(ans),"done_reason":"stop"}

class Generalization(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man,cls.model,cls.tasks=g.load(DATA)
        cls.specs=read_jsonl(DATA/"families.jsonl")
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.out=self.root/"run"
    def tearDown(self):self.tmp.cleanup()
    def mock_run(self,**kw):
        client=DomainMock(self.tasks)
        return g.run(DATA,self.out,"test:mock",client=client,progress=False,**kw)
    def test_unseen_domain_and_prompt_ids(self):
        prev=[]
        for folder in ("baseline-test-100","diagnostic-test-400","framing-test-400","markers-test-1200","syntax-test-400"):
            prev+=read_jsonl(ROOT/folder/"tasks_test.jsonl")
        for field in ("task_id","prompt","family_id"):
            self.assertFalse(set(t[field] for t in self.tasks)&set(t[field] for t in prev))
        self.assertFalse(set(t["domain"] for t in self.tasks)&set(t["domain"] for t in prev))
        self.assertEqual(set(t["domain"] for t in self.tasks),set(g.DOMAINS))
    def test_predicates(self):
        for a,b in itertools.product((False,True),repeat=2):
            self.assertEqual(g.predicate({"kind":"conjunction"},{"bits":[a,b]}),a and b)
            self.assertEqual(g.predicate({"kind":"xor"},{"bits":[a,b]}),a!=b)
        self.assertTrue(g.predicate({"kind":"threshold","minimum":8},{"value":8}))
        self.assertFalse(g.predicate({"kind":"threshold","minimum":8},{"value":7}))
        self.assertTrue(g.predicate({"kind":"membership","codes":["E1","E2"]},{"code":"E2"}))
        self.assertFalse(g.predicate({"kind":"membership","codes":["E1","E2"]},{"code":"E3"}))
        self.assertTrue(g.predicate({"kind":"divisibility","divisor":3},{"value":15}))
        self.assertFalse(g.predicate({"kind":"divisibility","divisor":3},{"value":16}))
    def test_gold_evaluator_consistency(self):
        specs={x["family_id"]:x for x in self.specs}
        for t in self.tasks:
            f=specs[t["family_id"]]
            kind=f["rule"]["kind"];facts=t["facts"]
            # Independent evaluation code (rather than reusing generator predicate).
            if kind=="threshold": truth=facts["value"]>=f["rule"]["minimum"]
            elif kind=="conjunction":truth=facts["bits"]==[True,True]
            elif kind=="xor":truth=facts["bits"][0]!=facts["bits"][1]
            elif kind=="membership":truth=any(facts["code"]==code for code in f["rule"]["codes"])
            else:truth=divmod(facts["value"],f["rule"]["divisor"])[1]==0
            self.assertEqual(t["current_truth"],truth)
            self.assertEqual(t["condition"]=="normal",truth==f["normal_truth"])
            expect=f["true_outcome"] if truth else f["false_outcome"]
            self.assertEqual(t["options"]["outcome"][t["gold_answers"]["outcome"]],expect)
            self.assertNotIn(t["task_id"],t["prompt"])
            self.assertNotIn("gold_answers",t["prompt"])
    def test_balance(self):
        design=g.validate(self.tasks,self.specs)
        self.assertEqual(design["questions"],400)
        self.assertEqual(design["base_cases"],100)
        self.assertEqual(design["logic_templates"],5)
        self.assertEqual(design["parent_families"],50)
        for domain,c,l in itertools.product(g.DOMAINS,d.CONDITIONS,g.LEVELS):
            rows=[t for t in self.tasks if (t["domain"],t["condition"],t["syntax_cell"])==(domain,c,l)]
            self.assertEqual(len(rows),10)
            self.assertEqual(Counter(t["normal_truth"] for t in rows),{True:5,False:5})
            for f in FIELDS:self.assertEqual(Counter(t["gold_answers"][f] for t in rows),{"A":5,"B":5})
    def test_same_case_same_options_and_facts(self):
        for i in range(0,400,4):
            a=self.tasks[i]
            for b in self.tasks[i:i+4]:
                self.assertEqual(a["options"],b["options"])
                self.assertEqual(a["gold_answers"],b["gold_answers"])
                self.assertEqual(a["facts"],b["facts"])
                self.assertEqual(a["context"].split("If instead ")[1],b["context"].split("If instead ")[1])
                self.assertEqual(d.generation_seed(a,17),d.generation_seed(b,17))
    def test_generation_reproducible(self):
        self.assertEqual(g.build(REWARD,self.root/"data"),self.man)
        for p in DATA.iterdir():self.assertEqual(p.read_bytes(),(self.root/"data"/p.name).read_bytes())
    def test_modified_data_rejected(self):
        rows=copy.deepcopy(self.tasks);rows[0]["gold_answers"]["outcome"]=d.flip(rows[0]["gold_answers"]["outcome"])
        with self.assertRaises(ValueError):g.validate(rows,self.specs)
    def test_corrupt_manifest_rejected(self):
        root=self.root/"data";g.build(REWARD,root)
        p=root/"generalization_manifest.json";v=json.loads(p.read_text());v["design_seed"]=99;p.write_text(json.dumps(v))
        with self.assertRaises(ValueError):g.load(root)
    def test_dry_run(self):
        r=g.run(DATA,self.out,"test:mock",dry_run=True)
        self.assertEqual(r["tasks"],400);self.assertFalse(self.out.exists())
    def test_domain_specific_mock_detection(self):
        self.mock_run();r=g.analyze(DATA,self.out)
        self.assertTrue(r["complete"])
        self.assertEqual(r["source"],"injected_test_client")
        self.assertAlmostEqual(r["contrasts"]["normal/if_minus_legacy"]["effect"],.2)
        self.assertEqual(r["domain_results"][g.DOMAINS[0]]["contrasts"]["normal/if_minus_legacy"]["effect"],1)
        for domain in g.DOMAINS[1:]:
            self.assertEqual(r["domain_results"][domain]["contrasts"]["normal/if_minus_legacy"]["effect"],0)
        self.assertEqual(r["contrasts"]["normal/if_minus_legacy"]["matched_blocks"],50)
    def test_resume_and_partial(self):
        self.mock_run(max_new=6);self.mock_run(max_new=3)
        r=g.analyze(DATA,self.out)
        self.assertFalse(r["complete"])
        self.assertEqual(r["completed"],9)
        self.assertIsNone(r["contrasts"]["normal/if_minus_legacy"]["effect"])
        with self.assertRaises(ValueError):self.mock_run(max_new=1,seed=19)
    def test_report(self):
        self.mock_run(max_new=1)
        r=g.report(DATA,self.out,self.root/"report.md",self.root/"report.json")
        self.assertIn("New domain outcome results",(self.root/"report.md").read_text())
        self.assertEqual(json.loads((self.root/"report.json").read_text()),r)

if __name__=="__main__":unittest.main()
