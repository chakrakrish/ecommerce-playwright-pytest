"""One place that logs a UI action, records it as an Allure step and turns a
Playwright timeout into a PageActionError naming the page and element.
Used by BasePage and by components (e.g. Header) so every action behaves the same."""
from __future__ import annotations

import logging
from contextlib import contextmanager

import allure
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from utils.exceptions import PageActionError


@contextmanager
def step(log: logging.Logger, owner: str, description: str):
    log.info(description)
    with allure.step(description):
        try:
            yield
        except PlaywrightTimeoutError as exc:
            message = f"[{owner}] {description} – timed out"
            log.error(message)
            raise PageActionError(message) from exc
