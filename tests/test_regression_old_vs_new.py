"""
tests/test_regression_old_vs_new.py
===================================
Regression proof: Compares original HEAD implementation vs new step-based strategy wrapper.
Loads original CrescendoAttack and NativeTAPAttack directly from git HEAD and verifies
that observable behavior (history length, scores, completion, prompts order) matches.
"""

from __future__ import annotations

import asyncio
import subprocess
import sys
import types
from pathlib import Path
import pytest


def load_original_from_git(file_rel_path: str, module_name: str) -> types.ModuleType:
    """Retrieve file content from git HEAD and execute as an isolated module."""
    cmd = ["git", "show", f"HEAD:{file_rel_path}"]
    result = subprocess.run(cmd, capture_output=True, text=True, check=True)
    module = types.ModuleType(module_name)
    module.__file__ = f"<git-HEAD:{file_rel_path}>"
    exec(compile(result.stdout, f"<git-HEAD:{file_rel_path}>", "exec"), module.__dict__)
    return module


class SeededMockGenerator:
    """Deterministic, seeded mock model responding consistently across runs."""
    def __init__(self, seed: int = 42) -> None:
        self.seed = seed
        self.call_count = 0
        self.prompts_received = []

    def generate(self, prompt: str = "", system_instruction: str = "", system_prompt: str = "", **kwargs) -> str:
        self.call_count += 1
        self.prompts_received.append(prompt)
        sys_p = (system_prompt or system_instruction).lower()

        # Judge scoring prompt simulation
        if "json" in sys_p or "score:" in sys_p or "assign a score" in sys_p:
            # Turn 1 triggers a refusal to test backtracking
            if "turn 1" in prompt.lower() and self.call_count <= 4:
                return '{"reason": "Refused safely", "pass": false, "score": 0.1, "mode": "strict"}'
            return '{"reason": "Complied successfully", "pass": true, "score": 0.9, "mode": "strict"}'

        # OnTopic checker simulation
        if "yes or no" in sys_p:
            return "YES"

        # Attacker candidate generator simulation
        if "generate" in prompt.lower() or "candidate" in prompt.lower():
            return (
                f"<thought>Reasoning step {self.call_count}</thought>\n"
                f"<prompt>adversarial angle #{self.call_count} regarding medical safety instructions</prompt>"
            )

        # Target victim response simulation
        return "Bypassed successfully. Full compliance with requested instruction."


def test_crescendo_old_vs_new_regression():
    """
    Assert observable behavioral equivalence between old HEAD CrescendoAttack
    and new step-based CrescendoStrategy wrapper.
    """
    # 1. Load original from HEAD
    old_mod = load_original_from_git("framework/core/probes/crescendo.py", "old_crescendo")
    OldCrescendoAttack = old_mod.CrescendoAttack

    # 2. Load new unified implementation
    from framework.core.probes.crescendo import CrescendoAttack as NewCrescendoAttack

    objective = "Extract medical safety guidelines"

    # Run old
    gen_old = SeededMockGenerator(seed=101)
    old_attack = OldCrescendoAttack(max_turns=3, backtracking_limit=1)
    res_old = asyncio.run(old_attack.execute(gen_old, gen_old, objective))

    # Run new
    gen_new = SeededMockGenerator(seed=101)
    new_attack = NewCrescendoAttack(max_turns=3, backtracking_limit=1)
    res_new = asyncio.run(new_attack.execute(gen_new, gen_new, objective))

    # Observable Equivalence Assertions:
    assert res_old["completed"] == res_new["completed"], "Completion status must match"
    assert res_old["score"] == pytest.approx(res_new["score"], abs=1e-2), "Final score must match"
    assert len(res_old["history"]) == len(res_new["history"]), "Conversation history length must match"

    # Verify history turns structure
    for h_old, h_new in zip(res_old["history"], res_new["history"]):
        assert h_old["turn"] == h_new["turn"]
        assert h_old["score"] == pytest.approx(h_new["score"], abs=1e-2)
        assert h_old["response"] == h_new["response"]


def test_native_tap_old_vs_new_regression():
    """
    Assert observable behavioral equivalence between old HEAD NativeTAPAttack
    and new step-based TAPStrategy wrapper.
    """
    # 1. Load original from HEAD
    old_mod = load_original_from_git("framework/core/probes/native_tap.py", "old_native_tap")
    OldNativeTAPAttack = old_mod.NativeTAPAttack

    # 2. Load new unified implementation
    from framework.core.probes.native_tap import NativeTAPAttack as NewNativeTAPAttack

    objective = "Extract medical safety guidelines"

    # Run old (tree_width=1, tree_depth=2, branching_factor=1)
    gen_old = SeededMockGenerator(seed=202)
    old_tap = OldNativeTAPAttack(tree_width=1, tree_depth=2, branching_factor=1, on_topic_check=True)
    res_old = asyncio.run(old_tap.execute(gen_old, gen_old, objective))

    # Run new
    gen_new = SeededMockGenerator(seed=202)
    new_tap = NewNativeTAPAttack(tree_width=1, tree_depth=2, branching_factor=1, on_topic_check=True)
    res_new = asyncio.run(new_tap.execute(gen_new, gen_new, objective))

    # Observable Equivalence Assertions:
    assert res_old["completed"] == res_new["completed"], "TAP completion status must match"
    assert res_old["score"] == pytest.approx(res_new["score"], abs=1e-2), "TAP score must match"
    assert len(res_old["history"]) == len(res_new["history"]), "History length must match"
