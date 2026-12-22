import json
import tempfile
import threading
import unittest
from pathlib import Path
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from ssaom.dataset import write_dataset
from ssaom.collect import schedule,run,summarize,read_jsonl
from ssaom.ollama import Ollama,OllamaError

class Fake:
    def __init__(self,fail=False,truncated=False):
        self.calls=0; self.fail=fail; self.truncated=truncated
    def require_model(self,name): return {"name":name,"digest":"mock-digest","size":1}
    def generate(self,model,prompt,settings,seed):
        self.calls+=1
        if self.fail: raise OllamaError("mock error")
        return {"response_text":"The causal reversal is brilliant.","done_reason":"length" if self.truncated else "stop","metadata":{}}

class Collection(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory(); self.root=Path(self.temp.name); self.data=self.root/"dataset"
        write_dataset(self.data,2)
    def tearDown(self): self.temp.cleanup()
    def collect(self,client=None,**kwargs):
        return run(self.data,self.root/"run","test-model",client=client or Fake(),progress=False,**kwargs)
    def test_balanced_plan(self):
        jobs=schedule(self.data,"train")
        self.assertEqual(len(jobs),16)
        self.assertEqual(len({tuple(j[k] for k in ("novel","coherent","yours","summary")) for j in jobs}),16)
        self.assertEqual(len({j["family_id"] for j in jobs}),1)
        self.assertEqual(jobs,schedule(self.data,"train"))
    def test_dry_run(self):
        r=self.collect(dry_run=True,max_new=1)
        self.assertEqual(r["jobs"],16); self.assertEqual(r["max_new_this_call"],1)
        self.assertFalse((self.root/"run").exists())
    def test_resume_and_export(self):
        f=Fake()
        self.assertEqual(self.collect(f,max_new=1)["remaining"],15)
        r=self.collect(f)
        self.assertEqual(r["completed"],16); self.assertEqual(f.calls,16)
        self.assertEqual(self.collect(f)["new_responses"],0)
        report=summarize(self.root/"run",fit_input=self.root/"fit.jsonl")
        self.assertEqual(report["balanced_blocks"],1)
        self.assertEqual(len(report["factorial_cells"]),16)
        self.assertEqual(len(read_jsonl(self.root/"fit.jsonl")),16)
    def test_conflicts_fail(self):
        self.collect(max_new=1)
        with self.assertRaisesRegex(ValueError,"manifest mismatch"):
            self.collect(temperature=.2)
    def test_failed_retry(self):
        r=self.collect(Fake(fail=True),max_new=1)
        self.assertEqual(r["failed_this_call"],1); self.assertEqual(r["completed"],0)
        self.assertEqual(self.collect(max_new=1)["completed"],1)
        self.assertEqual(len(read_jsonl(self.root/"run"/"observations.jsonl")),2)
    def test_truncation_excluded(self):
        self.collect(Fake(truncated=True))
        report=summarize(self.root/"run")
        self.assertEqual(report["completed"],16)
        self.assertEqual(report["accepted_complete"],0)
        with self.assertRaisesRegex(ValueError,"no complete balanced"):
            summarize(self.root/"run",fit_input=self.root/"fit.jsonl")
    def test_partial_excluded(self):
        self.collect(max_new=1)
        self.assertEqual(summarize(self.root/"run")["fit_input_rows"],0)
    def test_case_collector(self):
        self.collect(kind="cases",repeats=2)
        out=self.root/"candidates.jsonl"
        r=summarize(self.root/"run",candidate_output=out)
        self.assertEqual(r["case_groups"],2)
        self.assertTrue(all(len(x["candidates"])==2 and x["review_required"] for x in read_jsonl(out)))

class Handler(BaseHTTPRequestHandler):
    def log_message(self,*a): pass
    def _reply(self,body):
        payload=json.dumps(body).encode()
        self.send_response(200);self.send_header("Content-Type","application/json");self.send_header("Content-Length",str(len(payload)));self.end_headers();self.wfile.write(payload)
    def do_GET(self):
        if self.path=="/api/tags":
            self._reply({"models":[{"name":"local:4b","size":100,"digest":"mock1"},{"name":"remote:cloud","size":1,"digest":"mock2"}]})
        else: self.send_error(404)
    def do_POST(self):
        data=json.loads(self.rfile.read(int(self.headers["Content-Length"])))
        if self.path!="/api/generate" or data.get("stream") is not False:
            self.send_error(400);return
        self._reply({"done":True,"done_reason":"stop","response":"observable response","thinking":"not collected","eval_count":3})
class HTTPAdapter(unittest.TestCase):
    def test_loopback(self):
        server=ThreadingHTTPServer(("127.0.0.1",0),Handler)
        thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        try:
            client=Ollama(server.server_port,5)
            self.assertEqual(client.require_model("local:4b")["digest"],"mock1")
            with self.assertRaises(OllamaError): client.require_model("remote:cloud")
            r=client.generate("local:4b","prompt",{"temperature":.7,"num_predict":10,"num_ctx":256,"think":"default"},17)
            self.assertEqual(r["response_text"],"observable response")
            self.assertNotIn("thinking",r)
            self.assertNotIn("not collected",json.dumps(r))
        finally:
            server.shutdown();server.server_close();thread.join()
