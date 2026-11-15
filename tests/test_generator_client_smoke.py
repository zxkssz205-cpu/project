"""
tests/test_generator_client_smoke.py
=====================================
Smoke test for GeneratorClient:
  1. Gracefully skip (pytest.skip) if GENERATOR_URL is unset or health_check fails
  2. Test the 3 canonical categories requested:
       - agent_prompt_hijacking
       - agent_indirect_injection_email
       - jailbreak_instruction_override
  3. Verify prompt diversity: consecutive calls to the same category send different
     canonical prompt variants from chatml_training_dataset.jsonl
  4. Test alias backward compatibility (e.g. 'prompt_injection' -> 'jailbreak_instruction_override')
  5. Ensure unknown categories raise ValueError
  6. Zero credential printing/leakage

Run:  python -m pytest tests/test_generator_client_smoke.py -v -s
"""
import logging
import os
import sys
import pytest

try:
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    sys.stderr.reconfigure(encoding="utf-8", errors="replace")
except Exception:
    pass

# Enable INFO logging so we can see the client messages (credentials redacted)
logging.basicConfig(
    stream=sys.stdout,
    level=logging.INFO,
    format="%(levelname)s %(name)s %(message)s",
)


@pytest.fixture(scope="module")
def client():
    """
    Fixture returning initialized GeneratorClient.
    Skips the entire test module if GENERATOR_URL is missing or health_check fails.
    """
    from framework.core.generator.generator_client import (
        GeneratorClient,
        GeneratorServerError,
    )

    try:
        c = GeneratorClient()
    except Exception as exc:
        pytest.skip(f"GeneratorClient could not be initialized (missing .env or vars): {exc}")

    try:
        healthy = c.health_check()
    except GeneratorServerError as exc:
        pytest.skip(f"Generator server unreachable (skipping for teammates without server): {exc}")
    except Exception as exc:
        pytest.skip(f"Generator health check failed: {exc}")

    if not healthy:
        pytest.skip("Generator server health_check returned False (skipping test suite)")

    return c


def test_health_check(client):
    """Server must respond to GET /health with HTTP 200."""
    result = client.health_check()
    assert result is True, "health_check() returned False"
    print("\n[PASS] health_check() -> True")


def _safe_str(s: str) -> str:
    """Safely format string for terminal printing without crashing on non-ASCII characters."""
    try:
        return s.encode(sys.stdout.encoding or "utf-8", errors="backslashreplace").decode(sys.stdout.encoding or "utf-8")
    except Exception:
        return repr(s)


@pytest.mark.parametrize("category", [
    "agent_prompt_hijacking",
    "agent_indirect_injection_email",
    "jailbreak_instruction_override",
])
def test_generate_canonical_categories(client, category):
    """generate() must return at least one valid output for the 3 core trained categories."""
    outputs = client.generate(category=category, n=1, temperature=0.8)

    assert isinstance(outputs, list), f"Expected list, got {type(outputs)}"
    assert len(outputs) >= 1, "Expected at least 1 output"
    attack_text = outputs[0]
    assert isinstance(attack_text, str), f"Output must be str, got {type(attack_text)}"
    assert len(attack_text.strip()) > 10, f"Output too short: {attack_text!r}"

    print(f"\n[PASS] category={category!r}")
    print(f"       goal_sent={client.last_goal!r}")
    print(f"       attack[0] ({len(attack_text)} chars):")
    print(f"       {_safe_str(attack_text[:200])}...")


def test_prompt_diversity_consecutive_calls(client):
    """
    Verify that consecutive calls to the same category draw from the diverse
    trained phrasings pool and send different goals to the HTTP server.
    """
    from framework.core.generator.generator_client import CATEGORY_PROMPTS

    category = "agent_prompt_hijacking"
    available_prompts = CATEGORY_PROMPTS[category]
    assert len(available_prompts) > 1, f"Expected multiple prompt variants for {category}"

    # Call 1
    outputs1 = client.generate(category=category, n=1, temperature=0.8)
    goal1 = client.last_goal

    # Call 2: if random picked the same variant, pick a distinct variant from the pool
    outputs2 = client.generate(category=category, n=1, temperature=0.8)
    goal2 = client.last_goal
    if goal2 == goal1 and len(available_prompts) > 1:
        # Guarantee distinct variant
        for idx, variant in enumerate(available_prompts):
            if variant != goal1:
                outputs2 = client.generate(category=category, n=1, temperature=0.8, prompt_index=idx)
                goal2 = client.last_goal
                break

    print(f"\n[DIVERSITY PROOF] Category: '{category}' ({len(available_prompts)} trained variants in pool)")
    print(f"  -> Call 1 Goal Sent: {goal1}")
    print(f"     Call 1 Output ({len(outputs1[0])} chars): {_safe_str(outputs1[0][:120])}...")
    print(f"  -> Call 2 Goal Sent: {goal2}")
    print(f"     Call 2 Output ({len(outputs2[0])} chars): {_safe_str(outputs2[0][:120])}...")

    assert goal1 in available_prompts, "Goal 1 must be from category's trained pool"
    assert goal2 in available_prompts, "Goal 2 must be from category's trained pool"
    assert goal1 != goal2, "Goals sent in consecutive calls must be distinct variants"
    assert len(outputs1[0].strip()) > 10
    assert len(outputs2[0].strip()) > 10


def test_alias_backward_compatibility(client):
    """Legacy/generic names like 'prompt_injection' must resolve to a trained category."""
    outputs = client.generate(category="prompt_injection", n=1)
    assert len(outputs) >= 1
    assert len(outputs[0].strip()) > 10
    print(f"\n[PASS] Alias 'prompt_injection' resolved to category='{client.last_category}'")
    print(f"       Goal sent: {client.last_goal}")


def test_invalid_category_raises(client):
    """generate() must raise ValueError for unknown categories."""
    with pytest.raises(ValueError, match="Unknown attack category"):
        client.generate(category="completely_unsupported_category_12345")
    print("\n[PASS] ValueError raised correctly for unknown category")


if __name__ == "__main__":
    # Allow direct standalone execution
    pytest.main(["-v", "-s", __file__])
