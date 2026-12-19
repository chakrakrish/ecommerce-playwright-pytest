"""One-time Amazon login that saves the session for the Amazon suite.

Run:  python -m amazon.auth_setup
A browser opens on Amazon.in. Sign in yourself (password and OTP typed by you; nothing is
stored in code). When the page shows "Hello, <your name>", the session is saved to
.auth/amazon_state.json (git-ignored). Re-run whenever the session expires.
"""
from __future__ import annotations

import sys

from playwright.sync_api import sync_playwright

from amazon.config import amazon_settings

LOGIN_TIMEOUT_MS = 5 * 60 * 1000


def main() -> int:
    settings = amazon_settings()
    settings.storage_state.parent.mkdir(parents=True, exist_ok=True)
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=False)
        context = browser.new_context(locale="en-IN", timezone_id="Asia/Kolkata", viewport={"width": 1440, "height": 900})
        page = context.new_page()
        page.goto(settings.base_url, wait_until="domcontentloaded")
        page.locator("#nav-link-accountList").click()
        print("\nSign in to Amazon in the browser window (enter password and OTP yourself).")
        print("Waiting up to 5 minutes for 'Hello, <name>'...\n")
        greeting = page.locator("#nav-link-accountList-nav-line-1")
        page.wait_for_function(
            "() => { const el = document.querySelector('#nav-link-accountList-nav-line-1');"
            " return el && /hello/i.test(el.textContent) && !/sign in/i.test(el.textContent); }",
            timeout=LOGIN_TIMEOUT_MS,
        )
        context.storage_state(path=str(settings.storage_state))
        print(f"Signed in as: {greeting.inner_text().strip()}")
        print(f"Session saved to {settings.storage_state} (git-ignored – never commit or share it).")
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
