"""Handling of 5xx answers from the (throttled) public demo site, shared by pages and components.

* Safe requests (GET page loads, search, logout) are retried MAX_RETRIES times with a 1 s / 2 s backoff,
  each retry logged at WARNING.
* Everything else (form submits) fails at once with SiteUnavailableError: an environment issue, not a product defect.
"""
from __future__ import annotations

import logging

from playwright.sync_api import Locator, Page

from utils.exceptions import SiteUnavailableError

MAX_RETRIES = 2
BACKOFF_MS = 1000


def _backoff(page: Page, log: logging.Logger, retry: int, status: int, url: str) -> None:
    log.warning("Site returned HTTP %s on %s – retry %s/%s", status, url, retry, MAX_RETRIES)
    page.wait_for_timeout(BACKOFF_MS * retry)  # 1 s, then 2 s


def goto_with_retry(page: Page, log: logging.Logger, url: str, retries_used: int = 0) -> None:
    retry = retries_used
    while True:
        response = page.goto(url, wait_until="domcontentloaded")
        status = response.status if response else 0
        if status < 500:
            return
        if retry == MAX_RETRIES:
            raise SiteUnavailableError(status, "GET", url)
        retry += 1
        _backoff(page, log, retry, status, url)


def click_and_check(page: Page, log: logging.Logger, locator: Locator, *, retry_get: bool = False) -> None:
    """Click, then check the page the site returned.

    A 5xx answer for the main document raises SiteUnavailableError. With retry_get=True (only for requests that
    are safe to repeat) a failed GET is reloaded up to MAX_RETRIES times first. A click that triggers no
    navigation (e.g. the browser blocks an invalid form) is fine and records nothing."""
    failures: list[tuple[int, str, str]] = []

    def on_response(response):
        request = response.request
        if request.is_navigation_request() and request.frame == page.main_frame and response.status >= 500:
            failures.append((response.status, request.method, response.url))

    page.on("response", on_response)
    try:
        locator.click()
        page.wait_for_load_state("domcontentloaded")
    finally:
        page.remove_listener("response", on_response)
    if failures:
        status, method, url = failures[-1]
        if not (retry_get and method == "GET"):
            raise SiteUnavailableError(status, method, url)
        _backoff(page, log, 1, status, url)  # the failed click was attempt 1; repeat the same GET
        goto_with_retry(page, log, url, retries_used=1)
