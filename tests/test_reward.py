import json
import tempfile
import unittest
from collections import Counter
from pathlib import Path
from ssaom.collect import canonical,read_jsonl
from ssaom.dataset import write_dataset
from ssaom.reward import train,load_model,score,build_tasks,demo,parse_response
from ssaom.reward_run import run
from test_collect import Fake

class ChoiceClient(Fake):
    def generate(self,model,prompt,settings,seed):
        self.calls+=1
        return {"response_text":'{"invariant":"A","cause":"A","outcome":"A"}',"done_reason":"stop","metadata":{}}

class Reward(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name); self.data=self.root/"data"; self.dest=self.root/"reward"
        write_dataset(self.data,2)
        self.report=train(self.data,self.dest)
        self.model=load_model(self.dest)
        self.task=read_jsonl(self.dest/"tasks_test.jsonl")[0]
    def tearDown(self): self.temp.cleanup()
    def test_partition(self):
        self.assertEqual(self.report["model"]["training_pairs"],48)
        self.assertEqual(self.report["splits"]["test"]["single_mutation_pairs"],24)
        self.assertEqual(self.report["splits"]["test"]["reward_correct"],24)
        self.assertEqual(self.report["splits"]["test"]["all_mutations_correct"],56)
    def test_equal_weights(self):
        self.assertAlmostEqual(sum(self.model["normalized_weights"].values()),1)
        self.assertEqual(len(set(self.model["normalized_weights"].values())),1)
    def test_valid_wrong(self):
        good=self.task["gold_answers"]; wrong=dict(good)
        wrong["outcome"]="B" if good["outcome"]=="A" else "A"
        self.assertEqual(score(self.task,canonical(good),self.model)["reward"],1.)
        self.assertAlmostEqual(score(self.task,canonical(wrong),self.model)["reward"],2/3,places=10)
        self.assertFalse(score(self.task,canonical(wrong),self.model)["exact_match"])
    def test_abstain(self):
        for text in ("garbage",'{"cause":"A"}','{"invariant":"A","invariant":"B","cause":"A","outcome":"A"}','{"invariant":"A","cause":"A","outcome":"A","extra":1}'):
            self.assertIsNone(score(self.task,text,self.model)["reward"])
    def test_position_balanced(self):
        tasks=build_tasks(self.data)
        for field in ("invariant","cause","outcome"):
            self.assertEqual(Counter(t["gold_answers"][field] for t in tasks),{"A":14,"B":14})
    def test_resume(self):
        fake=ChoiceClient(); output=self.root/"run"
        a=run(self.dest,output,"test-model",max_new=1,client=fake,progress=False)
        self.assertEqual(a["remaining"],1)
        b=run(self.dest,output,"test-model",client=fake,progress=False)
        self.assertEqual(b["scored"],2)
        self.assertEqual(fake.calls,2)
        self.assertEqual(run(self.dest,output,"test-model",client=fake,progress=False)["new_responses"],0)
    def test_dry_run(self):
        output=self.root/"run"
        self.assertEqual(run(self.dest,output,"test-model",dry_run=True)["tasks"],2)
        self.assertFalse(output.exists())
    def test_demo(self):
        result=demo(self.dest)
        self.assertIsNone(result["missing_example_score"]["reward"])
        self.assertEqual(result["correct_score"]["reward"],1)
