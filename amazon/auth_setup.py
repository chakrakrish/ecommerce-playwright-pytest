"""One-time Amazon login that saves the session for the Amazon suite.

Run:  python -m amazon.auth_setup
A browser opens on Amazon.in. Sign in yourself (password and OTP typed by you; nothing is
stored in code). When the page shows "Hello, <your name>", the session is saved to
.auth/amazon_state.json (git-ignored). Re-run whenever the session expires.
"""
from __future__ import annotations

import json
import os
import sys

from playwright.sync_api import sync_playwright

from amazon.config import amazon_settings

LOGIN_TIMEOUT_MS = 5 * 60 * 1000


def main() -> int:
    settings = amazon_settings()
    state_dir = settings.storage_state.parent
    state_dir.mkdir(mode=0o700, parents=True, exist_ok=True)
    os.chmod(state_dir, 0o700)  # the session file holds live login cookies: owner-only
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
        state = context.storage_state()
        fd = os.open(settings.storage_state, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
        with os.fdopen(fd, "w", encoding="utf-8") as f:
            json.dump(state, f)
        os.chmod(settings.storage_state, 0o600)
        print(f"Signed in as: {greeting.inner_text().strip()}")
        print(f"Session saved to {settings.storage_state} (git-ignored – never commit or share it).")
        browser.close()
    return 0


if __name__ == "__main__":
    sys.exit(main())
