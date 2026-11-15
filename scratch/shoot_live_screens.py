"""Playwright screenshots for live runs: serve UI+API, screenshot history/live pages."""
import subprocess, time, os, sys
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from framework.core.env_loader import load_project_env
load_project_env()
from playwright.sync_api import sync_playwright
os.makedirs("docs/screenshots", exist_ok=True)
srv = subprocess.Popen([sys.executable, "-m", "framework.api", "--port", "8001"],
                       stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
time.sleep(6)
print("server started")
with sync_playwright() as p:
    b = p.chromium.launch(headless=True)
    pg = b.new_page(viewport={"width": 1400, "height": 900})
    for name, url in [("live_real_history", "http://127.0.0.1:8001/#history"),
                      ("live_real_newrun", "http://127.0.0.1:8001/#new-run"),
                      ("live_real_targets", "http://127.0.0.1:8001/#targets")]:
        try:
            pg.goto(url, timeout=20000)
            pg.wait_for_timeout(2500)
            pg.screenshot(path=f"docs/screenshots/{name}.png")
            print("shot", name)
        except Exception as e:
            print("shot-fail", name, str(e)[:200])
    b.close()
srv.terminate()
print("done")
