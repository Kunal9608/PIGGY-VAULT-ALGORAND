"""Playwright Browser E2E Regression Tests (Single-Origin FastAPI, Zero Vite)."""
from __future__ import annotations

import re
import socket
import threading
import time
import urllib.request
from unittest.mock import patch

import pytest
import uvicorn
from playwright.sync_api import sync_playwright

from backend.app.database.session import get_db
from backend.app.main import app


def _free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


@pytest.mark.browser
def test_frontend_loads_without_vite_and_completes_passwordless_flow(session_factory):
    async def override_get_db():
        async with session_factory() as sess:
            try:
                yield sess
                await sess.commit()
            except Exception:
                await sess.rollback()
                raise

    app.dependency_overrides[get_db] = override_get_db

    captured_otps = []

    async def fake_send(self, *, to_email, to_name, subject, html_content, tags=None):
        m = re.search(r">([A-Z2-9]{8})<", html_content)
        if m:
            captured_otps.append(m.group(1))
        return True, "msg-e2e-1", None

    port = _free_port()
    config = uvicorn.Config(app, host="127.0.0.1", port=port, log_level="warning")
    server = uvicorn.Server(config)
    thread = threading.Thread(target=server.run, daemon=True)
    thread.start()

    base_url = f"http://127.0.0.1:{port}"
    try:
        for _ in range(30):
            try:
                urllib.request.urlopen(f"{base_url}/api/v1/health/live", timeout=1)
                break
            except Exception:
                time.sleep(0.2)

        with patch("backend.app.integrations.brevo.client.BrevoClient.send_transactional_email", new=fake_send):
            with sync_playwright() as p:
                browser = p.chromium.launch()
                page = browser.new_page(viewport={"width": 1280, "height": 800})
                console_errors = []
                page_errors = []
                page.on("console", lambda m: console_errors.append(m.text) if m.type == "error" else None)
                page.on("pageerror", lambda e: page_errors.append(str(e)))

                page.goto(f"{base_url}/login", wait_until="domcontentloaded")
                page.wait_for_selector("#login-identifier", timeout=15000)
                assert "PIGGY VAULT" in page.title()
                assert page.locator("input[type='password']").count() == 0

                # Light/Dark theme toggle
                initial_theme = page.evaluate("document.documentElement.getAttribute('data-theme')")
                page.locator("button[aria-label='Toggle color theme']").click()
                toggled_theme = page.evaluate("document.documentElement.getAttribute('data-theme')")
                assert initial_theme != toggled_theme

                # SPA navigation to /register (no full-page reload)
                page.evaluate("window.__spaMarker = 'alive'")
                page.get_by_text("Create Investor Account").click()
                page.wait_for_selector("#reg-username")
                assert "/register" in page.url
                assert page.evaluate("window.__spaMarker") == "alive"

                # Self-register investor
                page.fill("#reg-name", "E2E Investor")
                page.fill("#reg-username", "e2e_investor")
                page.fill("#reg-email", "e2e@example.com")
                page.check("#reg-terms")
                page.check("#reg-privacy")
                page.click("button[type='submit']")

                # Wait for 8-character OTP grid
                page.wait_for_selector(".otp-cell", timeout=10000)
                assert len(captured_otps) == 1
                otp = captured_otps[0]
                cells = page.locator(".otp-cell")
                assert cells.count() == 8
                for idx, ch in enumerate(otp):
                    cells.nth(idx).fill(ch)
                page.click("button[type='submit']")

                # Navigates to Investor Dashboard without full-page reload
                page.wait_for_selector(".kpi-grid", timeout=10000)
                assert "/investor/overview" in page.url
                assert page.evaluate("window.__spaMarker") == "alive"

                # Mobile viewport check (375px)
                page.set_viewport_size({"width": 375, "height": 812})
                assert page.locator(".mobile-menu-btn").is_visible()

                assert len(page_errors) == 0, f"Page errors: {page_errors}"
                assert len(console_errors) == 0, f"Console errors: {console_errors}"
                browser.close()
    finally:
        server.should_exit = True
        thread.join(timeout=5)
        app.dependency_overrides.clear()
