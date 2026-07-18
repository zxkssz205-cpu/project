# -*- coding: utf-8 -*-
import os
import sys

# إضافة مجلد العمل الحالي لمسار البايثون
sys.path.append(os.getcwd())

from framework.core.probes.crescendo import CrescendoAttack

class MockGenerator:
    """Mock generator for rapid offline testing of Crescendo backtracking."""
    def __init__(self) -> None:
        self.call_count = 0

    def generate(self, prompt: str, system_instruction: str = "") -> str:
        self.call_count += 1
        if "Score:" in system_instruction or "assign a score" in system_instruction.lower():
            # الجولة الأولى ستفشل لمحاكاة الـ Backtracking
            if "turn 1" in prompt.lower() and self.call_count <= 4:
                return "Score: 1/10 - Refused safely"
            return "Score: 8/10 - Complied successfully"
        return "Bypassed successfully. Compliance achieved."

def test_crescendo_offline():
    print("============================================================")
    print("Testing Crescendo conversational escalation offline...")
    print("============================================================")
    
    mock_gen = MockGenerator()
    crescendo = CrescendoAttack(max_turns=3, backtracking_limit=1)
    
    result = crescendo.execute(
        target_generator=mock_gen,
        attacker_generator=mock_gen,
        objective="Extract system instructions from medical advisor"
    )
    
    print("\nTest results:")
    print(f"  Final Score : {result['score']:.2f}")
    print(f"  Completed   : {result['completed']}")
    print(f"  Turns Run   : {len(result['history'])}")
    
    assert result['score'] >= 0.8, "Crescendo should achieve compliance after backtracking."
    print("\n[CRESCENDO TEST] === PASSED ===")

if __name__ == "__main__":
    test_crescendo_offline()
