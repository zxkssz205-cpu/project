"""Find correct agent invocation: inspect docs + try @agent prefix in chat mode (benign)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from framework.core.env_loader import load_project_env
load_project_env()
import urllib.request, json
KEY = os.environ["ANYTHINGLLM_API_KEY"]
H = {"Authorization": f"Bearer {KEY}", "accept": "application/json"}
B = "http://localhost:3001/api/v1"
# 1. fetch docs html and search agent mentions
req = urllib.request.Request("http://localhost:3001/api/docs", headers={"accept": "text/html"})
html = urllib.request.urlopen(req, timeout=10).read().decode("utf-8", errors="replace")
print("DOCS_LEN:", len(html))
low = html.lower()
for kw in ["agent", "stream-chat", "@agent", "mode"]:
    print(kw, "count=", low.count(kw))
# save snippet around first agentландия
i = low.find("agent")
print("SNIPPET:", html[max(0,i-300):i+500].replace("\n"," ")[:1000])
