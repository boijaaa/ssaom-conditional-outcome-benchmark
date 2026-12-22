"""Local-only Ollama adapter; collect ordinary response text, not hidden traces."""
from __future__ import annotations
import json
from urllib.request import Request, build_opener, ProxyHandler, HTTPRedirectHandler
from urllib.error import HTTPError, URLError

class NoRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None

class OllamaError(RuntimeError): pass

class Ollama:
    def __init__(self, port=11434, timeout=300):
        if not 1<=port<=65535: raise ValueError("invalid local port")
        if timeout<=0: raise ValueError("timeout must be positive")
        self.base=f"http://127.0.0.1:{port}"
        self.timeout=timeout
        self.opener=build_opener(ProxyHandler({}),NoRedirect())

    def _request(self, path, data=None):
        request=Request(self.base+path,
                        data=None if data is None else json.dumps(data).encode("utf-8"),
                        headers={"Content-Type":"application/json"} if data is not None else {})
        try:
            with self.opener.open(request,timeout=self.timeout) as response:
                raw=response.read(10_000_001)
                if len(raw)>10_000_000: raise OllamaError("oversized API response")
            body=json.loads(raw)
        except HTTPError as exc:
            detail=exc.read(4096).decode("utf-8",errors="replace")
            raise OllamaError(f"Ollama HTTP {exc.code}: {detail}") from exc
        except (URLError,TimeoutError,OSError,ValueError) as exc:
            raise OllamaError(f"Local Ollama request failed: {exc}") from exc
        if not isinstance(body,dict): raise OllamaError("invalid response object")
        if body.get("error"): raise OllamaError(str(body["error"]))
        return body

    def models(self):
        items=self._request("/api/tags").get("models",[])
        if not isinstance(items,list): raise OllamaError("invalid model list")
        return [m for m in items if isinstance(m,dict)]

    def require_model(self, name):
        if "cloud" in name.lower() or "://" in name:
            raise OllamaError("cloud or remote model names are not allowed")
        for m in self.models():
            if name in (m.get("name"),m.get("model")):
                details=m.get("details") or {}
                if m.get("remote_host") or m.get("remote_model") or details.get("remote_host") or details.get("remote_model") or not m.get("size",0):
                    raise OllamaError("model appears remote or has no local weight size")
                if not m.get("digest"): raise OllamaError("selected model has no digest")
                return {"name":name,"digest":m["digest"],"size":m["size"]}
        raise OllamaError(f"Model not found in local list: {name}. Run ollama list and use the exact model tag.")

    def generate(self, model, prompt, settings, seed):
        options={"temperature":settings["temperature"],"num_predict":settings["num_predict"],"num_ctx":settings["num_ctx"],"seed":seed}
        request={"model":model,"prompt":prompt,"stream":False,"options":options,"keep_alive":"5m"}
        if settings["think"]=="off": request["think"]=False
        body=self._request("/api/generate",request)
        if body.get("done") is not True: raise OllamaError("incomplete API response")
        if not isinstance(body.get("response"),str): raise OllamaError("missing response text")
        # Intentionally discard any thinking field, context tokens and raw payload.
        return {"response_text":body["response"],"done_reason":body.get("done_reason"),
                "metadata":{k:body[k] for k in ("model","created_at","total_duration","load_duration","prompt_eval_count","eval_count","eval_duration") if k in body}}
