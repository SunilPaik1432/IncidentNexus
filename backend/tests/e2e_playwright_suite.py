"""Real Playwright two-browser E2E test against live Docker services at 127.0.0.1:8090."""

import os
import tempfile
import time
import urllib.request
import json
from pathlib import Path
from playwright.sync_api import sync_playwright

BASE_URL = os.getenv("E2E_BASE_URL", "http://127.0.0.1:8090")
MAILPIT_URL = os.getenv("E2E_MAILPIT_URL", "http://127.0.0.1:8025")


def get_mailpit_count() -> int:
    with urllib.request.urlopen(f"{MAILPIT_URL}/api/v1/messages", timeout=5) as resp:
        data = json.loads(resp.read().decode("utf-8"))
        return int(data.get("total", 0))


def login_in_page(page, email: str, password: str) -> None:
    page.goto(BASE_URL, wait_until="networkidle")
    page.fill("#email", email)
    page.fill("#password", password)
    page.click("button[type='submit']")
    page.wait_for_selector("text=Live Incident Board", timeout=10000)


def run_e2e() -> None:
    results = []
    unique_title = f"E2E Live Alert {int(time.time())}"
    tmp_file = Path(tempfile.gettempdir()) / "e2e_ioc.txt"
    tmp_file.write_text("198.51.100.77\n", encoding="utf-8")

    with sync_playwright() as p:
        browser = p.chromium.launch(channel="msedge", headless=True)

        # 1. Viewer RBAC Check
        ctx_viewer = browser.new_context(viewport={"width": 1280, "height": 800})
        page_viewer = ctx_viewer.new_page()
        login_in_page(page_viewer, "viewer@incidentnexus.dev", "Viewer123!")
        page_viewer.wait_for_selector("[data-testid='kanban-board']", timeout=10000)
        assert page_viewer.locator("button:has-text('New Incident')").count() == 0
        assert page_viewer.locator("[data-testid='kanban-board']").is_visible()
        # Check all 6 status columns exist
        for st in ("open", "acknowledged", "investigating", "mitigated", "resolved", "closed"):
            assert page_viewer.locator(f"[data-status-column='{st}']").is_visible()
        results.append("E2E-01 Viewer RBAC & 6-Column Status Kanban: PASS")
        ctx_viewer.close()

        # 2. Two-Browser Live Presence & <2s Live Update
        ctx_a = browser.new_context(viewport={"width": 1440, "height": 900})
        ctx_b = browser.new_context(viewport={"width": 1440, "height": 900})
        page_a = ctx_a.new_page()
        page_b = ctx_b.new_page()

        login_in_page(page_a, "analyst@incidentnexus.dev", "Analyst123!")
        login_in_page(page_b, "lead@incidentnexus.dev", "Analyst123!")

        page_a.wait_for_selector("text=2 viewing", timeout=8000)
        page_b.wait_for_selector("text=2 viewing", timeout=8000)
        results.append("E2E-02 Two-Browser Live Viewer Presence (2 viewing): PASS")

        # Create incident in Browser A & measure propagation to Browser B
        mail_before = get_mailpit_count()
        page_a.click("button:has-text('New Incident')")
        page_a.fill("#inc-title", unique_title)
        page_a.select_option("#inc-sev", "P1")
        # Assign to Priya Nair (lead)
        lead_opt = page_a.locator("#inc-owner option", has_text="Priya Nair").first.get_attribute("value")
        page_a.select_option("#inc-owner", lead_opt)
        page_a.fill("#inc-systems", "edge-gw-01, auth-api")
        page_a.fill("#inc-desc", "Playwright two-browser E2E test incident")

        t0 = time.perf_counter()
        page_a.click("button[type='submit']:has-text('Create Incident')")
        page_b.wait_for_selector(f"text={unique_title}", timeout=5000)
        live_ms = (time.perf_counter() - t0) * 1000.0
        assert live_ms < 2000.0, f"Live update took {live_ms:.1f}ms (>= 2000ms)"
        results.append(f"E2E-03 Two-Browser Live Create Propagation ({live_ms:.1f} ms < 2000 ms): PASS")

        # 3. Filters & Search in Browser B
        page_b.fill("input[aria-label='Search incidents']", unique_title)
        assert page_b.locator(f"text={unique_title}").is_visible()
        page_b.select_option("select[aria-label='Filter by severity']", "P1")
        assert page_b.locator(f"text={unique_title}").is_visible()
        page_b.fill("input[aria-label='Search incidents']", "")
        page_b.select_option("select[aria-label='Filter by severity']", "")
        results.append("E2E-04 Search & Severity Filter: PASS")

        # 4. Notifications & Mailpit Email Delivery
        page_b.wait_for_timeout(1500)
        page_b.click("button[aria-label='Toggle notifications']")
        assert page_b.locator("div[role='dialog'][aria-label='Notifications']").is_visible()
        page_b.click("button:has-text('Close')")

        # Poll Mailpit briefly for outbox worker (5s poll interval)
        mail_after = mail_before
        for _ in range(14):
            mail_after = get_mailpit_count()
            if mail_after > mail_before:
                break
            time.sleep(0.5)
        assert mail_after > mail_before, f"Expected Mailpit count > {mail_before}, got {mail_after}"
        results.append(f"E2E-05 In-App Notification & Mailpit Email Delivery (+{mail_after - mail_before} email): PASS")

        # 5. Incident Detail: Status transition, Note, Attachment, Printable Report
        page_a.click(f"text={unique_title}")
        page_a.wait_for_selector("text=Attributed Timeline", timeout=8000)
        page_a.select_option("#detail-status", "investigating")
        page_a.click("button:has-text('Save Changes')")
        page_a.wait_for_selector("text=Incident updated.", timeout=5000)

        page_a.fill("#note-input", "Containment verified via Playwright E2E.")
        page_a.click("button:has-text('Post')")
        page_a.wait_for_selector("text=Containment verified via Playwright E2E.", timeout=5000)

        page_a.set_input_files("input[type='file']", str(tmp_file))
        page_a.wait_for_selector("text=e2e_ioc.txt", timeout=5000)
        results.append("E2E-06 Detail Triage, Attributed Note & Attachment Upload: PASS")

        # Printable report
        page_a.click("text=Printable Post-Incident Report")
        page_a.wait_for_selector("text=Post-Incident Report", timeout=5000)
        assert page_a.locator("button:has-text('Print / Save PDF')").is_visible()
        results.append("E2E-07 Printable Post-Incident Report: PASS")

        # Metrics page
        page_a.click("text=MTTA / MTTR Metrics")
        page_a.wait_for_selector("text=MTTA (Mean Ack)", timeout=10000)
        assert page_a.locator("text=MTTA (Mean Ack)").is_visible()
        assert page_a.locator("text=MTTR (Mean Resolve)").is_visible()
        results.append("E2E-08 MTTA / MTTR Metrics Dashboard: PASS")

        # 6. WebSocket Reconnect
        page_b.reload(wait_until="networkidle")
        page_b.wait_for_selector("text=Live Sync", timeout=8000)
        results.append("E2E-09 WebSocket Reconnect & Resync: PASS")

        # 7. Mobile Viewport Responsiveness
        ctx_mobile = browser.new_context(viewport={"width": 390, "height": 844})
        page_m = ctx_mobile.new_page()
        login_in_page(page_m, "analyst@incidentnexus.dev", "Analyst123!")
        assert page_m.locator("button[aria-label='Toggle mobile menu']").is_visible()
        scroll_w = page_m.evaluate("document.documentElement.scrollWidth")
        client_w = page_m.evaluate("document.documentElement.clientWidth")
        assert scroll_w <= client_w + 5, f"Mobile horizontal overflow: {scroll_w} > {client_w}"
        results.append(f"E2E-10 Mobile Viewport 390x844 (scrollWidth={scroll_w} <= {client_w}): PASS")

        ctx_mobile.close()
        ctx_a.close()
        ctx_b.close()
        browser.close()

    print("\n".join(results))
    print(f"ALL {len(results)} PLAYWRIGHT E2E TESTS PASSED")


if __name__ == "__main__":
    run_e2e()
