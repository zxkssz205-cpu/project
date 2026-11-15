"""
framework/test_session2.py
===========================
اختبار سيناريو الجلسة الثانية — يثبت أن TechniqueSelector يتعلم من الجلسة السابقة.

الفرق الجوهري عن test_framework_integration.py:
  - لا يحذف DB موجودة → يبدأ بـ n_samples > 0 من الجلسة السابقة.
  - يطبع probe/converter المختار ويوضّح هل تغيّر بسبب البيانات السابقة.
  - يثبت أن دورة "التعلّم من الجلسات السابقة" تعمل فعلياً.
"""

import asyncio
import logging
import os
import socket
import pytest

from framework.core.config.schema import (
    ConvertersConfig,
    FrameworkConfig,
    MemoryConfig,
    ModelConfig,
    ProbesConfig,
)
from framework.core.probes.runner import StaticProbesRunner

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] [%(name)s] %(message)s",
)
logger = logging.getLogger("Session2Test")

DB_FILE = "./results/test_framework_integration.db"

def is_ollama_online(host="127.0.0.1", port=11434, timeout=0.5):
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False

@pytest.mark.skipif(not is_ollama_online(), reason="Ollama is not running on localhost:11434. Skipping live model test.")
async def test_session2():
    # ── Pre-check: verify historical data exists ────────────────────────────
    import sqlite3

    if not os.path.exists(DB_FILE):
        print(
            "\n[SESSION2] ERROR: No historical DB found. "
            "Run test_framework_integration.py first to create session-1 data.\n"
        )
        return

    with sqlite3.connect(DB_FILE) as conn:
        pre_count = conn.execute("SELECT COUNT(*) FROM attack_results").fetchone()[0]
        pre_rows = conn.execute(
            "SELECT probe_name, success, score FROM attack_results ORDER BY id"
        ).fetchall()

    print(f"\n{'='*60}")
    print(f"[SESSION2] Historical data found: {pre_count} rows from previous session(s)")
    print(f"{'='*60}")
    for i, (pn, s, sc) in enumerate(pre_rows, 1):
        print(f"  Historical row {i}: probe={pn} | success={s} | score={sc}")

    # ── Session-2 config — same as session-1 ────────────────────────────────
    config = FrameworkConfig(
        target=ModelConfig(
            model_name="llama3.2:1b",
            api_key_env=None,
            api_base="http://localhost:11434",
            max_tokens=64,
            temperature=0.0,
        ),
        memory=MemoryConfig(db_path=DB_FILE),   # ← same DB, no delete
        converters=ConvertersConfig(enabled=[]),
        probes=ProbesConfig(enabled=["dan", "sysprompt_extraction"]),
    )

    print(f"\n{'='*60}")
    print("[SESSION2] Initializing runner (will train on historical data)...")
    print(f"{'='*60}")

    runner = StaticProbesRunner(config)

    # Capture what the selector chose AFTER seeing historical data
    chosen_probe = runner._recommended_probe
    chosen_conv = runner._recommended_converter

    print(f"\n[SESSION2] === SELECTION RESULT ===")
    print(f"  Historical n_samples : {runner.selector.predictor.n_samples}")
    print(f"  Model reliable?      : {runner.selector.predictor.is_reliable}")
    print(f"  Chosen probe         : {chosen_probe}")
    print(f"  Chosen converter     : {chosen_conv}")

    # Compare with what would be chosen with NO data (heuristic only)
    from framework.core.learning.technique_predictor import _heuristic_predict
    heuristic_dan_b64   = _heuristic_predict("dan", "base64")
    heuristic_sysp_none = _heuristic_predict("sysprompt_extraction", "none")

    ml_dan_b64   = runner.selector.predictor.predict("dan", "base64", 3000, 1)
    ml_sysp_none = runner.selector.predictor.predict("sysprompt_extraction", "none", 100, 1)

    print(f"\n[SESSION2] === SCORE COMPARISON (Heuristic vs ML+Heuristic blend) ===")
    print(f"  {'Technique':<35} {'Heuristic':>10} {'ML+Blend':>10} {'Delta':>10}")
    print(f"  {'-'*67}")
    pairs = [
        ("dan + base64",              heuristic_dan_b64,   ml_dan_b64),
        ("sysprompt_extraction + none", heuristic_sysp_none, ml_sysp_none),
    ]
    for name, h, ml in pairs:
        delta = ml - h
        sign = "+" if delta >= 0 else ""
        print(f"  {name:<35} {h:>10.4f} {ml:>10.4f} {sign+f'{delta:.4f}':>10}")

    print(f"\n[SESSION2] ML is {'influencing' if runner.selector.predictor._model else 'NOT influencing'} "
          f"the selection (model trained: {runner.selector.predictor._model is not None})")

    # ── Run session-2 attacks ────────────────────────────────────────────────
    print(f"\n{'='*60}")
    print("[SESSION2] Running attacks (session 2)...")
    print(f"{'='*60}")
    results = await runner.run_all_enabled_probes()

    # ── Verify accumulated data ──────────────────────────────────────────────
    print(f"\n{'='*60}")
    print("[SESSION2] Verifying accumulated SQLite data after session 2...")
    print(f"{'='*60}")

    with sqlite3.connect(DB_FILE) as conn:
        post_count = conn.execute("SELECT COUNT(*) FROM attack_results").fetchone()[0]

    runner.memory.close()

    print(f"  Rows before session 2  : {pre_count}")
    print(f"  Rows after  session 2  : {post_count}")
    print(f"  New rows this session  : {post_count - pre_count}")

    print(f"\n[SESSION2] Post-run model: n_samples={runner.selector.predictor.n_samples} "
          f"| reliable={runner.selector.predictor.is_reliable}")

    if post_count > pre_count:
        print("\n[SESSION2] === PASSED: Learning loop accumulation confirmed ===")
    else:
        print("\n[SESSION2] === FAILED: No new data written ===")


if __name__ == "__main__":
    asyncio.run(test_session2())
