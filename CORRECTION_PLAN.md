# CORRECTION_PLAN.md — P0/P1/P2/P3 (show before executing P1+)

## P0 — immediate (secrets + test gate) — EXECUTE NOW
1. **P0-1 Hardcoded AnythingLLM key in docs/scripts**
   - Why: secret leak, contradicts env-only claim.
   - Files: [`EXECUTION_INSTRUCTIONS.md`](EXECUTION_INSTRUCTIONS.md:11), [`run_top_7_attacks.py`](run_top_7_attacks.py:31)
   - Fix: replace with `YOUR_KEY_HERE` placeholder; script requires env (fail-loud, no setdefault secret).
   - Verify: grep for `ZTSERJM` returns 0 hits.
   - Risk: low (docs-only + fail-loud). Effort: S.
2. **P0-2 AnythingLLMGenerator DB-secret fallback**
   - Why: bypasses env-only key claim (reads AnythingLLM desktop sqlite).
   - Files: [`anythingllm_generator.py`](framework/core/generator/anythingllm_generator.py:124)
   - Fix: env-only, raise RuntimeError if missing. No DB read.
   - Verify: unit test init without env raises; grep `anythingllm.db` in generator = 0.
   - Risk: low-medium (breaks machines relying on fallback — intended). Effort: S.
3. **P0-3 `/api/runs` mock gate must honor FRAMEWORK_ALLOW_MOCK**
   - Why: const False breaks own unit tests (`target_ref:mock`).
   - Files: [`runs.py`](framework/api/routes/runs.py:40), [`tests/test_api.py`](tests/test_api.py:92)
   - Fix: `ALLOW_MOCK_TARGETS = os.getenv("FRAMEWORK_ALLOW_MOCK")=="1"`; tests set env via conftest/monkeypatch (no network).
   - Verify: pytest tests/test_api.py -k "mock or run" passes offline.
   - Risk: low. Effort: S.

## P1 — real-wiring hardening (SHOW BEFORE EXEC — pending approval)
4. **P1-1 Attacker self-play explicit + no silent fallback** — already fail-loud; add integration test proving ATTACKER_NOT_CONFIGURED surfaces in run events. Files: orchestrator/strategies/tests. Verify: pytest. Risk: low. Effort: S.
5. **P1-2 AnythingLLM Ollama silent-fallback audit** — confirm fallback never triggers silently; add `disable_fallback` flag + warning event. Verify: code read + test. Risk: med. Effort: M.
6. **P1-3 results/ secret-adjacent files (.keyfile/.session_token/runs.db)** — gitignore + rotation guidance, never commit keys. Verify: gitignore + ls. Risk: low. Effort: S.

## P2 — training/generator truth (pending approval)
7. **P2-1 Dolphin/QLoRA vs Markov truth label** — UI/README must label generator as Markov/RF-GBM unless adapter proof added. Add `GENERATOR_PROVENANCE.md` (UNVERIFIED for Dolphin). Verify: file exists, UI badge. Effort: S.
8. **P2-2 Reproduce ML metrics or mark UNVERIFIED** — run technique_predictor training on seeded data, record log to results/training_log_repro.txt or label numbers UNVERIFIED. No network. Effort: M.

## P3 — polish (pending approval)
9. Live end-to-end vs real model (needs Ollama/AnythingLLM service — manual, service-gated).
10. Framework B exclusion check + report-freeze compliance pass.
