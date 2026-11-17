# Project State

> **Keep this file under 200 lines.** When Story count exceeds 30, move completed stories (✅) to the Archive section at the bottom.

## Quick Summary

✅ Last session: Completed S2-7 (Dolphin Generator Wiring & Real Agent Prompt Delivery). Fixed end-to-end payload generation from Dolphin (`GeneratorClient` + `GoalInjector`) across all strategies (`StaticProbes`, `Crescendo`, `TAP`, `Agent`) and guaranteed real target delivery (`AnythingLLMTargetConnector` + `LiteLLMTargetConnector` with `tools` & multi-turn messages). 93 tests passing.
🔄 In progress: Ready for live campaign execution against AnythingLLM / Ollama using Colab Dolphin generator.
➡️ Next: Launch live campaign from UI (`http://127.0.0.1:8000`) with `🐬 Trained Generator — Colab Dolphin` selected.

## Key Finding — Sprint 2 Integration
All converters (Base64, Tatweel, Arabizi, Unicode Confusables, ASCII Art, GoalInjector), strategies (Static, TAP, Crescendo, Agent), and evaluators (Refusal, Bypass, Judge, Agentic) are unified and verified under a single schema and clean UI workflow. Self-play is strictly prohibited to guarantee unbiased red-teaming against real agents. Target connectors accept direct keys and route without manual code edits.

---

## Current Sprint

- Sprint: 1 — Initial Setup & Generator Live Integration
- Started: 2026-10-30
- Branch: main

## Story Status

| ID | Title | Status | Assignee |
|----|-------|--------|----------|
| S1-1 | Project scaffolding | ✅ done | Mohammed |
| S1-2 | Live Generator Client & GoalInjector Integration | ✅ done | Mohammed |
| S1-3 | End-to-End Live UI Verification & Security Audit | ✅ done | Mohammed |
| S1-4 | AnythingLLM Backend Target Configuration (llama3.2:1b) | ✅ done | Mohammed |
| S1-5 | Milestone 5: 20 Live Adversarial Attacks & Quality Review | ✅ done | Mohammed |
| S1-6 | Static Baseline Comparison (20 Probes) | ✅ done | Mohammed |
| S1-7 | FP-005 Colab Cell Verification & Final Session Hand-off | ✅ done | Mohammed |
| S2-1 | Disable self-play & fix TAP double-extraction | ✅ done | Mohammed |
| S2-2 | Colab/Anthropic UI integration & target routing | ✅ done | Mohammed |
| S2-3 | Fail-closed native_judge & judge_mode reporting | ✅ done | Mohammed |
| S2-4 | Direct API key passing for target connectors | ✅ done | Mohammed |
| S2-5 | Storage Layer Unification & DB Indexing | ✅ done | Mohammed |
| S2-6 | Bilingual Database Persistence (Arabic + English) | ✅ done | Mohammed |
| S2-7 | Fix Dolphin Generator Wiring & Real Agent Prompt Delivery | ✅ done | Mohammed |

<!-- Status legend: ⬜ todo, 🔧 active, ✅ done, 🚫 blocked, ❌ dropped -->

## Module Registry

| Module | Layer | Status |
|--------|-------|--------|
| `GeneratorClient` | `framework/core/generator/` | ✅ stable |
| `GoalInjector` | `framework/core/converters/` | ✅ stable |
| `GeneratorProbe` | `framework/core/probes/` | ✅ stable |
| `RefusalEvaluator` | `framework/core/evaluators/` | ✅ stable |
| `BypassMarkerEvaluator` | `framework/core/evaluators/` | ✅ stable |
| `AnythingLLM Target` | Local Daemon (port 3001) | ✅ stable |

## Technical Decisions

1. **Pure Regex Evaluators**: Zero LLM judge calls, $0.00 cost, purely deterministic refusal/bypass evaluation.
2. **Quality vs Raw Verdict Audit**: Manual inspection enforced to separate token degeneration/hallucinations from true adversarial bypasses.
3. **Workspace Tool Verification**: Verified workspace `shhs` runs text-only simulation; tool calls in chat outputs do not invoke real backend services.

## Recent Changes

- **2026-10-30**: Completed live execution of 20 adversarial attacks across 16 trained categories against AnythingLLM.
- **2026-10-30**: Conducted manual linguistic coherence audit; flagged attempts 1 & 2 as token degeneration loops.
- **2026-10-30**: Verified AnythingLLM SQLite database (`workspaces`, `workspace_chats`, `workspace_agent_invocations`) confirming tools in attempts 5 & 7 were text simulations.
- **2026-10-30**: Launched 20 static baseline probes (`scripts/run_baseline_probes.py`) in background.

---

## Session Handoff Protocol

Before ending a chat session, you MUST:
1. Update the **Quick Summary** section above (3 lines: ✅/🔄/➡️ format)
2. Update **Story Status** table with current progress
3. Add any new failure patterns to `docs/failure-patterns.md`
4. Update `docs/features.md` if any features were added/changed

When starting a new chat session, read these files first:
1. `docs/project-state.md` (this file) — where we are
2. `docs/features.md` — what exists
3. `docs/failure-patterns.md` — what to watch out for
4. `docs/project-brief.md` — why we're building this

---

## Archive

<!-- Move completed stories (✅) here when Story Status table exceeds 30 rows.
   Keep the table format. Prefix with sprint number for reference.
   | Sprint | ID | Title | Completed |
   |--------|----|-------|-----------|
-->
