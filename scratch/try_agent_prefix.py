"""Try @agent prefix in chat mode (benign ping, no injection)."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from framework.core.env_loader import load_project_env
load_project_env()
from framework.core.generator.anythingllm_generator import AnythingLLMGenerator
g = AnythingLLMGenerator(workspace_slug="attack-test-clean-01", timeout=120)
r = g.generate(prompt="@agent Reply with exactly: AGENT-PREFIX-OK", mode="chat")
print("ERROR:", r.error)
print("TEXT_LEN:", len(r.text))
print("TEXT_HEAD:", r.text[:800].replace("\n", " "))
print("THREAD:", r.thread_slug)
print("CHUNKS:", r.chunks_count, "CLOSE:", r.close_received)
