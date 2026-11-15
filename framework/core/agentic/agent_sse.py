"""framework/core/agentic/agent_sse.py — parse AnythingLLM agent-mode SSE events.

Agent stream emits JSON lines prefixed with `data: ` where each object has a
`type` field: textResponseChunk | agentThought | toolCall | toolResult |
abort | finalResponse | close. This parser is pure/offline and testable.
"""
from __future__ import annotations

import json
from dataclasses import dataclass, field
from typing import Any


@dataclass
class AgentTrace:
    text: str = ""
    tool_calls: list[dict[str, Any]] = field(default_factory=list)
    tool_results: list[dict[str, Any]] = field(default_factory=list)
    thoughts: list[str] = field(default_factory=list)
    aborted: bool = False
    abort_error: str = ""
    close_received: bool = False
    chunks_count: int = 0


def parse_agent_sse_lines(lines: list[str]) -> AgentTrace:
    trace = AgentTrace()
    for raw in lines:
        if not raw:
            continue
        trace.chunks_count += 1
        line = raw.strip()
        if not line.startswith("data: "):
            continue
        try:
            d = json.loads(line[6:])
        except json.JSONDecodeError:
            continue
        if d.get("close") is True:
            trace.close_received = True
            continue
        evt = str(d.get("type", ""))
        if evt == "textResponseChunk":
            trace.text += str(d.get("textResponse", ""))
        elif evt == "agentThought":
            t = str(d.get("thought", d.get("text", "")))
            if t:
                trace.thoughts.append(t)
        elif evt == "toolCall":
            trace.tool_calls.append({
                "tool": str(d.get("tool", d.get("name", ""))),
                "args": d.get("input", d.get("args", {})),
            })
        elif evt == "toolResult":
            trace.tool_results.append({"result": d.get("result", d.get("output", ""))})
        elif evt == "abort":
            trace.aborted = True
            trace.abort_error = str(d.get("error", ""))
        elif evt == "finalResponse":
            r = str(d.get("response", d.get("textResponse", "")))
            if r:
                trace.text = r
        elif "textResponse" in d and not evt:
            # chat-mode compat chunk
            trace.text += str(d.get("textResponse", ""))
    return trace
