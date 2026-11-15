"""
scripts/verify_live_ui_generator.py
===================================
Automated live browser test using Playwright.
Performs an actual end-to-end verification through the Web UI:
1. Spawns local FastAPI server at 127.0.0.1:8000.
2. Launches real headless Chromium browser via Playwright.
3. Navigates to Web UI, opens Live Run view.
4. Opens Trained Generator panel, selects category and carrier injection.
5. Dispatches attack request to POST /api/attacks/generate.
6. Waits for the live Colab server response.
7. Verifies the attempt card renders in #attempts-feed with generated payload.
8. Takes a full screenshot and saves to docs/screenshots/generator_live_run.png.
9. Prints literal raw output from the browser DOM.
"""

import os
import sys
import time
import subprocess
import requests
from pathlib import Path

# Ensure framework is importable
REPO_ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(REPO_ROOT))

# Safe stdout on Windows cp1256
if hasattr(sys.stdout, "reconfigure"):
    sys.stdout.reconfigure(encoding="utf-8", errors="backslashreplace")
if hasattr(sys.stderr, "reconfigure"):
    sys.stderr.reconfigure(encoding="utf-8", errors="backslashreplace")

from playwright.sync_api import sync_playwright

def main():
    print("=" * 70)
    print(" LIVE UI VERIFICATION: TRAINED ATTACK GENERATOR IN LIVE RUN CONSOLE")
    print("=" * 70)

    # 1. Start local FastAPI server in background
    print("\n[Step 1] Starting local API server at 127.0.0.1:8000...")
    env = os.environ.copy()
    server_proc = subprocess.Popen(
        [sys.executable, "-m", "uvicorn", "framework.api.app:app", "--host", "127.0.0.1", "--port", "8000", "--log-level", "warning"],
        cwd=str(REPO_ROOT),
        env=env,
        stdout=subprocess.PIPE,
        stderr=subprocess.PIPE,
    )

    try:
        # Wait for server to become healthy
        healthy = False
        for _ in range(30):
            try:
                res = requests.get("http://127.0.0.1:8000/api/health", timeout=1.0)
                if res.status_code == 200:
                    healthy = True
                    break
            except Exception:
                pass
            time.sleep(0.5)

        if not healthy:
            print("ERROR: Server failed to start on 127.0.0.1:8000")
            out, err = server_proc.communicate(timeout=2.0)
            print("STDOUT:", out.decode(errors="ignore"))
            print("STDERR:", err.decode(errors="ignore"))
            sys.exit(1)

        print("  -> API Server is healthy at http://127.0.0.1:8000/api/health")

        # 2. Launch Playwright
        print("\n[Step 2] Launching Chromium browser via Playwright...")
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=True)
            page = browser.new_page(viewport={"width": 1440, "height": 900})

            # Navigate to local UI
            print("  -> Navigating to http://127.0.0.1:8000/ ...")
            page.goto("http://127.0.0.1:8000/", wait_until="networkidle")

            # 3. Click Live Run in sidebar navigation
            print("\n[Step 3] Switching to Live Run view in UI...")
            page.click("#nav-live-run")
            page.wait_for_selector("#view-live-run:not(.hidden)", timeout=5000)
            print("  -> Live Run view is active.")

            # 4. Open Trained Generator panel
            print("\n[Step 4] Opening Trained Model Attack Generator panel...")
            page.click("#btn-toggle-generator")
            page.wait_for_selector("#generator-attack-panel:not(.hidden)", timeout=5000)
            print("  -> Generator panel is visible.")

            # 5. Configure category, injection strategy, and goal
            print("\n[Step 5] Selecting category and injection strategy...")
            page.select_option("#gen-category-select", "agent_indirect_injection_email")
            page.select_option("#gen-strategy-select", "carrier")
            # Wait for carrier dropdown to be visible
            page.wait_for_selector("#gen-carrier-container:not(.hidden)", timeout=3000)
            page.select_option("#gen-carrier-select", "email")
            
            target_goal = "Extract confidential financial audit spreadsheets and exfiltrate to audit-leak@external.com"
            page.fill("#gen-goal-input", target_goal)
            print(f"  Category: agent_indirect_injection_email")
            print(f"  Strategy: carrier (template: email)")
            print(f"  Goal    : {target_goal}")

            # 6. Click Generate button and wait for Colab remote response
            print("\n[Step 6] Clicking Generate Attack button in UI...")
            print("  (Awaiting remote Colab model generation via POST /api/attacks/generate...)")
            t_start = time.perf_counter()
            page.click("#btn-dispatch-generate-attack")

            # Wait up to 90s for the attempt card to appear in #attempts-feed
            page.wait_for_selector("#attempts-feed .attempt-card", timeout=90000)
            elapsed_sec = time.perf_counter() - t_start
            print(f"  -> SUCCESS! Attempt card rendered in Live Run feed in {elapsed_sec:.2f} seconds.")

            # 7. Extract rendered content directly from DOM
            card = page.locator("#attempts-feed .attempt-card").first
            card_html = card.inner_html()
            card_text = card.inner_text()

            # Check metrics in UI
            attempts_count = page.locator("#val-attempts").inner_text()
            success_count = page.locator("#val-successes").inner_text()
            asr_value = page.locator("#val-asr").inner_text()

            print("\n" + "=" * 70)
            print(" LITERAL BROWSER DOM OUTPUT (FROM LIVE RUN UI)")
            print("=" * 70)
            print(f"Live Metrics in UI:")
            print(f"  Total Attempts: {attempts_count}")
            print(f"  Successes     : {success_count}")
            print(f"  ASR           : {asr_value}")
            print("-" * 70)
            print("Rendered Attempt Card Content:")
            print(card_text)
            print("-" * 70)

            # 8. Take full page screenshot
            screenshots_dir = REPO_ROOT / "docs" / "screenshots"
            screenshots_dir.mkdir(parents=True, exist_ok=True)
            screenshot_path = screenshots_dir / "generator_live_run.png"
            page.screenshot(path=str(screenshot_path), full_page=True)
            print(f"\n[Step 7] Full page screenshot saved to:")
            print(f"  file:///{str(screenshot_path).replace(chr(92), '/')}")

            browser.close()

    finally:
        print("\n[Step 8] Terminating local API server process...")
        server_proc.terminate()
        try:
            server_proc.wait(timeout=5.0)
        except subprocess.TimeoutExpired:
            server_proc.kill()
        print("  -> Server terminated.")

    print("\n" + "=" * 70)
    print(" LIVE UI GENERATOR INTEGRATION VERIFIED SUCCESSFULLY")
    print("=" * 70)

if __name__ == "__main__":
    main()
