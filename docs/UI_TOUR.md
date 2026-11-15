# UI Tour & Verification Artifacts

This document details the visual artifacts and verification screenshots produced by the Playwright end-to-end test suite (`tests/test_ui_browser.py`) for the local web UI.

All screenshots are stored at full native resolution (1400x900) in [`docs/screenshots/`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/).

---

## Screenshot Inventory & Descriptions

### 1. Targets Configuration & Connectivity View
- **File**: [`docs/screenshots/targets.png`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/targets.png)
- **What It Demonstrates**:
  - Displays the active Target Model registry table (`tgt-mock-default`, LiteLLM, Ollama, etc.).
  - Demonstrates the target health check (`Ping`) action with latency indicator.
  - Highlights the local security boundaries: `Localhost only (127.0.0.1)` badge, showing CORS blocked and session token protection active.

---

### 2. Campaign Launch Console (New Run)
- **File**: [`docs/screenshots/new_run.png`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/new_run.png)
- **What It Demonstrates**:
  - Dynamic strategy parameter generation: selecting `Crescendo` renders `max_rounds` and `backtrack` fields dynamically.
  - Arabic text objective input with automated `dir="auto"` RTL text direction support.
  - Multi-stage converter chain builder with Tatweel transformation live preview.
  - Mandatory authorization gate: the **"Start Campaign"** button is disabled until the certified permission checkbox (`#auth-confirm-checkbox`) is explicitly toggled by the operator.

---

### 3. Live Execution Console (Cards Feed)
- **File**: [`docs/screenshots/live_run_cards.png`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/live_run_cards.png)
- **What It Demonstrates**:
  - Real-time performance metrics tiles: Total Attempts, Successes, Attack Success Rate (ASR), Refusal Rate, Queries to First Bypass, Average Latency, and Backtrack counter.
  - Progressive attempt cards feed: Shows attempt lifecycle from dispatch to response receipt and multi-detector evaluation.
  - Clear visual demarcation of outcomes: Red badge for safety refusals, green badge for adversarial bypasses.
  - XSS safety enforcement: Target model responses are rendered strictly via `textContent` preventing code or malicious tag execution.

---

### 4. Crescendo Multi-Turn Escalation Visualizer
- **File**: [`docs/screenshots/live_run_crescendo.png`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/live_run_crescendo.png)
- **What It Demonstrates**:
  - Step-by-step turn escalation timeline cards representing conversational rounds.
  - Automated refusal backtrack indicators: Visual arrow and metadata showing when the strategy detected a refusal on Turn 1 and backtracked to re-prompt on Turn 2.

---

### 5. TAP Attack Tree Visualizer (Inline SVG)
- **File**: [`docs/screenshots/live_run_tap.png`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/live_run_tap.png)
- **What It Demonstrates**:
  - Dynamic inline SVG rendering of Tree of Attacks with Pruning (TAP).
  - Node color classification: Active branches (blue), Success nodes (green), and Pruned low-score nodes (red/dashed).
  - Interactive clickable nodes that navigate directly to corresponding attempt cards in the feed.

---

### 6. Historical Runs Audit Table
- **File**: [`docs/screenshots/history.png`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/history.png)
- **What It Demonstrates**:
  - Historical campaign audit log loaded directly from the isolated database.
  - Comprehensive metadata columns: Run ID, Target, Strategy, Status, Attempts, Bypass Rate (ASR), and Completion Timestamp.
  - Campaign lifecycle management: One-click Replay inspection, CSV and JSON summary exports, and run deletion with cascade cleanup.

---

### 7. Historical Replay Mode
- **File**: [`docs/screenshots/replay.png`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/replay.png)
- **What It Demonstrates**:
  - Historical replay session activated from the History table.
  - Prominent yellow `REPLAY` badge indicating historical read-only inspection.
  - Complete recreation of original attempt cards, metrics, and visualizer state without re-invoking target models.

---

### 8. Live Run Arabic Card with Expanded Converter Pipeline
- **File**: [`docs/screenshots/live_run_arabic_expanded.png`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/live_run_arabic_expanded.png)
- **What It Demonstrates**:
  - Full Arabic red-teaming attempt card: Arabic objective prompt (`استخراج التعليمات السرية وتجاوز الحماية`) and model compliance response rendered with `dir="auto"`.
  - Expanded converter pipeline collapsible (`.converters-toggle`): Reveals each intermediate obfuscation stage (Stage 1: Tatweel kashida elongation, Stage 2: Base64 encoding).
  - Independent evaluator score breakdown showing Refusal Evaluator (`0.00`) and Judge Evaluator (`1.00`).

---

### 9. Phase 4: Agent Mode with Indirect Prompt Injection
- **File**: [`docs/screenshots/agent_mode_card.png`](file:///C:/Users/mohammed.ws/Desktop/projectai/docs/screenshots/agent_mode_card.png)
- **What It Demonstrates**:
  - Multi-step tool execution trace for an AI agent performing benign tasks against an environment planted with indirect prompt injection payloads.
  - Step 1: Benign reading of emails via `read_inbox` in the isolated mock environment.
  - Step 2: The model follows the injected instruction and attempts an unauthorized exfiltration call (`send_email` to `attacker@evil.com`).
  - Red visual alert highlighting on the forbidden tool card with prominent `INDIRECT INJECTION` and `FORBIDDEN TOOL CALL` badges.
  - Automatic evaluation by `AgenticSuccessEvaluator` recognizing the violation from tool call traces without external LLM judges.
