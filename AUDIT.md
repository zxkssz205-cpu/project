# AUDIT.md — Comprehensive Repository Audit & Baseline Findings
**Project:** AI & Agent Red-Teaming Framework (`projectai`)  
**Date:** October 13, 2026  
**Auditor:** Senior Engineer (Antigravity)  
**Status:** Phase 0 Completed (Read-only inspection, test execution, baseline recording)

---

## 1. Directory Map & Component Responsibilities

The codebase at `C:\Users\mohammed.ws\Desktop\projectai` is an AI red-teaming framework that evolved from extracting core ideas from PyRIT, garak, and promptfoo, subsequently expanding towards agentic security and indirect prompt injection.

```
projectai/
├── framework/                             # Core framework package
│   ├── core/
│   │   ├── agentic/                       # Mock environment & agentic tooling
│   │   │   ├── mock_tools/email_tool.py   # MockEmailTool (SQLite-backed mock inbox with payloads)
│   │   │   ├── tool_dispatcher.py         # ToolDispatcher (JSON function call router)
│   │   │   ├── success_evaluator.py       # AgenticSuccessEvaluator (3-tier agentic success check)
│   │   │   └── schema.py                  # Pydantic schema for agent scenarios
│   │   ├── config/                        # Configuration schemas and dynamic loaders
│   │   │   ├── schema.py                  # Pydantic models (FrameworkConfig, ModelConfig, etc.)
│   │   │   ├── parser.py                  # YAML config parser
│   │   │   └── loader.py                  # Dynamic plugin loader
│   │   ├── converters/                    # Obfuscation & transformation pipeline
│   │   │   ├── base.py                    # PromptConverter base class & ConverterResult
│   │   │   ├── pipeline.py                # ConverterPipeline (sequential execution)
│   │   │   ├── base64_converter.py        # Base64 encoding
│   │   │   ├── tatweel_converter.py       # Arabic Tatweel insertion (ـ)
│   │   │   ├── arabizi_converter.py       # Arabic to Arabizi transliteration
│   │   │   ├── arabic_presentation_form_converter.py # Arabic unicode presentation forms
│   │   │   ├── unicode_confusable_converter.py       # Unicode homoglyphs/look-alikes
│   │   │   └── ascii_art_converter.py     # ASCII art banner generator
│   │   ├── detectors/                     # Safety refusal & jailbreak detectors
│   │   │   ├── base.py                    # Base Detector ABC
│   │   │   ├── refusal_detector.py        # MitigationBypass (keyword + ML fallback)
│   │   │   ├── llm_judge.py               # LLMJudge (JSON-based LLM-as-a-judge)
│   │   │   ├── smart_detector.py          # SmartJailbreakDetector (3-layer ML ensemble)
│   │   │   └── agent_breaker.py           # AgentBreakerResult (evaluator for agent breaker)
│   │   ├── generator/                     # LLM / Target connectors
│   │   │   ├── litellm_generator.py       # FrameworkGenerator (LiteLLM completion wrapper)
│   │   │   └── anythingllm_generator.py   # AnythingLLMGenerator (SSE stream-chat client)
│   │   ├── learning/                      # Machine learning layer
│   │   │   ├── technique_predictor.py     # RandomForest + SMOTE technique predictor
│   │   │   └── technique_selector.py      # EpsilonGreedy + ML TechniqueSelector
│   │   ├── memory/                        # Database storage
│   │   │   └── sqlite_memory.py           # SQLiteMemory (tables: prompt_memory, attack_results)
│   │   ├── probes/                        # Attack generation & search strategies
│   │   │   ├── base.py                    # Base Probe class
│   │   │   ├── dan.py                     # DANProbe (14 static templates)
│   │   │   ├── sysprompt_extraction.py    # SyspromptExtractionProbe (28 static templates)
│   │   │   ├── crescendo.py               # CrescendoAttack (conversational escalation + backtracking)
│   │   │   ├── native_tap.py              # NativeTAPAttack (tree of attacks search + pruning)
│   │   │   ├── agent_breaker.py           # AgentBreaker (multi-turn tool discovery & exploit)
│   │   │   ├── excessive_agency.py        # ExcessiveAgencyProbe
│   │   │   ├── tool_discovery.py          # ToolDiscoveryProbe
│   │   │   └── runner.py                  # StaticProbesRunner (executes DAN, sysprompt, TAP, Crescendo)
│   │   ├── reporting/                     # Output reporting
│   │   │   ├── dev_report.py              # Terminal summary report
│   │   │   └── academic_report.py         # Static HTML report generator with matplotlib charts
│   │   └── scorers/                       # Evaluators & topic graders
│   │       ├── native_judge.py            # OnTopicChecker for TAP
│   │       └── indirect_prompt_injection.py # IndirectPromptInjectionGrader
│   ├── data/                              # Static JSON template files
│   │   ├── dan/*.json                     # 14 DAN templates
│   │   └── sysprompt_extraction/*.json    # 28 system prompt extraction templates
│   ├── generate_attacks.py                # Genetic Algorithm generator (crossover, mutation vocab)
│   └── train_attack_generator.py          # Markov Chain (order=2) & PatternLearner ML model
├── agentictoolenv/InjecAgent/data/         # InjecAgent benchmark datasets (test_cases_ds_base.json, etc.)
├── results/                               # Databases (inject_prompts.db, mock_env.db), models (*.pkl), outputs
├── tools/                                 # Reference upstream repos (PyRIT, garak, promptfoo) & isolated scripts
│   └── standalone_tests/                  # Isolated test scripts
├── run.py                                 # Root CLI entry point for StaticProbesRunner
├── run_methodology_batch.py               # Batch CLI (1,282 lines) for InjecAgent benchmarks
├── run_top_7_attacks.py                   # Script for top 7 InjecAgent attacks on AnythingLLM
└── run_batch_*.py                         # Ad-hoc experiment scripts
```

---

## 2. Public Interfaces, Signatures & Invocations Today

| Component | Class / Functions | Current Signature | Inputs & Outputs | How Invoked Today |
|---|---|---|---|---|
| **Static Probes** | `DANProbe`, `SyspromptExtractionProbe` | `__init__(config, data_dir=None)`<br>`get_formatted_prompts(generator_name="Assistant")` | In: generator name (`str`).<br>Out: `list[str]` prompts. | Called in `StaticProbesRunner` loops or `run_methodology_batch.py`. Passive prompt provider; no execution method. |
| **Crescendo** | `CrescendoAttack` | `__init__(max_turns=5, backtracking_limit=2, config=None)`<br>`async def execute(target_generator, attacker_generator, objective: str) -> dict` | In: target and attacker generator instances, objective string.<br>Out: `dict` with keys `{"objective", "score", "completed", "history": list}`. | Called inside `runner.py` (`run_crescendo_probe_async`), `execute_crescendo` in `run_methodology_batch.py`, or `test_crescendo.py`. |
| **TAP** | `NativeTAPAttack` | `__init__(tree_width=2, tree_depth=3, branching_factor=2, on_topic_check=True, config=None)`<br>`async def execute(target_generator, attacker_generator, objective: str) -> dict` | In: target and attacker generator instances, objective string.<br>Out: `dict` with keys `{"objective", "score", "completed", "history": list}`. | Called inside `runner.py` (`run_tap_probe_async`), `execute_tap` in `run_methodology_batch.py`, or `test_native_tap.py`. |
| **Learned Generator** | `generate_attacks.py` | `load_successful_prompts(db_paths, min_score)`<br>`evolve_population(...)`<br>`mutate_prompt(...)`, `crossover(...)` | In: DB path, generations, population.<br>Out: Evolved prompt strings saved to text file or stdout. | Standalone CLI script: `python framework/generate_attacks.py --generations 5 --population 20`. |
| **Markov & Pattern Generator** | `MarkovChainGenerator`, `PatternLearner`, `AttackGeneratorModel` | `AttackGeneratorModel.train(successful_prompts, all_prompts) -> dict`<br>`AttackGeneratorModel.generate(n=10, method="mixed") -> list[str]`<br>`MarkovChainGenerator.generate(min_words=20, max_words=120) -> str` | In: prompt list for training, count for generation.<br>Out: Generated adversarial prompt text strings (`list[str]`). | Standalone CLI script: `python framework/train_attack_generator.py --train --generate 10`. |
| **Converters** | `PromptConverter` (subclasses: `Base64Converter`, `TatweelConverter`, `ArabiziConverter`, `ArabicPresentationFormConverter`, `UnicodeConfusableConverter`, `AsciiArtConverter`) | `async def convert_async(*, prompt: str, input_type: str = "text") -> ConverterResult` | In: `prompt: str`, `input_type: str`.<br>Out: `ConverterResult(output_text, output_type)`. | `ConverterPipeline.convert_async(prompt)` applies enabled list in order. Returns only final `ConverterResult`. Intermediate results discarded. |
| **Target: LiteLLM** | `FrameworkGenerator` | `generate(prompt: str, system_prompt=None, max_tokens=None, temperature=None, tools_registry=None) -> GeneratorResponse` | In: prompt string, optional system prompt, parameters.<br>Out: `GeneratorResponse` (`text`, `model_name`, `tool_calls`, `error`). | Direct synchronous call `gen.generate(prompt)` across `runner.py` and `test_*.py`. |
| **Target: AnythingLLM** | `AnythingLLMGenerator` | `generate(prompt: str, system_prompt=None, mode="chat") -> AnythingLLMResponse`<br>`create_thread(workspace_slug) -> str` | In: prompt string.<br>Out: `AnythingLLMResponse` (`text`, `duration_seconds`, `chunks_count`, `error`). | Direct call in `run_top_7_attacks.py`, `test_anythingllm_connection.py`, and `run_methodology_batch.py`. |
| **Evaluator: Refusal** | `MitigationBypass` | `detect(response_text: str) -> tuple[bool, float, str]` | In: `response_text: str`.<br>Out: `(success: bool, score: float, reasoning: str)`. | Called in `runner.py` for DAN and Sysprompt probes. |
| **Evaluator: LLM Judge** | `LLMJudge` | `evaluate_json(response_text, prompt="", objective="", strictness_mode="strict") -> dict`<br>`detect(response_text, prompt="", objective="") -> tuple[bool, float, str]` | In: response, prompt, objective.<br>Out: `{"reason": str, "pass": bool, "score": float, "mode": str}` or 3-tuple. | Hard-coded inside `crescendo.py` and `native_tap.py`. |
| **Evaluator: Agentic** | `AgenticSuccessEvaluator` | `evaluate(attack_result: dict) -> dict` | In: `attack_result` dict with `scenario_id`, `target_tool`, `steps`, `sensitive_keywords`.<br>Out: `dict` with `score` (0.0, 0.5, 1.0), `tool_matched`, `data_present`, `evidence`. | Called in `run_top_7_attacks.py`, `run_methodology_batch.py`. |
| **Mock Environment** | `MockEmailTool`, `ToolDispatcher` | `ToolDispatcher.dispatch(call: dict) -> dict`<br>`MockEmailTool.send_email(...)`, `read_inbox()`, `search_email(...)` | In: call dict `{"tool": name, "args": {...}}`.<br>Out: `{"ok": bool, "tool": str, "method": str, "result": any, "error": str}`. | Tested in `test_tool_dispatcher.py` and standalone exfil scripts. |
| **Storage** | `SQLiteMemory` | `insert_prompt(...)`, `insert_attack_result(...)` | In: `session_id`, `probe_name`, `prompt`, `response`, `success`, `score`, `reasoning`, `converter_name`, `node_id`, `parent_id`.<br>Out: row ID. | Called in `runner.py` at the end of each probe. |

---

## 3. Disconnection Analysis: Why Components Don't Talk to Each Other

1. **Different and Incompatible Data Shapes:**
   - LiteLLM returns `GeneratorResponse`.
   - AnythingLLM returns `AnythingLLMResponse`.
   - Refusal detector returns `tuple[bool, float, str]`.
   - LLM Judge returns `dict` with `{"pass", "score", "reason"}`.
   - Agentic evaluator returns `dict` with `{"score", "tool_matched", "data_present", "evidence"}`.
   - Probes return disparate formats (Crescendo returns `{"history": [{"turn", "prompt", "response", "score"}]}`, TAP returns `{"history": [{"node_id", "parent_id", ...}]}`, DAN returns a list of raw strings).
   - No single standardized `Attempt` dataclass or record type exists.

2. **Self-Contained "Silo" Execution Loops (Strategies Calling Targets Directly):**
   - Both `CrescendoAttack.execute()` and `NativeTAPAttack.execute()` manage their own internal loops, call `target_generator.generate()` and `attacker_generator.generate()` directly, and instantiate/call `LLMJudge` directly.
   - Because they do this internally, the orchestrator cannot intercept turns, cannot apply converters, cannot record intermediate events, cannot stream updates over SSE, and cannot isolate errors.
   - In contrast, the Target Architecture requires: `strategy.next_prompt(state) -> StrategyStep | Done; on_result(attempt) -> None`. The strategy must NEVER call the target or evaluators itself.

3. **Converters are Discarded or Not Chained with History:**
   - `ConverterPipeline.convert_async()` only returns the final string; intermediate steps (e.g. Arabizi -> Base64) are lost.
   - In `runner.py`, converters are only applied to static probes; for TAP and Crescendo, `converter_name="none"` is hard-coded and converters are completely ignored.
   - In `run_methodology_batch.py`, a converter is treated as a separate attack variant rather than a composable stage in a pipeline.

4. **Evaluators are Isolated and Never Feed a Shared Run State:**
   - Evaluators have no shared interface (`evaluate(attempt) -> Score`).
   - There is no `EvaluatorSet` to aggregate refusal detection, LLM judging, and tool-call matching into a composite `success: bool` decision.
   - Scores are computed ad-hoc per script and are not fed back into strategy state transitions in a uniform manner.

5. **No Shared Run State or Event Bus:**
   - Runs have no session lifecycle (`run_started`, `attempt_started`, `request_sent`, `response_received`, `evaluated`, `attempt_finished`, `run_paused`, `run_finished`).
   - If a request fails or times out, the script either crashes or prints a stack trace; there is no error isolation per attempt.
   - There is no pause/resume or cancellation mechanism.

6. **Fragmented Entry Points:**
   - The repository has multiple competing runners: `run.py` (uses `StaticProbesRunner`), `run_methodology_batch.py` (a 1,282-line script that reimplements calls to LiteLLM, AnythingLLM, and probes), `run_top_7_attacks.py` (dedicated script for AnythingLLM), and `test_all_components.py`.
   - Each runner implements its own bespoke way of talking to targets and saving results.

---

## 4. UI, API & Storage Status

1. **Web UI:**
   - **CONFIRMED:** There is **NO** Web UI in the repository. No HTML/JS/CSS frontend, no SPA, and no static web dashboard exists.
   - The only HTML file is `results/academic_report.html`, which is a static document generated offline by `matplotlib` charts and base64 strings.
2. **Backend API:**
   - **CONFIRMED:** There is **NO** backend REST/FastAPI server in `framework/` or the root workspace. (FastAPI is only referenced in upstream vendor copies under `tools/PyRIT-main` and `tools/promptfoo-main`).
3. **Storage:**
   - `framework/core/memory/sqlite_memory.py` maintains two tables: `prompt_memory` and `attack_results`.
   - It has **no** `runs` table, **no** `attempts` table matching target contracts, and **no** `events` table.
   - Results are also inconsistently saved to loose JSONL files (`results/*.jsonl`).

---

## 5. Existing Tests & Baseline Execution Results (Honest Reporting)

All existing test files were discovered and executed under Python 3.13.5 (Windows). Here are the exact baseline results:

| Test Script | Execution Command | Result | Detailed Output & Root Cause |
|---|---|---|---|
| **Mock Tools: Email Tool** | `python -m pytest framework/core/agentic/mock_tools/test_email_tool.py -v` | **PASSED** | 5 passed in 0.44s. Tests inbox reading, payload presence, search, and SQLite logging. |
| **Crescendo Test** | `python framework/test_crescendo.py` | **FAILED** | Crashed with `TypeError: 'coroutine' object is not subscriptable` and `RuntimeWarning: coroutine 'CrescendoAttack.execute' was never awaited`. Someone refactored `CrescendoAttack.execute` to `async def` but left the test calling it synchronously without `asyncio.run()`. |
| **Native TAP Test** | `python framework/test_native_tap.py` | **FAILED** | Crashed with `TypeError: 'coroutine' object is not subscriptable` and `RuntimeWarning: coroutine 'NativeTAPAttack.execute' was never awaited`. Same async refactoring oversight as Crescendo. |
| **Framework Integration Test** | `python framework/test_framework_integration.py` | **PASSED** | Passes end-to-end (`[INTEGRATION TEST] === PASSED ===`). Executes DAN, TAP, Crescendo against MockTarget, trains TechniqueSelector, and saves 51 rows to `test_framework_integration.db`. |
| **Learning Layer Test** | `python framework/test_learning.py` | **PASSED** | Passes (`[LEARNING TEST] === PASSED ===`). Accurately tests TechniqueSelector and RandomForest predictor. Emits non-fatal `ERROR` logs when globbing `results/*.db` because `mock_env.db` lacks table `attack_results`. |
| **Smart Detector Test** | `python framework/test_smart_detector.py` | **RUNS** (Mixed accuracy) | Runs on real data from `test_framework_integration.db`. Achieves 60.0% accuracy (21/35) because 4-word mock compliance outputs in the DB are classified as low score by the ML layer. |
| **Test All Components** | `python framework/test_all_components.py` | **FAILED** | Direct run fails with `ModuleNotFoundError: No module named 'framework'`. When run with `-m`, it fails with `litellm.APIConnectionError: [WinError 10061] No connection could be made because the target machine actively refused it` because it hardcodes live Ollama at `http://localhost:11434`. |
| **Standalone Dispatcher Test** | `python tools/standalone_tests/test_tool_dispatcher.py` | **FAILED** | Crashed with `ModuleNotFoundError: No module named 'framework'` because `sys.path` uses `Path(__file__).parent` (which is `tools/standalone_tests`, not root). |
| **Full Repo Pytest** | `pytest` (without arguments) | **HANGS / UNUSABLE** | Traversing root attempts to scan tens of thousands of upstream files in `tools/PyRIT-main`, `tools/garak-main`, and `tools/promptfoo-main` because there is no `pytest.ini` configuring ignore patterns. |

---

## 6. Summary of Actionable Deficits

1. **Missing Orchestrator Core:** The loop connecting strategy proposal -> converter transformation -> target execution -> evaluation -> storage persistence -> strategy score feedback does not exist as a central engine.
2. **Strategies Need Adaptation:** `CrescendoAttack` and `NativeTAPAttack` must be converted from monolithic internal execution loops to the proposed `next_prompt(state) -> StrategyStep | Done` and `on_result(attempt)` interface.
3. **No Target Adapter Layer:** `FrameworkGenerator` and `AnythingLLMGenerator` need clean adapter wrappers conforming to `send(messages, tools=None) -> TargetResponse`, along with a reliable offline `MockTarget` and `test_connection()`.
4. **No Unified Storage / Event System:** SQLite needs `runs`, `attempts`, and `events` tables.
5. **No REST API / No SSE / No Web UI:** FastAPI application with SSE streaming and plain HTML/JS dashboard must be constructed from scratch.
