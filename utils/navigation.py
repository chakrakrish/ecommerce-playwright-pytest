"""Handling of 5xx answers and missing answers from the (throttled) public demo site.

* Safe requests (GET page loads, search, logout) are retried MAX_RETRIES times with a 1 s / 2 s backoff,
  each retry logged at WARNING. This covers a 5xx answer and a server that never answers (timeout).
* Everything else (form submits) fails at once with SiteUnavailableError: an environment issue, not a product defect.
* Real locator problems (not found / not visible / not enabled) are NOT environment issues: they keep raising
  Playwright's TimeoutError, which the page objects turn into PageActionError.
"""
from __future__ import annotations

import logging
import re

from playwright.sync_api import Locator, Page
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from utils.exceptions import SiteUnavailableError

MAX_RETRIES = 2
BACKOFF_MS = 1000


def _timeout_s(exc: Exception) -> str:
    """'Timeout 15000ms exceeded' -> '15'."""
    match = re.search(r"Timeout (\d+(?:\.\d+)?)ms", str(exc))
    return f"{float(match.group(1)) / 1000:g}" if match else "?"


def _backoff(page: Page, log: logging.Logger, retry: int, reason: str) -> None:
    log.warning("%s – retry %s/%s", reason, retry, MAX_RETRIES)
    page.wait_for_timeout(BACKOFF_MS * retry)  # 1 s, then 2 s


def goto_with_retry(page: Page, log: logging.Logger, url: str, retries_used: int = 0) -> None:
    retry = retries_used
    while True:
        try:
            response = page.goto(url, wait_until="domcontentloaded")
        except PlaywrightTimeoutError as exc:  # the server never answered the page load
            status, timeout_s = None, _timeout_s(exc)
            reason = f"Site did not respond within {timeout_s}s to GET {url}"
        else:
            status, timeout_s = (response.status if response else 0), None
            if status < 500:
                return
            reason = f"Site returned HTTP {status} on {url}"
        if retry == MAX_RETRIES:
            raise SiteUnavailableError(status, "GET", url, timeout_s)
        retry += 1
        _backoff(page, log, retry, reason)


def click_and_check(page: Page, log: logging.Logger, locator: Locator, *, retry_get: bool = False) -> None:
    """Click, then check the page the site returned.

    * A 5xx answer for the main document, or no answer at all, raises SiteUnavailableError.
    * With retry_get=True (only for requests that are safe to repeat) a failed GET is repeated up to MAX_RETRIES times.
    * A click that triggers no navigation (e.g. the browser blocks an invalid form) is fine and records nothing.
    * Element not found / not visible / not enabled is not an environment issue and is re-raised unchanged."""
    failures: list[tuple[int, str, str]] = []
    pending: dict = {}  # the main-document request that has been sent but not answered yet

    def is_main_document(request) -> bool:
        return request.is_navigation_request() and request.frame == page.main_frame

    def on_request(request):
        if is_main_document(request):
            pending["request"] = request

    def on_response(response):
        request = response.request
        if pending.get("request") is request:
            pending.pop("request")
        if is_main_document(request) and response.status >= 500:
            failures.append((response.status, request.method, response.url))

    def on_request_failed(request):
        if pending.get("request") is request:
            pending.pop("request")

    page.on("request", on_request)
    page.on("response", on_response)
    page.on("requestfailed", on_request_failed)
    stage = "click"
    try:
        try:
            locator.click()
            stage = "load"
            page.wait_for_load_state("domcontentloaded")
        except PlaywrightTimeoutError as exc:
            waiting_for_navigation = "scheduled navigations" in str(exc) if stage == "click" else True
            request = pending.get("request")
            if not (waiting_for_navigation and request):
                raise  # a real locator problem (or a timeout unrelated to the server)
            method, url, timeout_s = request.method, request.url, _timeout_s(exc)
            if retry_get and method == "GET":
                _backoff(page, log, 1, f"Site did not respond within {timeout_s}s to GET {url}")
                goto_with_retry(page, log, url, retries_used=1)
                return
            raise SiteUnavailableError(None, method, url, timeout_s) from exc
    finally:
        page.remove_listener("request", on_request)
        page.remove_listener("response", on_response)
        page.remove_listener("requestfailed", on_request_failed)
    if failures:
        status, method, url = failures[-1]
        if not (retry_get and method == "GET"):
            raise SiteUnavailableError(status, method, url)
        _backoff(page, log, 1, f"Site returned HTTP {status} on {url}")  # the failed click was attempt 1
        goto_with_retry(page, log, url, retries_used=1)
