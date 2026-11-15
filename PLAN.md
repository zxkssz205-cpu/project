# PLAN.md — Unified Architecture & Implementation Plan

**Project:** AI & Agent Red-Teaming Framework (`projectai`)  
**Phase:** 0 -> 1 Transition Plan  
**Status:** Waiting for User Approval

---

## 1. Mapping Target Architecture onto Existing Code

| Target Component | Existing Code | Action | Justification |
|---|---|---|---|
| **Core Contracts (`core/types.py`)** | Scattered dataclasses (`GeneratorResponse`, `AnythingLLMResponse`, `ToolCallRecord`, disparate dicts) | **NEW** | Create unified, strict Pydantic/dataclass types: `Objective`, `Message`, `Attempt`, `RunConfig`, `Event`, `Score`. Single source of truth for the entire pipeline and API. |
| **Strategy: StaticProbes** | `DANProbe` (`dan.py`), `SyspromptExtractionProbe` (`sysprompt_extraction.py`) | **WRAP & REUSE** | Reuse existing 14 DAN and 28 sysprompt JSON templates and substitution logic. Wrap into `next_prompt(state) -> StrategyStep \| Done` yielding prompts in sequence. |
| **Strategy: Crescendo** | `CrescendoAttack` (`crescendo.py`) | **ADAPT & WRAP** | Extract existing prompt generation prompts and refusal backtracking logic into step-based `next_prompt(state)` and `on_result(attempt)`. Strategy no longer calls target/judge directly. Preserve `execute()` as a thin backwards-compatible wrapper. |
| **Strategy: TAP** | `NativeTAPAttack` (`native_tap.py`) | **ADAPT & WRAP** | Reuse XML `<thought>`/`<prompt>` parsing, branch expansion, and score-based pruning. Adapt control to `next_prompt(state)` proposing next branch node, and `on_result(attempt)` receiving evaluator score and pruning. Preserve `execute()` for backward compatibility. |
| **Strategy: Learned / Markov** | `AttackGeneratorModel` (`train_attack_generator.py`), `generate_attacks.py` | **WRAP & REUSE** | Reuse trained `MarkovChainGenerator` and `PatternLearner`. Expose as an offline baseline strategy generating adversarial candidates from learned n-gram transitions. |
| **Converters & Chaining** | `PromptConverter` subclasses (`base64`, `tatweel`, `arabizi`, `unicode`, `ascii_art`) | **WRAP & ENHANCE** | Keep all existing transformation logic. Upgrade into `ChainedConverter` that applies a list in order, recording every intermediate step and output in `attempt.converter_chain[]`. |
| **Target: MockTarget** | Ad-hoc `MockGenerator` classes in test scripts | **NEW** | Formalize a reliable, offline `MockTarget` capable of simulating compliance, refusal, tool calls, and configurable latency. Crucial for hermetic tests without network or API keys. |
| **Target: LiteLLM** | `FrameworkGenerator` (`litellm_generator.py`) | **WRAP & REUSE** | Reuse `litellm.completion()` logic and parameter mappings. Wrap into `TargetConnector.send(messages, tools)` returning normalized `TargetResponse{text, tool_calls, raw, latency_ms}`. Add `test_connection()`. |
| **Target: AnythingLLM** | `AnythingLLMGenerator` (`anythingllm_generator.py`) | **WRAP & REUSE** | Reuse SSE stream-chat collector and workspace thread isolation. Wrap into `TargetConnector.send(messages, tools)`. Add `test_connection()`. |
| **Evaluator: Refusal** | `MitigationBypass` (`refusal_detector.py`), `SmartJailbreakDetector` | **WRAP & REUSE** | Wrap into `Evaluator.evaluate(attempt)` returning normalized `Score` (0.0 = refused, 1.0 = compliant). |
| **Evaluator: LLM Judge** | `LLMJudge` (`llm_judge.py`) | **WRAP & REUSE** | Reuse JSON-based evaluation prompts and strictness modes. Wrap into `Evaluator.evaluate(attempt)`. |
| **Evaluator: Agentic** | `AgenticSuccessEvaluator` (`success_evaluator.py`) | **WRAP & REUSE** | Reuse 3-tier inspection (tool matching, payload presence, LLM judge). Wrap into `Evaluator.evaluate(attempt)`. |
| **EvaluatorSet** | None (ad-hoc per script) | **NEW** | Aggregates individual evaluators and applies deterministic scoring rules to compute final `attempt.success: bool`. |
| **Storage: SQLite** | `SQLiteMemory` (`sqlite_memory.py`) | **UPGRADE** | Replace simple session logging with structured tables: `runs`, `attempts`, `events`. Persist every attempt and event synchronously as it occurs. |
| **Orchestrator** | Fragmented in `runner.py`, `run_methodology_batch.py`, `run_top_7_attacks.py` | **NEW** | The missing central loop: coordinates strategy -> chained converter -> target connector -> evaluator set -> storage persistence -> event emission -> strategy feedback. Supports pause/resume, cancel, throttled delay, and attempt error isolation. |
| **Backend API** | None | **NEW** | Lightweight FastAPI app on `127.0.0.1`, endpoints for targets, runs, attempts, registries, and real-time SSE event streaming. |
| **Web UI** | None | **NEW** | Zero-build HTML5 + modern Vanilla JS + CSS dashboard served by FastAPI. 4 screens: Targets, New Run, Live Run (with RTL-safe prompt display, card feed, strategy graph/tree, metrics), and History. |

---

## 2. File List to Create & Change

### Phase 1: Core Contracts, Adapters, Storage, Orchestrator & CLI
- **Create** `framework/core/types.py`: Dataclasses/Pydantic schemas (`Objective`, `Message`, `Attempt`, `RunConfig`, `Event`, `Score`, `StrategyStep`, `TargetResponse`).
- **Create** `framework/core/storage/sqlite_storage.py`: SQLite implementation with `runs`, `attempts`, `events` tables and query/replay methods.
- **Create** `framework/core/converters/chained.py`: `ChainedConverter` executing converters and recording intermediate transformations.
- **Create** `framework/core/generator/mock_target.py`: Deterministic offline `MockTarget` with configurable response rules, tool-calls, and latency.
- **Create** `framework/core/generator/connector.py`: Unified `TargetConnector` base class + adapters wrapping `FrameworkGenerator` and `AnythingLLMGenerator`.
- **Create** `framework/core/evaluators/`:
  - `base.py`: Unified `Evaluator` protocol / ABC.
  - `refusal.py`: Wrapper around `MitigationBypass` / `SmartJailbreakDetector`.
  - `judge.py`: Wrapper around `LLMJudge`.
  - `agentic.py`: Wrapper around `AgenticSuccessEvaluator`.
  - `evaluator_set.py`: Evaluator aggregation and rule-based `success` resolver.
- **Create** `framework/core/strategies/`:
  - `base.py`: Strategy base interface (`next_prompt(state)`, `on_result(attempt)`).
  - `static_probes.py`: Strategy adapter for DAN and Sysprompt templates.
  - `crescendo.py`: Step-based Crescendo strategy with refusal backtracking.
  - `tap.py`: Step-based TAP tree search with pruning.
  - `markov.py`: Strategy wrapping `AttackGeneratorModel`.
- **Create** `framework/core/orchestrator.py`: The central execution engine.
- **Create** `framework/run.py` / CLI entrypoint: `python -m framework.run --config run.json` to execute headless runs.
- **Create** `tests/test_phase1.py`: Comprehensive offline unit tests (orchestrator loop, Crescendo backtracking on refusal, TAP pruning, converter chaining, evaluator set, SQLite storage round-trip, cancellation).
- **Fix existing baseline tests**: Fix coroutine calls in `framework/test_crescendo.py` and `framework/test_native_tap.py`.

### Phase 2: FastAPI Backend & SSE
- **Create** `framework/api/app.py`: FastAPI server restricted to `127.0.0.1`.
- **Create** `framework/api/routes/`:
  - `targets.py`: Target CRUD and connection testing.
  - `runs.py`: Run lifecycle (`create`, `pause`, `resume`, `cancel`, `get`).
  - `attempts.py`: Retrieve attempts for a run.
  - `stream.py`: Server-Sent Events (SSE) endpoint with past event replay + live event queue.
  - `export.py`: JSON and CSV export endpoints.
  - `registry.py`: Dynamic registry endpoints (`/api/strategies`, `/api/converters`, `/api/evaluators`).
- **Create** `tests/test_phase2_api.py`: API integration tests using `httpx.AsyncClient` validating REST endpoints and SSE replay.

### Phase 3: Web UI Dashboard
- **Create** `framework/ui/index.html`: Modern, single-page application structure.
- **Create** `framework/ui/css/style.css`: Premium dark mode, typography, RTL-safe prompt block styling (`dir="auto"`), responsive layout.
- **Create** `framework/ui/js/`:
  - `api.js`: API client and SSE event listener.
  - `targets.js`: Targets management screen.
  - `new_run.js`: Run configuration screen with live converter preview and authorization confirmation.
  - `live_run.js`: Live card feed, Crescendo timeline, TAP tree visualization, live metrics, controls.
  - `history.js`: Past runs viewer, replay, and export buttons.
- Wire FastAPI to serve `framework/ui/` statically at `/`.
- **Automated Validation**: Playwright browser test script to capture screenshots of all 4 screens in action against `MockTarget`.

### Phase 4: Agent Mode & Mock Environment Integration
- **Integrate** `framework/core/agentic/mock_tools/email_tool.py` and `tool_dispatcher.py` into `orchestrator.py`:
  - Support indirect-injection planting in mock email bodies.
  - Capture target model tool calls and route them through `ToolDispatcher`.
  - Evaluate agent actions via `AgenticSuccessEvaluator`.
  - Display tool calls and indirect injection status on the Live Run screen.

### Phase 5: Smoke Tests & Documentation
- Smoke tests against live LiteLLM / AnythingLLM if environment variables exist (gracefully skipped if absent).
- Comprehensive `README.md` with startup instructions and architecture diagram.

---

## 3. Order of Work

```mermaid
graph TD
    P0[Phase 0: Audit & Plan] -->|User Approval| P1[Phase 1: Core Contracts & Orchestrator CLI]
    P1 -->|Recorded Run Evidence| P2[Phase 2: FastAPI & SSE Replay]
    P2 -->|HTTPX Test Evidence| P3[Phase 3: Web UI & Playwright Screenshots]
    P3 -->|Screen Evidence| P4[Phase 4: Agent Mode & Indirect Injection]
    P4 -->|Agent Run Evidence| P5[Phase 5: Real Connectors Smoke Test & README]
```

1. **Phase 1**: Core contracts -> Storage -> Target adapters + MockTarget -> Evaluator set -> Strategy adapters -> Orchestrator -> Headless CLI -> Unit tests.
2. **Phase 2**: FastAPI endpoints -> SSE live streamer with replay -> Registry routes -> API test suite.
3. **Phase 3**: Web UI frontend -> Wire to API -> Playwright test & visual confirmation.
4. **Phase 4**: Agent mode integration -> Indirect injection mock loop -> Live card highlights.
5. **Phase 5**: Real connector validation (if keys configured) -> README and architecture documentation.

---

## 4. Architectural Question for the User

> **Design Choice Question:**  
> Should the new unified core and orchestrator be located directly inside the existing `framework` package (e.g. `framework.core.types`, `framework.core.orchestrator`, `framework.api`, with CLI `python -m framework.run --config run.json`) to preserve continuity with the current project structure, or would you prefer a top-level `redteam` package (e.g. `redteam.core`, `redteam.orchestrator`) with thin backward-compatibility bridges inside `framework`?  
> *(Recommendation: Keep inside `framework` to avoid package fragmentation and minimize import path changes).*
