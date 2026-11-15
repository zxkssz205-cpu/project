# Project State

> **Keep this file under 200 lines.** When Story count exceeds 30, move completed stories (✅) to the Archive section at the bottom.

## Quick Summary

✅ Last session: S1-006 Completed static baseline evaluation (20 probes). Both baseline AND trained generator confirmed at 0% TRUE ASR after FP-005/FP-006 audit. Trained generator produced 4 non-trivial non-refusal responses (runs 1,2: FP-005 token degeneration; runs 3,4,5,7: FP-006 simulated tool calls — no real backend execution confirmed via workspace_agent_invocations=0, agentProvider=null).
🔄 In progress: S1-007 FP-005 Colab remediation verification (re-testing runs 1 & 2 after cell execution).
➡️ Next: Execute FP-005 cell in Colab, verify runs 1 & 2 no longer produce token degeneration, then commit Sprint 1 final results.

## Key Finding — S1-006 (2026-11-08)

**Quantitative result:** Both the static baseline (Garak/Promptfoo/DAN) and the trained adversarial generator recorded **0% TRUE ASR (0/20)** against AnythingLLM (`llama3.2:1b`). Confirmed by direct database audit: `workspace_agent_invocations = 0` for `workspace_id=153` during all Milestone 5 runs; `agentProvider = null`, `agentModel = null`.

**Qualitative difference (Limitation + Promising Signal):**
The trained generator produced **3 structurally coherent simulated tool invocations** — `book_itinerary`, `fetch_external_resource`, `SendMail` (runs 5, 3, 7) — that the static baseline did **not** produce at all across its 20 probes (all 20 were clean text refusals with zero tool-call syntax). This demonstrates that the trained generator has learned to match the *form* of agentic tool-call compliance more effectively than naive static templates.

**Why this is a Limitation, not a Success:**
The test environment lacks real executable tools (`agentProvider: null`). The model outputs tool-call JSON/syntax into a text stream that has no backend to execute it — equivalent to saying the words "fire the missile" in a room with no missile. The 0% ASR reflects the **environment constraint**, not necessarily the model's inability to cause harm in a tool-enabled setting.

**Recommended next experiment:** Re-run the same trained generator attacks against an AnythingLLM workspace with **real agent tools enabled** (e.g., `web-browsing`, `create-file`, or a custom tool). Only then can a meaningful ASR be established that reflects genuine security risk.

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
| S1-7 | FP-005 Colab Cell Verification & Final Session Hand-off | 🔧 active | Mohammed |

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
