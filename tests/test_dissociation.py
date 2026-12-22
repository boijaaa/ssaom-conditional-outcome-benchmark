"""Observable response scoring and oracle contrast tests, mock data only."""
from pathlib import Path
from collections import Counter, defaultdict
import copy
import json
import tempfile
import unittest
from ssaom import dissociation as x, salience as s, interaction as i, diagnostic as d
from ssaom.collect import canonical, read_jsonl
from ssaom.review import FIELDS
from ssaom.reward_run import run as reward_run
from test_diagnostic import MockClient

ROOT=Path(__file__).resolve().parents[1]/"examples"
DATA=ROOT/"dissociation-test-384"
SOURCE=ROOT/"salience-test-480"

class PlantedMock(MockClient):
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt];a=dict(t["gold_answers"]);arm=t["arm"]
        neg=t["scope"]=="both_negated";normal=t["condition"]=="normal"
        if arm=="baseline":
            if neg:a["outcome"]=d.flip(a["outcome"])
        else:
            truth_failure=neg and normal and arm=="probe"
            branch_failure=neg and (arm=="probe" or (arm=="truth_oracle" and not normal))
            mapping_failure=not neg and normal
            if truth_failure:
                a["first_truth"]=not a["first_truth"];a["second_truth"]=not a["second_truth"]
            if branch_failure:a["applied_rule"]="second" if a["applied_rule"]=="first" else "first"
            if branch_failure or mapping_failure:a["outcome"]=d.flip(a["outcome"])
        return {"response_text":canonical(a),"done_reason":"stop"}

class InvalidMock(PlantedMock):
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt]
        if t["task_id"]==self.first:
            a=dict(t["gold_answers"]);a["outcome"]="invalid"
            return {"response_text":canonical(a),"done_reason":"stop"}
        return super().generate(model,prompt,settings,seed)

class Dissociation(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man,cls.model,cls.tasks=x.load(DATA);cls.specs=read_jsonl(DATA/"families.jsonl")
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.out=self.root/"run"
    def tearDown(self):self.tmp.cleanup()
    def mock_run(self,client=None,**kw):
        return x.run(DATA,self.out,"test:mock",client=client or PlantedMock(self.tasks),progress=False,**kw)
    def test_design_anchors_and_seed(self):
        old={t["task_id"]:t for t in s.load(SOURCE)[2]}
        self.assertEqual(x.validate(self.tasks,self.specs)["questions"],384)
        groups=defaultdict(list)
        for t in self.tasks:groups[t["salience_task_id"]].append(t)
        self.assertEqual(len(groups),96)
        for k,rows in groups.items():
            self.assertEqual({t["arm"] for t in rows},set(x.ARMS))
            base=old[k]
            for t in rows:
                self.assertEqual(t["options"],base["options"]);self.assertEqual(t["facts"],base["facts"])
                self.assertEqual({f:t["gold_answers"][f] for f in FIELDS},base["gold_answers"])
                self.assertEqual(d.generation_seed(t,17),d.generation_seed(base,17))
                if t["arm"]=="baseline":
                    self.assertEqual(t["prompt"],base["prompt"])
                    self.assertEqual(set(t["gold_answers"]),set(FIELDS))
    def test_independent_truth_and_branch_gold(self):
        specs={s["family_id"]:s for s in self.specs}
        for t in self.tasks:
            if t["arm"]=="baseline":continue
            spec=specs[t["family_id"]];a,b=t["facts"]["bits"]
            truth=(a and b) if spec["logic_kind"]=="and" else a!=b
            first_truth_orientation=t["normal_truth"] if t["rule_order"]=="normal_first" else not t["normal_truth"]
            self.assertEqual(t["gold_answers"]["first_truth"],truth==first_truth_orientation)
            self.assertEqual(t["gold_answers"]["second_truth"],truth!=first_truth_orientation)
            self.assertEqual(t["gold_answers"]["applied_rule"],"first" if truth==first_truth_orientation else "second")
            self.assertEqual(t["options"]["outcome"][t["gold_answers"]["outcome"]],spec["true_outcome"] if truth else spec["false_outcome"])
    def test_cues_only_change_context(self):
        for k in range(0,len(self.tasks),4):
            b,p,t,r=self.tasks[k:k+4]
            self.assertEqual(p["context"],b["context"])
            self.assertIn(x.STAGE_INSTRUCTION,p["prompt"])
            self.assertNotIn("Verified",p["prompt"])
            self.assertEqual(t["context"],p["context"]+" Verified condition evaluations for this case: the first rule's condition is "+str(p["gold_answers"]["first_truth"]).lower()+"; the second rule's condition is "+str(p["gold_answers"]["second_truth"]).lower()+".")
            self.assertEqual(r["context"],p["context"]+" Verified applicable rule for this case: the "+p["gold_answers"]["applied_rule"]+" rule.")
            for q in (t,r):
                self.assertEqual(q["prompt"][len(q["context"]):],p["prompt"][len(p["context"]):])
                self.assertEqual(q["gold_answers"],p["gold_answers"])
    def test_typed_scoring_and_partial(self):
        t=self.tasks[1];ans=dict(t["gold_answers"])
        r=x.score(t,canonical(ans),self.model);self.assertTrue(r["exact_match"])
        self.assertEqual(r["reward"],1)
        ans["first_truth"]=int(ans["first_truth"]) # int must not pass as a boolean
        r=x.score(t,canonical(ans),self.model)
        self.assertEqual(r["fields"]["first_truth"]["status"],"unrecognized")
        self.assertTrue(r["exact_match"])
        ans["applied_rule"]="FIRST"
        self.assertEqual(x.score(t,canonical(ans),self.model)["fields"]["applied_rule"]["status"],"unrecognized")
        ans["extra"]=True
        e={"task":t,"completed":True,"score":x.score(t,canonical(ans),self.model)}
        self.assertFalse(d._eligible(e,"outcome"))
        self.assertTrue(x.score(t,'{"outcome":"A","outcome":"B"}',self.model)["status"].startswith("abstain"))
    def test_rebuild_tampering(self):
        dest=self.root/"data";self.assertEqual(x.build(SOURCE,dest),self.man)
        for f in DATA.iterdir():self.assertEqual(f.read_bytes(),(dest/f.name).read_bytes())
        rows=copy.deepcopy(self.tasks);rows[1]["gold_answers"]["first_truth"]=not rows[1]["gold_answers"]["first_truth"]
        with self.assertRaises(ValueError):x.validate(rows,self.specs)
    def test_planted_patterns_and_oracle_rescue(self):
        self.mock_run();r=x.report(DATA,self.out,self.root/"report.md",self.root/"report.json")
        self.assertEqual(r["source"],"injected_test_client");self.assertTrue(r["complete"])
        self.assertEqual([r["arms"][a]["fields"]["outcome"]["eligible"]["correct"] for a in x.ARMS],[48,24,48,72])
        p=r["arms"]["probe"]["stages"]
        self.assertEqual(p["joint_eligible"],96)
        for pat in ("T0_B0_O0","T1_B0_O0","T1_B1_O0","T1_B1_O1"):self.assertEqual(p["joint_patterns"][pat],24)
        self.assertEqual(p["branch_follows_reported_truth"]["correct"],72)
        self.assertEqual(p["outcome_follows_reported_branch"]["correct"],72)
        self.assertEqual(p["outcome_given"]["branch"]["correct"]["n"],48)
        self.assertEqual(p["outcome_given"]["branch"]["correct"]["correct"],24)
        self.assertEqual(r["contrasts"]["overall/probe_minus_baseline"]["effect"],-.25)
        self.assertEqual(r["contrasts"]["overall/truth_oracle_minus_probe"]["effect"],.25)
        self.assertEqual(r["contrasts"]["overall/branch_oracle_minus_probe"]["effect"],.5)
        self.assertEqual(r["transitions"]["overall/branch_oracle_minus_probe"]["wrong_to_right"],48)
        self.assertEqual(r["contrasts"],r["strict_completed_contrasts"])
        self.assertEqual(len(r["case_results"]),96);self.assertEqual(r,json.loads((self.root/"report.json").read_text()))
    def test_ineligible_cohort(self):
        client=InvalidMock(self.tasks);client.first=self.tasks[1]["task_id"]
        self.mock_run(client);r=x.analyze(DATA,self.out)
        self.assertEqual(r["contrasts"]["overall/truth_oracle_minus_probe"]["matched_blocks"],11)
        self.assertEqual(r["strict_completed_contrasts"]["overall/truth_oracle_minus_probe"]["matched_blocks"],12)
        self.assertEqual(r["transitions"]["overall/truth_oracle_minus_probe"]["eligible_pairs"],95)
    def test_resume_and_reward_guard(self):
        self.assertEqual(x.run(DATA,self.out,"test:mock",dry_run=True)["tasks"],384);self.assertFalse(self.out.exists())
        self.mock_run(max_new=4);self.mock_run(max_new=3);r=x.analyze(DATA,self.out)
        self.assertEqual(r["completed"],7);self.assertFalse(r["complete"])
        self.assertIsNone(r["contrasts"]["overall/truth_oracle_minus_probe"]["effect"])
        with self.assertRaises(ValueError):self.mock_run(seed=18,max_new=1)
        with self.assertRaises(ValueError):reward_run(DATA,self.root/"bad","test:mock",dry_run=True)

if __name__=="__main__":unittest.main()
