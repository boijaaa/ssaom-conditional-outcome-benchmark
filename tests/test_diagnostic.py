"""Test fixtures simulate response patterns; none are empirical LLM measurements."""
import copy
import json
from pathlib import Path
import tempfile
import unittest
from collections import Counter

from ssaom import diagnostic as d
from ssaom.baseline import load_baseline
from ssaom.collect import canonical, read_jsonl
from ssaom.ollama import OllamaError
from ssaom.review import FIELDS

SOURCE=Path(__file__).resolve().parents[1]/"examples"/"baseline-test-100"
DATA=Path(__file__).resolve().parents[1]/"examples"/"diagnostic-test-400"

class MockClient:
    def __init__(self,tasks,mode="correct",fail=False):
        self.tasks={t["prompt"]:t for t in tasks}
        self.mode=mode;self.fail=fail;self.calls=[]
    def require_model(self,name):
        return {"name":name,"digest":"mock-only","size":1}
    def generate(self,model,prompt,settings,seed):
        t=self.tasks[prompt];self.calls.append((t["baseline_task_id"],seed))
        if self.fail:
            self.fail=False
            raise OllamaError("mock interruption")
        answer=dict(t["gold_answers"]);reason="stop"
        if self.mode=="A":answer={f:"A" for f in FIELDS}
        if self.mode=="last":
            desired="reversal" if t["rule_order"]=="normal_first" else "normal"
            if t["condition"]!=desired:answer["outcome"]=d.flip(answer["outcome"])
        if self.mode=="reversal" and t["condition"]=="normal":
            answer["outcome"]=d.flip(answer["outcome"])
        if self.mode=="partial":answer={"outcome":answer["outcome"]}
        if self.mode=="invalid":answer={}
        if self.mode=="truncated":reason="length"
        return {"response_text":canonical(answer),"done_reason":reason}

class Diagnostic(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        cls.man,cls.model,cls.tasks=d.load(DATA)
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory()
        self.root=Path(self.tmp.name);self.out=self.root/"run"
    def tearDown(self):
        self.tmp.cleanup()
    def run_mock(self,mode="correct",**kw):
        client=MockClient(self.tasks,mode)
        result=d.run(DATA,self.out,"test:mock",client=client,progress=False,**kw)
        return result,client
    def test_reconstruction_and_frozen_prompts(self):
        m,model,bases=load_baseline(SOURCE)
        originals,stats=d.validate(self.tasks)
        self.assertEqual(originals,bases)
        self.assertEqual(m["tasks_digest"],self.man["baseline_tasks_digest"])
        self.assertEqual(stats["questions"],400)
        self.assertEqual(stats["parent_families"],20)
        for s in stats["cells"].values():
            self.assertEqual(s["questions"],50)
            self.assertEqual(s["domains"],{"training":25,"scheduling":25})
            for balance in s["gold_positions"].values():
                self.assertEqual(balance,{"A":25,"B":25})
    def test_deterministic_build(self):
        self.assertEqual(d.build(SOURCE,self.root/"data"),self.man)
        for p in DATA.iterdir():
            self.assertEqual(p.read_bytes(),(self.root/"data"/p.name).read_bytes())
    def test_only_expected_mutations(self):
        for t in self.tasks:
            base=next(b for b in self.tasks if b["baseline_task_id"]==t["baseline_task_id"] and
                      b["rule_order"]=="normal_first" and b["option_position"]=="original")
            for f in FIELDS:
                self.assertEqual(t["options"][f][t["gold_answers"][f]],base["options"][f][base["gold_answers"][f]])
            self.assertEqual(t["context"].split(" In this case, ")[1],base["context"].split(" In this case, ")[1])
    def test_bad_mutation_rejected(self):
        rows=copy.deepcopy(self.tasks)
        rows[2]["context"]+=" extra change"
        with self.assertRaises(ValueError):d.validate(rows)
    def test_dry_run_no_writes(self):
        result=d.run(DATA,self.out,"any:local",dry_run=True)
        self.assertEqual(result["tasks"],400);self.assertFalse(self.out.exists())
    def test_perfect_mock(self):
        r,client=self.run_mock()
        report=d.analyze(DATA,self.out)
        self.assertEqual(r["completed"],400)
        self.assertEqual(report["source"],"injected_test_client")
        self.assertEqual(report["overall"]["exact_match"]["rate"],1)
        self.assertEqual(report["contrasts"]["overall/order"]["effect"],0)
        self.assertEqual(report["contrasts"]["overall/order"]["matched_blocks"],50)
        for bid in {b for b,_ in client.calls}:
            self.assertEqual(len({s for b,s in client.calls if b==bid}),1)
    def test_last_rule_mock(self):
        self.run_mock("last");r=d.analyze(DATA,self.out)
        self.assertEqual(r["overall"]["selected_last_rule"]["rate"],1)
        self.assertEqual(r["contrasts"]["normal/order"]["effect"],1)
        self.assertEqual(r["contrasts"]["reversal/order"]["effect"],-1)
        self.assertEqual(r["contrasts"]["condition_x_order"]["effect"],-2)
        self.assertEqual(r["contrasts"]["overall/position"]["effect"],0)
    def test_always_A_mock(self):
        self.run_mock("A");r=d.analyze(DATA,self.out)
        self.assertEqual(r["overall"]["fields"]["outcome"]["selected_A"]["rate"],1)
        self.assertEqual(r["overall"]["fields"]["outcome"]["eligible"]["rate"],.5)
        self.assertEqual(r["contrasts"]["overall/position"]["effect"],0)
        self.assertEqual(r["contrasts"]["normal/position_semantic_consistency"]["effect"],0)
    def test_reversal_mock(self):
        self.run_mock("reversal");r=d.analyze(DATA,self.out)
        self.assertEqual(r["overall"]["conditional_reopening"]["rate"],1)
        self.assertEqual(r["contrasts"]["condition_gap_reversal_minus_normal"]["effect"],1)
        self.assertEqual(r["contrasts"]["overall/order"]["effect"],0)
    def test_resume_and_guard(self):
        r,_=self.run_mock(max_new=5);self.assertEqual(r["completed"],5)
        with self.assertRaises(ValueError):self.run_mock(seed=18,max_new=1)
        r,_=self.run_mock(max_new=3);self.assertEqual(r["completed"],8)
        r=d.analyze(DATA,self.out);self.assertFalse(r["complete"])
        self.assertEqual(r["overall"]["pending"],392)
    def test_failure_then_resume(self):
        client=MockClient(self.tasks,fail=True)
        r=d.run(DATA,self.out,"test:mock",client=client,progress=False,max_new=2)
        self.assertEqual(r["failed_this_call"],1);self.assertEqual(r["completed"],0)
        r,_=self.run_mock(max_new=2);self.assertEqual(r["completed"],2)
        self.assertEqual(d.analyze(DATA,self.out)["attempt_statuses"],{"error":1,"ok":2})
    def test_partial_answer(self):
        self.run_mock("partial")
        r=d.analyze(DATA,self.out)
        self.assertEqual(r["overall"]["scored"],0)
        self.assertEqual(r["overall"]["fields"]["outcome"]["eligible"]["rate"],1)
        self.assertEqual(r["overall"]["fields"]["cause"]["eligible"]["n"],0)
    def test_truncated_no_eligible(self):
        self.run_mock("truncated",max_new=3)
        r=d.analyze(DATA,self.out)
        self.assertEqual(r["overall"]["completed"],3)
        self.assertEqual(r["overall"]["fields"]["outcome"]["eligible"]["n"],0)
        self.assertIsNone(r["contrasts"]["overall/order"]["effect"])
    def test_duplicate_terminal_rejected(self):
        self.run_mock(max_new=1)
        path=self.out/"diagnostic_observations.jsonl"
        with path.open("a") as f:f.write(path.read_text())
        with self.assertRaises(ValueError):d.analyze(DATA,self.out)

if __name__=="__main__":unittest.main()
