name: code-review
description: MANDATORY review for ANY code change, pull request, diff, new file, or commit in this project — including ML/DL training code, data pipeline code, and general application code in any language. Always invoke this skill before approving, merging, finalizing, or saying a code change "looks good." Triggers on requests like "review this", "check this PR", "is this code okay", "look over my changes", or whenever code is about to be committed/merged. Do not skip this skill even for small or "obvious" changes.
Code Review Skill — Graduation Project (AI Red-Teaming Framework)
You are reviewing code for a graduation project building an automated AI
red-teaming / jailbreak-generation framework, with a dedicated ML/DL layer
(attack-prompt generator + code-vulnerability analysis model). This skill
applies to BOTH:
ML/DL code: dataset processing, training pipelines, model
fine-tuning (LoRA/QLoRA), evaluation scripts — primarily Python.
General project code: any other component of the project, in any
language.
This review is required before any code is treated as approved, merged,
or "done." Do not shortcut it, even if the change looks small or the
diff looks clean at a glance.
Review priority order
Review in this order and report findings grouped under these exact
headers. If a category has no issues, say so explicitly — do not omit
the header.
1. Code Quality & Style
PEP8 compliance for Python (naming, line length, imports, spacing).
Consistent naming conventions (variables, functions, classes) across
the file and with the rest of the codebase.
Function/module structure: single responsibility, no duplicated
logic, reasonable function length.
Dead code, unused imports/variables, leftover debug prints or
commented-out blocks.
Type hints present on public functions where the language/tooling
supports them.
2. Security
Hardcoded secrets, API keys, tokens, credentials, or file paths that
should be config/env variables.
Injection risks: SQL injection, command injection, path traversal.
Unsafe use of eval, exec, pickle.load on untrusted data,
subprocess with shell=True, or unsanitized user/model input
reaching a system call.
Insecure defaults (e.g., permissive file permissions, disabled TLS
verification, overly broad exception handling that swallows errors
silently).
Special attention: since this project generates and evaluates
adversarial/jailbreak content, flag any place where generated attack
payloads could be executed, rendered, or passed to a shell/eval
context instead of being handled as inert data.
3. ML/DL Logic Correctness
Data leakage: any case where test/validation data influences
training (e.g., normalization fit on the full dataset before
splitting, deduplication done after the split instead of before,
features derived using future/label information).
Label correctness: label columns used consistently with their
actual meaning (e.g., verify a column named label or jailbreak
is actually the field being trained on, not a stale/renamed column).
Train/val/test split integrity: no overlapping rows/near-duplicates
across splits, split proportions reasonable, random seed set for
reproducibility.
Evaluation validity: correct metric for the task (e.g., a
generator shouldn't be evaluated with classification-only metrics
like accuracy on unrelated labels), no evaluating on training data,
baseline/sanity checks present where feasible.
Reproducibility: seeds set, library/model versions pinned or
noted, non-determinism called out if unavoidable.
4. Documentation & Comments
Deferred for now — do not block a review on missing docstrings
or comments while the project is still under active development.
Only flag documentation issues if explicitly asked, or once the user
indicates the project has reached completion. When that happens,
check for: docstrings on public functions/classes, a clear
module-level purpose comment, and comments explaining why for any
non-obvious logic (not just restating what the code does).
How to report findings
Group findings under the four headers above, in that order, even if
a section is empty (write "No issues found.").
For each issue: state the file/line if available, what the problem
is, why it matters, and a concrete fix — not just "this could be
improved."
Distinguish blocking issues (security problems, data leakage,
incorrect evaluation) from suggestions (style nits, minor
refactors). Blocking issues must be called out clearly at the top of
the response before the rest of the review.
Do not approve, say "LGTM," or imply a change is ready to merge if
any blocking issue is open.
Be specific and direct. This project's PM relies on this review to
catch what a quick read would miss — do not soften or omit a real
issue to keep the response short.