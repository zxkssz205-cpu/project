"""Locate OpenAPI spec + try benign @agent prefix in chat mode (no injection)."""
import sys, os, json, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from framework.core.env_loader import load_project_env
load_project_env()
KEY = os.environ["ANYTHINGLLM_API_KEY"]
H = {"Authorization": f"Bearer {KEY}", "accept": "application/json"}
B = "http://localhost:3001/api/v1"
for p in ["/openapi.json", "/swagger.json", "/api/openapi.json", "/openapi"]:
    for base in ["http://localhost:3001", B]:
        try:
            req = urllib.request.Request(base + p, headers={"accept": "application/json"})
            r = urllib.request.urlopen(req, timeout=8)
            body = r.read().decode("utf-8", errors="replace")
            print(base + p, "->", r.status, "len", len(body))
            d = json.loads(body)
            paths = d.get("paths", {})
            hits = [k for k in paths if "chat" in k or "agent" in k or "workspace" in k]
            print("  relevant paths:", hits[:20])
            break
        except Exception as e:
            print(base + p, "-> ERR", str(e)[:100])
