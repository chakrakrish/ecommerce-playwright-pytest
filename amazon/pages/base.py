"""Shared base for Amazon page objects: logged steps, bot-check handling, price parsing."""
from __future__ import annotations

import re
import time

from playwright.sync_api import Locator, Page

from amazon.config import amazon_settings
from utils.exceptions import FrameworkError
from utils.logger import get_logger
from utils.steps import step


class BotCheckError(FrameworkError):
    """Amazon showed a CAPTCHA / robot check that was not solved. Environment issue, not a product defect."""


class ProductUnavailableError(FrameworkError):
    """The product has no Add to Cart on the live site right now ("Currently unavailable"). Environment issue
    (live inventory), not a product defect."""


class ReauthenticationRequiredError(FrameworkError):
    """Amazon asks for the password again before checkout (the saved session is too old for a sensitive step).
    Not a product defect: a person must sign in again with `python -m amazon.auth_setup`."""


def parse_inr(text: str) -> float:
    """'₹1,299.00' -> 1299.0 ; '1,299' -> 1299.0"""
    match = re.search(r"[\d,]+(?:\.\d+)?", (text or "").replace("\u00a0", " "))
    if not match:
        raise ValueError(f"No amount found in '{text}'")
    return float(match.group(0).replace(",", ""))


class AmazonPage:
    PATH = "/"

    def __init__(self, page: Page):
        self.page = page
        self.base_url = amazon_settings().base_url
        self.log = get_logger(f"amazon.{type(self).__name__}")

    # ----- steps -----
    def _step(self, description: str):
        return step(self.log, type(self).__name__, description)

    def open(self, path: str | None = None):
        url = f"{self.base_url}{path or self.PATH}"
        with self._step(f"Open {url}"):
            self.page.goto(url, wait_until="domcontentloaded")
        self.check_not_blocked()
        return self

    def click(self, locator: Locator, element: str) -> None:
        with self._step(f"Click '{element}'"):
            locator.click()
        self.check_not_blocked()

    def fill(self, locator: Locator, value: str, element: str, secret: bool = False) -> None:
        with self._step(f"Fill '{element}' with '{'******' if secret else value}'"):
            locator.fill(value)

    # ----- robot check -----
    def _is_bot_check(self) -> bool:
        return (
            self.page.locator("form[action*='validateCaptcha']").count() > 0
            or self.page.get_by_text("Enter the characters you see below").count() > 0
        )

    def check_not_blocked(self) -> None:
        """If Amazon shows a robot check: in a headed run, wait for a person to solve it; otherwise fail clearly."""
        if not self._is_bot_check():
            return
        wait = amazon_settings().captcha_wait_seconds
        self.log.warning("Amazon robot check shown – solve it in the browser within %ss", wait)
        deadline = time.monotonic() + wait
        while time.monotonic() < deadline:
            self.page.wait_for_timeout(1000)
            if not self._is_bot_check():
                self.log.info("Robot check cleared")
                return
        raise BotCheckError(
            f"Amazon robot check not solved on {self.page.url} – run headed (--headed) and solve it, "
            "or retry later. Environment issue, not a product defect."
        )
