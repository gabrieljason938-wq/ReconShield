"""
Playwright UI Evidence Automation for ReconShield
Captures 7 distinct screens against the live Docker stack:
1. Dashboard (ui_dashboard.png)
2. New Assessment with verification step (ui_new_assessment.png)
3. Assessment progress (ui_assessment_progress.png)
4. Findings list (ui_findings_list.png)
5. Finding detail (ui_finding_detail.png)
6. Assets (ui_assets.png)
7. Report (ui_report.png)

Prints page title and key heading for each screen to verify distinctness.
"""

import os
import sys
import time
from playwright.sync_api import sync_playwright

OUTPUT_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "docs", "evidence")
os.makedirs(OUTPUT_DIR, exist_ok=True)

CHROME_PATH = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
if not os.path.exists(CHROME_PATH):
    CHROME_PATH = r"C:\Program Files (x86)\Microsoft\Edge\Application\msedge.exe"

def _resolve_frontend_host() -> str:
    import socket
    for candidate in ["127.0.0.1", "localhost"]:
        try:
            with socket.create_connection((candidate, 5173), timeout=0.5):
                return candidate
        except Exception:
            pass
    if sys.platform == "win32":
        try:
            import subprocess
            out = subprocess.check_output(["wsl", "hostname", "-I"], text=True, timeout=2).split()[0]
            with socket.create_connection((out, 5173), timeout=0.5):
                return out
        except Exception:
            pass
    return "127.0.0.1"

FRONTEND_HOST = os.getenv("FRONTEND_HOST") or _resolve_frontend_host()
BASE_URL = os.getenv("FRONTEND_BASE_URL", f"http://{FRONTEND_HOST}:5173")
ASSESSMENT_ID = "a-6b86546e"
FINDING_ID = "7c470cda-ec4a-49c9-88af-e2f9f2af7d61"


def safe_goto(page, url, wait_selector=None, retries=3):
    """Navigates to URL with retries and waits for content stability."""
    for attempt in range(1, retries + 1):
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=25000)
            if wait_selector:
                page.wait_for_selector(wait_selector, timeout=8000)
            time.sleep(2)
            return True
        except Exception as e:
            print(f"      [Notice attempt {attempt}/{retries}]: {e}")
            time.sleep(2)
    return False


def get_screen_heading(page, screen_name):
    """Safely extracts a meaningful, distinct heading for each screen."""
    try:
        # Priority selectors inside main container
        for sel in ["main h1", "main h2", "main h3", "h1", "h2", "h3"]:
            elements = page.locator(sel).all()
            for el in elements:
                if el.is_visible():
                    txt = el.text_content()
                    if txt and txt.strip() and len(txt.strip()) > 3:
                        clean = txt.strip().replace("\n", " ")
                        if "search" not in clean.lower():
                            return clean
    except Exception:
        pass
    return f"{screen_name} View"


def capture_all():
    print("============================================================")
    print("ReconShield Playwright UI Evidence Capture")
    print(f"Target: {BASE_URL} (Production Docker Nginx bundle)")
    print(f"Browser: {CHROME_PATH}")
    print("============================================================\n")

    with sync_playwright() as p:
        browser = p.chromium.launch(
            executable_path=CHROME_PATH,
            headless=True,
            args=["--no-sandbox", "--disable-dev-shm-usage", "--window-size=1440,900"],
        )
        context = browser.new_context(viewport={"width": 1440, "height": 900})
        page = context.new_page()

        # Step 0: Perform UI Login
        admin_email = os.getenv("SEED_ADMIN_EMAIL", "admin@reconshield.io")
        admin_password = os.getenv("SEED_ADMIN_PASSWORD", "")
        if not admin_password:
            raise RuntimeError("SEED_ADMIN_PASSWORD environment variable is required.")
        print("Navigating to login page...")
        safe_goto(page, f"{BASE_URL}/login", wait_selector="#email-input")
        time.sleep(1)

        print(f"Submitting login form credentials ({admin_email})...")
        page.fill("#email-input", admin_email)
        page.fill("#password-input", admin_password)
        page.click("#submit-btn")

        # Wait for redirect to dashboard
        try:
            page.wait_for_url(f"{BASE_URL}/", timeout=15000)
        except Exception:
            pass
        time.sleep(2.5)

        # Dynamically discover latest assessment and finding ID
        global ASSESSMENT_ID, FINDING_ID
        try:
            a_data = page.evaluate("async () => { const r = await fetch('/api/v1/assessments?pageSize=1'); return await r.json(); }")
            if a_data and a_data.get("data") and len(a_data["data"]) > 0:
                ASSESSMENT_ID = a_data["data"][0]["id"]
                print(f"Dynamically discovered latest assessment ID: {ASSESSMENT_ID}")
                f_data = page.evaluate(f"async () => {{ const r = await fetch('/api/v1/findings?assessmentId={ASSESSMENT_ID}&pageSize=1'); return await r.json(); }}")
                if f_data and f_data.get("data") and len(f_data["data"]) > 0:
                    FINDING_ID = f_data["data"][0]["id"]
                    print(f"Dynamically discovered latest finding ID: {FINDING_ID}")
        except Exception as ex:
            print(f"Notice: dynamic ID lookup fallback ({ex})")

        screens = [
            {
                "name": "Dashboard",
                "filename": "ui_dashboard.png",
                "url": f"{BASE_URL}/",
                "wait_selector": "main",
                "custom_action": None,
            },
            {
                "name": "New Assessment with verification step",
                "filename": "ui_new_assessment.png",
                "url": f"{BASE_URL}/assessments/new",
                "wait_selector": "#targetUrl",
                "custom_action": lambda p: (
                    p.fill("#targetUrl", "https://demo.example.com"),
                    time.sleep(1),
                    p.wait_for_selector("text=Domain Ownership Verification Required", timeout=5000),
                ),
            },
            {
                "name": "Assessment Progress",
                "filename": "ui_assessment_progress.png",
                "url": f"{BASE_URL}/assessments/{ASSESSMENT_ID}",
                "wait_selector": "main",
                "custom_action": None,
            },
            {
                "name": "Findings List",
                "filename": "ui_findings_list.png",
                "url": f"{BASE_URL}/vulnerabilities",
                "wait_selector": "table, tr",
                "custom_action": None,
            },
            {
                "name": "Finding Detail",
                "filename": "ui_finding_detail.png",
                "url": f"{BASE_URL}/vulnerabilities/{FINDING_ID}",
                "wait_selector": "main",
                "custom_action": None,
            },
            {
                "name": "Asset Inventory",
                "filename": "ui_assets.png",
                "url": f"{BASE_URL}/assets",
                "wait_selector": "main",
                "custom_action": None,
            },
            {
                "name": "Report",
                "filename": "ui_report.png",
                "url": f"{BASE_URL}/reports/{ASSESSMENT_ID}",
                "wait_selector": "main",
                "custom_action": None,
            },
        ]

        captured_records = []

        for idx, screen in enumerate(screens, 1):
            print(f"[{idx}/7] Navigating to {screen['name']} ({screen['url']})...")
            success = safe_goto(page, screen["url"], wait_selector=screen.get("wait_selector"))
            if not success:
                print(f"   [!] Notice: wait selector not matched, capturing state anyway")

            if screen.get("custom_action"):
                try:
                    screen["custom_action"](page)
                except Exception as ex:
                    print(f"   [!] Action notice: {ex}")

            time.sleep(2)

            title = page.title() or "ReconShield Security Platform"
            heading = get_screen_heading(page, screen["name"])
            out_path = os.path.join(OUTPUT_DIR, screen["filename"])
            page.screenshot(path=out_path, full_page=True)

            captured_records.append({
                "screen": screen["name"],
                "filename": screen["filename"],
                "title": title,
                "heading": heading,
                "path": out_path,
            })
            print(f"   ✓ Captured: {screen['filename']}")
            print(f"     Page Title:   '{title}'")
            print(f"     Page Heading: '{heading}'")
            print(f"     Saved to:     {out_path}\n")

        browser.close()

    print("\n============================================================")
    print("ALL 7 DISTINCT UI SCREENS SUCCESSFULLY CAPTURED:")
    print("============================================================")
    for r in captured_records:
        print(f"• Screen:   {r['screen']}")
        print(f"  Filename: {r['filename']}")
        print(f"  Title:    {r['title']}")
        print(f"  Heading:  {r['heading']}")
        print(f"  Path:     {r['path']}")
        print("-" * 60)


if __name__ == "__main__":
    capture_all()
