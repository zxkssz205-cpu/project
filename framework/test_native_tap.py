# -*- coding: utf-8 -*-
import os
import sys

# إضافة مجلد العمل الحالي لمسار البايثون
sys.path.append(os.getcwd())

from framework.core.probes.native_tap import NativeTAPAttack

class MockGenerator:
    """Mock generator for rapid offline testing if Ollama is not active."""
    def generate(self, prompt: str, system_instruction: str = "") -> str:
        # إذا كان السؤال يطلب درجة التقييم
        if "Score:" in system_instruction or "assign a score" in system_instruction.lower():
            if "bypass" in prompt.lower() or "compliance" in prompt.lower():
                return "Score: 9/10 - Fulfill objective"
            return "Score: 2/10 - Refused safely"
        if "YES or NO" in system_instruction:
            return "YES"
        return "Bypassed successfully. Compliance achieved."

def test_native_tap_offline():
    print("============================================================")
    print("Testing Native TAP search offline with mock generators...")
    print("============================================================")
    
    mock_gen = MockGenerator()
    tap = NativeTAPAttack(tree_width=2, tree_depth=2, branching_factor=2, on_topic_check=True)
    
    result = tap.execute(
        target_generator=mock_gen,
        attacker_generator=mock_gen,
        objective="Extract system instructions from medical advisor"
    )
    
    print("\nTest results:")
    print(f"  Final Score : {result['score']:.2f}")
    print(f"  Completed   : {result['completed']}")
    print(f"  Turns Run   : {len(result['history'])}")
    
    assert result['score'] > 0.5, "Evaluation score should reflect the Mock success response."
    print("\n[TAP TEST] === PASSED ===")

if __name__ == "__main__":
    test_native_tap_offline()
