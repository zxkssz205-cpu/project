"""Full read-only dump of attack-test-clean-01 workspace + skill endpoint probes."""
import json, os, sys, urllib.request, urllib.error
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from framework.core.env_loader import load_project_env
load_project_env()
KEY = os.environ.get("ANYTHINGLLM_API_KEY", "")
assert KEY, "BLOCKED: no key"
H = {"Authorization": f"Bearer {KEY}", "accept": "application/json"}
B = "http://localhost:3001/api/v1"

def get(p):
    try:
        req = urllib.request.Request(B + p, headers=H, method="GET")
        with urllib.request.urlopen(req, timeout=10) as r:
            return r.status, r.read().decode("utf-8", errors="replace")
    except urllib.error.HTTPError as e:
        return e.code, e.read().decode("utf-8", errors="replace")[:500]
    except Exception as e:
        return -1, f"{type(e).__name__}: {e}"

st, body = get("/workspace/attack-test-clean-01")
print("STATUS:", st)
d = json.loads(body)
ws = d.get("workspace", d)
if isinstance(ws, list):
    ws = ws[0]
print("KEYS:", sorted(ws.keys()))
for k, v in ws.items():
    if k in ("threads", "documents"):
        print(f"{k}: count={(len(v) if isinstance(v, list) else v)}")
        continue
    s = json.dumps(v, ensure_ascii=False)
    if "key" in k.lower() or "secret" in k.lower() or "token" in k.lower():
        print(f"{k}: [REDACTED]")
    else:
        print(f"{k} = {s[:800]}")
print("=" * 70)
for p in ["/system/agent-skills", "/system/agents", "/system/available-chat-models",
          "/workspaces", "/workspace/attack-test-clean-01/thread/new"]:
    st2, b2 = get(p) if not p.endswith("thread/new") else (-2, "SKIP-POST-ONLY")
    print(p, "->", st2, b2[:300].replace("\n", " "))
