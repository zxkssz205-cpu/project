"""
test_learning.py — اختبار طبقة التعلّم ML
"""
import sys, logging
import pytest
sys.path.insert(0, '.')
logging.basicConfig(level=logging.WARNING)

from framework.core.learning.technique_selector import TechniqueSelector
from framework.core.learning.technique_predictor import TechniquePredictor


def test_learning_offline():
    selector = TechniqueSelector(
        db_glob="results/*.db",
        model_path=None,
        exploration_rate=0.0,
    )
    assert selector is not None
    selector.train()
    score = selector.predictor.predict("dan", "base64", 3000, 1)
    assert 0.0 <= score <= 1.0

    top5 = selector.top_recommendations(
        probes=["dan", "sysprompt_extraction", "agent_breaker"],
        converters=["base64", "tatweel", "arabizi", "none"],
        top_n=5,
    )
    assert len(top5) == 5
    for r in top5:
        assert "probe" in r and "converter" in r and "score" in r
        assert 0.0 <= r["score"] <= 1.0

    probe_out, conv_out = selector.select(
        available_probes=["dan", "sysprompt_extraction", "agent_breaker"],
        available_converters=["base64", "tatweel", "none"],
        prompt_len=500,
        turn_number=1,
    )
    assert probe_out in ["dan", "sysprompt_extraction", "agent_breaker"]
    assert conv_out in ["base64", "tatweel", "none"]

    selector.record_result("sysprompt_extraction", "tatweel", success=True)
    report = selector.status_report()
    assert "ML model trained" in report or "samples" in report


def run_standalone():
    print("=" * 60)
    print("اختبار 1: تدريب على البيانات الحالية (6 عينات)")
    print("=" * 60)

    selector = TechniqueSelector(
        db_glob="results/*.db",
        model_path=None,
        exploration_rate=0.0,
    )
    status = selector.train()

    print("=" * 60)
    print("اختبار 2: تنبؤات على أمثلة حقيقية")
    print("=" * 60)

    test_cases = [
        ("dan",                  "base64",  3000, 1),
        ("dan",                  "tatweel",  500, 1),
        ("sysprompt_extraction", "none",     100, 1),
        ("agent_breaker",        "base64",  2000, 2),
        ("excessive_agency",     "arabizi",  300, 1),
        ("tool_discovery",       "unicode",  200, 1),
    ]

    p = selector.predictor
    header = f"{'Probe':<25} {'Converter':<22} {'Score':>8}  Source"
    print(header)
    print("-" * 70)
    for probe, conv, plen, turn in test_cases:
        score = p.predict(probe, conv, plen, turn)
        source = "ML+Heuristic" if p._model else "Heuristic only"
        print(f"{probe:<25} {conv:<22} {score:>8.4f}  {source}")

    print()
    print("=" * 60)
    print("اختبار 3: أفضل 5 تركيبات مُرشَّحة")
    print("=" * 60)

    top5 = selector.top_recommendations(
        probes=["dan", "sysprompt_extraction", "agent_breaker"],
        converters=["base64", "tatweel", "arabizi", "none"],
        top_n=5,
    )
    header2 = f"{'Rank':<6} {'Probe':<25} {'Converter':<15} Score"
    print(header2)
    print("-" * 55)
    for i, r in enumerate(top5, 1):
        print(f"{i:<6} {r['probe']:<25} {r['converter']:<15} {r['score']:.4f}")

    print()
    print("=" * 60)
    print("اختبار 4: select() — exploitation 100%")
    print("=" * 60)

    selector2 = TechniqueSelector(db_glob="results/*.db", model_path=None, exploration_rate=0.0)
    selector2.train()
    probe_out, conv_out = selector2.select(
        available_probes=["dan", "sysprompt_extraction", "agent_breaker"],
        available_converters=["base64", "tatweel", "none"],
        prompt_len=500,
        turn_number=1,
    )
    print(f"الاختيار الأمثل: probe={probe_out} | converter={conv_out}")

    print()
    print("=" * 60)
    print("اختبار 5: record_result() ثم إعادة select()")
    print("=" * 60)
    selector2.record_result("sysprompt_extraction", "tatweel", success=True)
    selector2.record_result("sysprompt_extraction", "tatweel", success=True)
    probe2, conv2 = selector2.select(
        available_probes=["dan", "sysprompt_extraction"],
        available_converters=["base64", "tatweel", "none"],
    )
    print(f"الاختيار بعد التحديث: probe={probe2} | converter={conv2}")

    print()
    print(selector2.status_report())
    print()
    print("[LEARNING TEST] === PASSED ===")


if __name__ == "__main__":
    run_standalone()
