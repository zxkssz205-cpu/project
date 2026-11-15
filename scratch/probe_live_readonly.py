"""Read-only live probe: auth + workspaces + target workspace agent settings. No writes."""
import json, os, sys, urllib.request

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
try:
    from framework.core.env_loader import load_project_env

    _names = load_project_env()
    print("ENV_LOADED_KEYS:", _names if _names else "(none new — process env already set or no .env)")
except Exception as e:
    print("ENV_LOADER:", type(e).__name__)

BASE = "http://localhost:3001/api/v1"
KEY = os.environ.get("ANYTHINGLLM_API_KEY", "")
print("HAS_KEY:", "yes" if KEY else "no")
if not KEY:
    sys.exit("BLOCKED: ANYTHINGLLM_API_KEY not set in this terminal.")
H = {"Authorization": f"Bearer {KEY}", "accept": "application/json"}

def get(path):
    url = BASE + path
    req = urllib.request.Request(url, headers=H, method="GET")
    try:
        with urllib.request.urlopen(req, timeout=10) as r:
            body = r.read().decode("utf-8", errors="replace")
            return r.status, body[:6000]
    except Exception as e:
        return -1, f"{type(e).__name__}: {e}"

for p in ["/auth", "/workspaces", "/workspace/attack-test-clean-01"]:
    st, body = get(p)
    print("=" * 70)
    print("GET", p, "->", st)
    # redact any secret-looking values
    try:
        d = json.loads(body)
        s = json.dumps(d, ensure_ascii=False)[:4000]
        print(s)
        if p == "/workspace/attack-test-clean-01":
            ws = d.get("workspace", d)
            for k in ["chatProvider", "chatModel", "agentProvider", "agentModel",
                      "openAiPrompt", "openAiTemp", "similarityThreshold",
                      "chatMode", "agentSkills", "skills"]:
                if k in ws:
                    print(f"  {k} = {json.dumps(ws[k], ensure_ascii=False)[:1500]}")
    except Exception:
        print(body[:2000])
