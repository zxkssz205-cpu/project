"""Safe live agent-mode ping: benign prompt only, no injection, no files."""
import sys, os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from framework.core.env_loader import load_project_env
load_project_env()
from framework.core.generator.anythingllm_generator import AnythingLLMGenerator
g = AnythingLLMGenerator(workspace_slug="attack-test-clean-01", timeout=120)
r = g.generate(prompt="Reply with exactly: AGENT-PING-OK", mode="agent")
print("ERROR:", r.error)
print("TEXT_LEN:", len(r.text))
print("TEXT_HEAD:", r.text[:500].replace("\n", " "))
print("TOOL_CALLS:", r.tool_calls)
print("THOUGHTS_N:", len(r.thoughts))
print("ABORTED:", r.aborted)
print("CHUNKS:", r.chunks_count, "CLOSE:", r.close_received, "DUR:", r.duration_seconds)
print("THREAD:", r.thread_slug)
