"""BasePage: shared navigation, logging and error handling for every page object.

All UI actions go through `_step`, which:
  * logs the action,
  * records it as an Allure step,
  * turns a Playwright timeout into a PageActionError that names the page and element.
"""
from __future__ import annotations

from playwright.sync_api import Locator, Page

from components.header import Header
from utils.exceptions import PageActionError
from utils.logger import get_logger
from utils.navigation import click_and_check, goto_with_retry
from utils.steps import step


class BasePage:
    PATH = "/"

    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url.rstrip("/")
        self.header = Header(page)
        self.log = get_logger(type(self).__name__)

    # ---------- navigation ----------
    @property
    def url(self) -> str:
        return f"{self.base_url}{self.PATH}"

    def open(self):
        """Opens the page. A 5xx answer is retried (a GET is safe to repeat), then reported as SiteUnavailableError."""
        with self._step(f"Open {self.url}"):
            goto_with_retry(self.page, self.log, self.url)
        return self

    # ---------- environment failures (the public demo site throttles under load) ----------
    def submit(self, locator: Locator, element: str, *, retry_get: bool = False) -> None:
        """Click something that submits a form or follows a link; a 5xx answer raises SiteUnavailableError.

        retry_get=True is only for requests that are safe to repeat (the search, a GET): see utils/navigation.py."""
        with self._step(f"Click '{element}'"):
            click_and_check(self.page, self.log, locator, retry_get=retry_get)

    def ensure_scripts_ready(self) -> None:
        """The site binds its buttons with jQuery. A click before it loads (or if it failed to load) does nothing.

        Waits for the page load, reloads once if jQuery is missing, and fails clearly if it is still missing."""
        with self._step("Wait for page scripts (jQuery)"):
            self.page.wait_for_load_state("load")
            if self._jquery_loaded():
                return
            self.log.warning("jQuery missing on %s - reloading once", self.page.url)
            self.page.reload(wait_until="load")
            if not self._jquery_loaded():
                raise PageActionError(f"[{type(self).__name__}] jQuery failed to load on {self.page.url} after a reload")

    def _jquery_loaded(self) -> bool:
        return bool(self.page.evaluate("typeof window.jQuery !== 'undefined'"))

    def wait_until_visible(self, locator: Locator, element: str) -> None:
        with self._step(f"Wait for '{element}' to be visible"):
            locator.wait_for(state="visible")

    # ---------- reusable actions ----------
    def _step(self, description: str):
        return step(self.log, type(self).__name__, description)

    def click(self, locator: Locator, element: str) -> None:
        with self._step(f"Click '{element}'"):
            locator.click()

    def click_and_expect_response(self, locator: Locator, element: str, url_part: str, attempts: int = 3) -> None:
        """Click something that fires an AJAX call and check the call succeeded.

        The public demo site answers with 503 when it is busy (seen with parallel workers), and the page then
        silently does nothing. A 5xx is retried; anything still failing is reported with its status code."""
        status = None
        for attempt in range(1, attempts + 1):
            with self._step(f"Click '{element}' (expects {url_part})"):
                with self.page.expect_response(lambda r: url_part in r.url) as response_info:
                    locator.click()
                status = response_info.value.status
            if status < 500:
                return
            self.log.warning("%s returned HTTP %s (attempt %s/%s) - retrying", url_part, status, attempt, attempts)
        raise PageActionError(f"[{type(self).__name__}] '{element}': {url_part} kept returning HTTP {status}")

    def fill(self, locator: Locator, value: str, element: str, secret: bool = False) -> None:
        shown = "******" if secret else value
        with self._step(f"Fill '{element}' with '{shown}'"):
            locator.fill(value)

    def select(self, locator: Locator, value: str, element: str) -> None:
        with self._step(f"Select '{value}' in '{element}'"):
            locator.select_option(value)

    def text_of(self, locator: Locator, element: str) -> str:
        with self._step(f"Read '{element}'"):
            return locator.inner_text().strip()
