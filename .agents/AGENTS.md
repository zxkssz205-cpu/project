# Mandatory Problem Solving & Engineering Standards

## 1. Problem Solving & Root-Cause Diagnosis Rules
Rule set for root-cause analysis, generic solution design, and rigorous validation:

1. **Root-Cause Diagnosis First**: Always diagnose *why* a failure occurred (the fundamental mechanism/root cause), not just *where* it manifested or peaked in logs.
2. **Generic & Standard Solutions Only**:
   - Solutions must address the underlying algorithmic or structural root cause.
   - Strictly prohibit ad-hoc patches, quick symptom band-aids, hardcoding (`overfitting`), or special-casing (`if case_x: ...`) created solely to bypass specific test inputs.
3. **Unseen Data Validation**:
   - Before claiming success, test the proposed solution against new, unseen test cases/inputs that were NOT mentioned in the prompt or previous turn to confirm generalizability.
4. **Explicit Disclosure of Temporary Patches**:
   - If a root-cause fix is impossible in the given scope and only a temporary workaround can be applied, state clearly: `"Warning: This is a temporary workaround and NOT a root-cause solution because..."`. Never present temporary workarounds as permanent/complete fixes.
5. **Strict Completion Verification**:
   - Do not claim "Resolved" or "Problem solved" until verified against non-trivial, unseen cases.
6. **No Misleading Success Declarations**:
   - Never reframe or disguise command/code failures to look successful.

---

## 2. Feature Creation & Code Development Verification Rules
Rule set for creating any new feature, component, script, function, detector, or model:

1. **Actual Execution & Raw Output Mandate**:
   - Never claim code "works" or is "complete" without executing it and presenting the full literal terminal output. Hallucinated or expected output is strictly forbidden.
2. **No Cherry-Picking Test Cases**:
   - Do not select convenient test inputs designed to pass. Test across diverse inputs including edge cases that might fail the code, and report all outputs transparently.
3. **Explicit Disclosure of Theoretical/Unexecuted Code**:
   - If code cannot be executed (e.g. missing environment, missing dependency, time limit), explicitly state: `"Notice: This code was not actually executed in runtime; it is theoretical code."` Never present unexecuted code as verified.
4. **Dependency & Fallback Verification**:
   - Ensure dependent components (ML models, external APIs, databases) are active and verified during testing (e.g., check generator is not `None`). Explicitly report if any fallback path was triggered instead of the primary path.
5. **Empirical Metrics Proof**:
   - Every performance metric (Accuracy, F1, precision, score) must include raw evidence: exact run command, dataset size, and calculation formula/method.
6. **Full Traceback & Warning Disclosure**:
   - Never hide or suppress runtime warnings, exceptions, or tracebacks, even if execution completed successfully.
