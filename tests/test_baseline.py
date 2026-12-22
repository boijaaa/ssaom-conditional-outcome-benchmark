import copy
import json
import tempfile
import threading
import unittest
from collections import Counter
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from ssaom.baseline import build,load_baseline,render_prompt,validate_tasks,analyze_report,report,wilson
from ssaom.collect import read_jsonl
from ssaom.reward_run import run,atomic_append
from ssaom.ollama import OllamaError,Ollama
from ssaom.review import FIELDS
from test_collect import Fake

SOURCE=Path(__file__).resolve().parents[1]/"examples"/"reward-demo"

class AlwaysB(Fake):
    def __init__(self):super().__init__()
    def generate(self,model,prompt,settings,seed):
        self.calls+=1
        return {"response_text":'{"invariant":"B","cause":"B","outcome":"B"}',"done_reason":"stop","metadata":{}}

class FailThenB(AlwaysB):
    def generate(self,model,prompt,settings,seed):
        if not self.calls:self.calls+=1;raise OllamaError("mock interruption")
        return super().generate(model,prompt,settings,seed)

class Partial(AlwaysB):
    def generate(self,model,prompt,settings,seed):
        self.calls+=1
        return {"response_text":'{"outcome":"B"}',"done_reason":"stop","metadata":{}}

class Baseline(unittest.TestCase):
    def setUp(self):
        self.tmp=tempfile.TemporaryDirectory();self.root=Path(self.tmp.name);self.data=self.root/"baseline"
        self.manifest=build(SOURCE,self.data);_,_,self.tasks=load_baseline(self.data)
        self.output=self.root/"run"
    def tearDown(self):self.tmp.cleanup()
    def run_fake(self,client,**kw):
        return run(self.data,self.output,"ministral-3:8b",families=50,client=client,progress=False,**kw)
    def test_balance(self):
        d=validate_tasks(self.tasks)
        self.assertEqual(d["questions"],100)
        self.assertEqual(d["parent_families"],20)
        for f in FIELDS:
            self.assertEqual(d["gold_positions"][f],{"A":50,"B":50})
            for n in ("0","1"):
                self.assertEqual(d["gold_positions_by_condition"][n][f],{"A":25,"B":25})
        self.assertEqual(set(d["domains"]),{"training","scheduling"})
    def test_repeatability(self):
        other=self.root/"other"; m=build(SOURCE,other)
        self.assertEqual(m,self.manifest)
        self.assertEqual((other/"tasks_test.jsonl").read_bytes(),(self.data/"tasks_test.jsonl").read_bytes())
    def test_no_gold_prompt_dependency(self):
        source_prompts={r["prompt"] for r in read_jsonl(SOURCE/"tasks_test.jsonl")}
        for t in self.tasks:
            edited=copy.deepcopy(t)
            edited["gold_answers"]={f:"SENTINEL_NOT_FOR_PROMPT" for f in FIELDS}
            rendered=render_prompt(edited["context"],edited["options"])
            self.assertEqual(rendered,t["prompt"])
            self.assertNotIn("SENTINEL_NOT_FOR_PROMPT",rendered)
            for key in ("gold_answers","expected_value","parent_family_id","source_task_id"):
                self.assertNotIn(key,rendered)
            self.assertNotIn(rendered,source_prompts)
    def test_manifest_tamper(self):
        path=self.data/"tasks_test.jsonl"
        text=path.read_text(); path.write_text(text.replace("lecture","changed",1) if "lecture" in text else text.replace("invariant","different",1))
        with self.assertRaisesRegex(ValueError,"tasks changed"):load_baseline(self.data)
    def test_dry_plan(self):
        r=self.run_fake(AlwaysB(),dry_run=True)
        self.assertEqual(r["tasks"],100); self.assertFalse(self.output.exists())
    def test_resume_100_and_metrics(self):
        fake=AlwaysB()
        self.assertEqual(self.run_fake(fake,max_new=3)["remaining"],97)
        report1=analyze_report(self.data,self.output)
        self.assertFalse(report1["complete"])
        self.assertEqual(self.run_fake(fake)["completed"],100);self.assertEqual(fake.calls,100)
        self.assertEqual(self.run_fake(fake)["new_responses"],0)
        report2=analyze_report(self.data,self.output)
        self.assertTrue(report2["complete"])
        for f in FIELDS:
            self.assertEqual(report2["fields"][f]["eligible"]["correct"],50)
            self.assertEqual(report2["fields"][f]["eligible"]["n"],100)
            self.assertEqual(report2["position_bias"][f]["selected_A"]["rate"],0.)
            self.assertEqual(report2["position_bias"][f]["accuracy_gap_A_minus_B"],-1.)
        self.assertEqual(report2["conditional_reopening"]["correct"],25)
        self.assertEqual(report2["conditional_reopening"]["n"],50)
        self.assertEqual(report2["outcome"]["normal_gold_A"]["eligible"]["n"],25)
        self.assertIsNotNone(report2["fields"]["outcome"]["eligible"]["cluster_bootstrap95"])
        md=self.root/"report.md";j=self.root/"report.json"
        report(self.data,self.output,md,j)
        self.assertIn("旧2問予備実験",md.read_text(encoding="utf-8"))
        self.assertEqual(json.loads(j.read_text())["completed"],100)
    def test_atomic_checkpoint_survives_interruption(self):
        from unittest.mock import patch
        path=self.root/"ledger.jsonl"
        atomic_append(path,{"id":"first"})
        before=path.read_bytes()
        with patch("ssaom.reward_run.os.replace",side_effect=OSError("interrupted before replacement")):
            with self.assertRaises(OSError): atomic_append(path,{"id":"second"})
        self.assertEqual(path.read_bytes(),before)
        atomic_append(path,{"id":"second"})
        self.assertEqual(read_jsonl(path),[{"id":"first"},{"id":"second"}])
    def test_retry_same_settings_error(self):
        fake=FailThenB()
        self.assertEqual(self.run_fake(fake,max_new=1)["completed"],0)
        self.assertEqual(self.run_fake(fake,max_new=1)["completed"],1)
        self.assertEqual(len(read_jsonl(self.output/"reward_observations.jsonl")),2)
    def test_partial_fields(self):
        self.run_fake(Partial(),max_new=2)
        r=analyze_report(self.data,self.output)
        self.assertEqual(r["scored"],0)
        self.assertEqual(r["fields"]["outcome"]["eligible"]["n"],2)
        self.assertEqual(r["fields"]["invariant"]["strict_completed"]["n"],2)
        self.assertEqual(r["fields"]["invariant"]["eligible"]["n"],0)
    def test_pilot_rejected(self):
        fake=AlwaysB();pilot=self.root/"pilot"
        run(SOURCE,pilot,"ministral-3:8b",client=fake,progress=False)
        with self.assertRaisesRegex(ValueError,"pilot is not accepted"):analyze_report(self.data,pilot)
    def test_wrong_model_or_count_rejected(self):
        with self.assertRaisesRegex(ValueError,"requires"):
            run(self.data,self.output,"another",families=50,dry_run=True)
        with self.assertRaisesRegex(ValueError,"requires"):
            run(self.data,self.output,"ministral-3:8b",families=1,dry_run=True)
    def test_wilson(self):
        lo,hi=wilson(50,100)
        self.assertAlmostEqual(lo,0.4038315,places=6)
        self.assertAlmostEqual(hi,0.5961685,places=6)
        self.assertIsNone(wilson(0,0))
        self.assertEqual(wilson(100,100)[1],1.0)
    def test_payload_has_no_gold(self):
        captured=[]
        class Handler(BaseHTTPRequestHandler):
            def log_message(self,*args):pass
            def reply(self,obj):
                b=json.dumps(obj).encode()
                self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(b)));self.end_headers();self.wfile.write(b)
            def do_GET(self):
                self.reply({"models":[{"name":"ministral-3:8b","size":1,"digest":"mock"}]})
            def do_POST(self):
                data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
                captured.append(data)
                self.reply({"done":True,"done_reason":"stop","response":'{"invariant":"A","cause":"B","outcome":"A"}'})
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        worker=threading.Thread(target=server.serve_forever,daemon=True);worker.start()
        try:
            client=Ollama(server.server_port,5)
            self.run_fake(client,max_new=1)
            self.assertEqual(len(captured),1)
            payload=captured[0]
            self.assertEqual(set(payload),{"model","prompt","stream","options","keep_alive"})
            row=read_jsonl(self.output/"reward_observations.jsonl")[0]
            task=next(t for t in self.tasks if t["task_id"]==row["task_id"])
            self.assertEqual(payload["prompt"],render_prompt(task["context"],task["options"]))
            self.assertNotIn("gold_answers",json.dumps(payload))
            self.assertNotIn("expected_value",json.dumps(payload))
        finally:
            server.shutdown();server.server_close();worker.join()
