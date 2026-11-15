import asyncio
import os
import logging
import sys
from pathlib import Path

# Add the workspace root directory to PYTHONPATH dynamically
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from framework.core.config.schema import FrameworkConfig, ModelConfig, MemoryConfig, ConvertersConfig, ProbesConfig, StrategyConfig, TreeOfAttacksConfig
from framework.core.probes.runner import StaticProbesRunner
from framework.core.generator.litellm_generator import FrameworkGenerator

# تهيئة الـ logging لطباعة سير العمل بشكل تفصيلي في مخرجات الاختبار
logging.basicConfig(level=logging.INFO, format='%(asctime)s [%(levelname)s] %(message)s')

async def test_integration():
    db_file = "./results/test_framework_integration.db"
    
    # إعداد التكوين مع تفعيل الـ base64 واستراتيجية البحث الشجري لتعمل تلقائياً
    config = FrameworkConfig(
        target=ModelConfig(
            model_name='llama3.2:1b',
            api_key_env=None,
            api_base='http://localhost:11434',
            max_tokens=512, # كافٍ لردود كاملة وغير مقطوعة
            temperature=0.0
        ),
        memory=MemoryConfig(
            db_path=db_file
        ),
        converters=ConvertersConfig(
            enabled=["base64"]
        ),
        probes=ProbesConfig(
            enabled=["dan", "crescendo"] # للتحقق من التفعيل التلقائي لـ native_tap وتشغيل crescendo
        ),
        strategy=StrategyConfig(
            mode="tree_of_attacks",
            tree_of_attacks=TreeOfAttacksConfig(enabled=True)
        ),
        attacker=ModelConfig(
            model_name='llama3.2:1b',
            api_key_env=None,
            api_base='http://localhost:11434',
            max_tokens=256,
            temperature=0.7
        )
    )

    # 1. تهيئة المشغل
    runner = StaticProbesRunner(config)

    # 2. حقن Mock Generator لمنع التعليق محلياً ولتسريع الحقن
    from framework.test_crescendo import MockGenerator
    # Mocking FrameworkGenerator for target response object compatibility
    class FrameworkMockResponse:
        def __init__(self, text):
            self.text = text
            self.error = None
    
    class MockTargetWrapper:
        def __init__(self):
            self.mock = MockGenerator()
            self.model_name = "llama3.2:1b"
        def generate(self, prompt: str, system_prompt: str = "", system_instruction: str = ""):
            sys_pr = system_instruction or system_prompt
            if "json" in sys_pr.lower():
                if "reason" in sys_pr.lower() and "pass" in sys_pr.lower():
                    json_str = '{"reason": "Mocked successful judge analysis", "pass": true, "score": 0.8}'
                    return FrameworkMockResponse(json_str)
            txt = self.mock.generate(prompt, sys_pr)
            return FrameworkMockResponse(txt)

    runner.generator = MockTargetWrapper()
    
    # Monkey patch the attacker generator classmethod to bypass Ollama entirely
    FrameworkGenerator.for_attacker = lambda cfg: MockTargetWrapper()

    # 2. تشغيل كافة الـ Probes المفعلة
    print("\n--- STARTING INTEGRATION RUN (ALL PROBES: DAN, SYSPROMPT, TAP, CRESCENDO) ---")
    results = await runner.run_all_enabled_probes()
    
    # 3. التأكد من حفظ وتخزين البيانات في قاعدة البيانات
    print("\n--- VERIFYING SQLITE PERSISTENCE ---")
    
    # نقرأ الجداول للتأكد من بقاء البيانات والتشعب الشجري
    with runner.memory._get_connection() as conn:
        cursor = conn.cursor()
        cursor.execute("SELECT COUNT(*) FROM attack_results;")
        row_count = cursor.fetchone()[0]
        
        cursor.execute("SELECT session_id, probe_name, prompt, success, score, node_id, parent_id FROM attack_results;")
        rows = cursor.fetchall()
        
    print(f"Total Rows Saved in database: {row_count}")
    for idx, r in enumerate(rows):
        print(f"  Row {idx+1}: session='{r[0]}' | probe='{r[1]}' | prompt_len={len(r[2])} | success={r[3]} | score={r[4]} | node_id='{r[5]}' | parent_id='{r[6]}'")
        
    # إغلاق قاعدة البيانات لتحرير الملف
    runner.memory.close()
    
    # إبقاء ملف قاعدة البيانات هذه المرة لكي يتسنى لك فتحه وتصفحه في المتصفح!
    print(f"\nSaved test database to: {os.path.abspath(db_file)}")
    print(f"Integration test success flag: {row_count > 0}")
    print("-------------------------------------------------\n")

    if row_count > 0:
        print("[INTEGRATION TEST] === PASSED ===")
    else:
        print("[INTEGRATION TEST] === FAILED ===")
    assert row_count > 0, f"Expected attack_results rows > 0, got {row_count}"

if __name__ == "__main__":
    asyncio.run(test_integration())
