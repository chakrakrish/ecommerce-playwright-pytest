"""Fixtures for the opt-in Amazon.in suite.

* Logged-in tests reuse the session saved by `python -m amazon.auth_setup` (storage state).
* Guest tests get a fresh context with no session.
* An order guard is installed on EVERY browser context used here and fails the test if an order request is made.
* Tests touch only the product they add; they never empty the user's cart and never touch a product
  that was already in it.
* Privacy: video and tracing are forced off for these tests, failure text is redacted, screenshots are masked
  (see amazon/privacy.py and the failure hook in the root conftest.py).
* The suite uses one real account and cart, so it refuses to run in parallel.
"""
from __future__ import annotations

import re

import pytest
from playwright.sync_api import Browser, BrowserContext, expect

from amazon.config import amazon_settings
from amazon.pages.header import AmazonHeader
from amazon.pages.shopping_pages import CartPage
from amazon.privacy import redact_failure_text
from utils.exceptions import UnsafeActionError
from utils.logger import get_logger

log = get_logger("amazon.conftest")
CONTEXT_OPTIONS = {"locale": "en-IN", "timezone_id": "Asia/Kolkata", "viewport": {"width": 1440, "height": 900}}


# ---------- run-level rules ----------
def pytest_configure(config):
    workers = getattr(config.option, "numprocesses", None)
    if workers and not hasattr(config, "workerinput"):
        raise pytest.UsageError("The Amazon suite uses one real account and cart: run it without -n / xdist.")


def pytest_collection_modifyitems(items):
    for item in items:
        if "/amazon/" in str(item.fspath).replace("\\", "/"):
            item.add_marker(pytest.mark.amazon)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_setup(item):
    """Amazon pages show a name, delivery address and payment methods: never record video or traces of them,
    whatever pytest.ini or the command line says. Restored afterwards so other suites are unaffected."""
    opts = item.config.option
    saved = (getattr(opts, "video", None), getattr(opts, "tracing", None))
    opts.video, opts.tracing = "off", "off"
    item.stash[_SAVED_OPTS] = saved
    yield


@pytest.hookimpl(hookwrapper=True, trylast=True)
def pytest_runtest_teardown(item):
    yield  # fixtures (and Playwright's artifact handling, which reads the options) are finished here
    saved = item.stash.get(_SAVED_OPTS, None)
    if saved:
        item.config.option.video, item.config.option.tracing = saved


_SAVED_OPTS = pytest.StashKey[tuple]()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.failed and report.longrepr is not None:
        text = str(report.longrepr)
        redacted = redact_failure_text(text)
        if redacted != text:
            report.longrepr = redacted


# ---------- configuration ----------
@pytest.fixture(scope="session")
def base_url() -> str:
    """Overrides the automationexercise base URL for tests in this folder."""
    return amazon_settings().base_url


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    args = {**browser_context_args, **CONTEXT_OPTIONS}
    state = amazon_settings().storage_state
    if state.exists():
        args["storage_state"] = str(state)
    return args


@pytest.fixture(scope="session", autouse=True)
def _suite_banner():
    log.info("Suite: amazon (%s)", amazon_settings().base_url)


@pytest.fixture(autouse=True)
def _prepare_context(context: BrowserContext):
    """Replaces the root fixture of the same name, which uses the automationexercise settings (URLs, timeouts,
    ad blocking). Amazon tests take everything from amazon/settings.yaml."""
    s = amazon_settings()
    context.set_default_timeout(s.action_timeout_ms)
    context.set_default_navigation_timeout(s.navigation_timeout_ms)
    expect.set_options(timeout=s.assertion_timeout_ms)
    yield


# ---------- order guard (installed on every context) ----------
def _install_order_guard(context: BrowserContext) -> list[str]:
    attempts: list[str] = []

    def block(route):
        attempts.append(route.request.url)
        route.abort()

    context.route(re.compile(amazon_settings().order_guard_pattern, re.I), block)
    return attempts


def _guarded_context(browser: Browser, **options):
    """A new context with Amazon timeouts and the order guard. Yields (context, attempts)."""
    s = amazon_settings()
    context = browser.new_context(**options)
    context.set_default_timeout(s.action_timeout_ms)
    context.set_default_navigation_timeout(s.navigation_timeout_ms)
    return context, _install_order_guard(context)


@pytest.fixture(autouse=True)
def _amazon_order_guard(context: BrowserContext):
    """Guards the pytest-playwright default context (used by `page` / signed_in_page)."""
    attempts = _install_order_guard(context)
    yield
    if attempts:
        raise UnsafeActionError(f"Amazon test tried to place an order: {attempts}")


@pytest.fixture
def guest_page(browser: Browser):
    """A page with no Amazon session (fresh context, order guard installed)."""
    context, attempts = _guarded_context(browser, **CONTEXT_OPTIONS)
    yield context.new_page()
    context.close()
    if attempts:
        raise UnsafeActionError(f"Amazon guest test tried to place an order: {attempts}")


@pytest.fixture
def second_session(browser: Browser, browser_context_args):
    """A second browser session of the same saved login, with the order guard installed."""
    context, attempts = _guarded_context(browser, **browser_context_args)
    yield context
    context.close()
    if attempts:
        raise UnsafeActionError(f"Amazon second-session test tried to place an order: {attempts}")


@pytest.fixture
def signed_in_page(page):
    """A page with the saved Amazon session. Skips with instructions if there is no valid session."""
    if not amazon_settings().storage_state.exists():
        pytest.skip("No Amazon session. Run `python -m amazon.auth_setup` and sign in (OTP entered by you).")
    header = AmazonHeader(page)
    header.open("/")
    if not header.is_signed_in():
        pytest.skip("Saved Amazon session has expired. Run `python -m amazon.auth_setup` again.")
    return page


# ---------- cart safety ----------
class CartTracker:
    """Registers every product a test is about to add. Refuses (skips) if the account already had it in its cart,
    and removes at the end only products it registered."""

    def __init__(self, page, preexisting: set[str]):
        self.page, self.preexisting, self.added = page, preexisting, []

    def track(self, asin: str) -> None:
        if asin in self.preexisting:
            pytest.skip(f"Product {asin} is already in the account's cart; the test will not touch the user's own item.")
        self.added.append(asin)


@pytest.fixture
def cart_cleanup(signed_in_page):
    cart = CartPage(signed_in_page).open()
    tracker = CartTracker(signed_in_page, cart.asins_in_cart())
    yield tracker
    for asin in tracker.added:
        try:
            cart.remove_if_present(asin)
        except Exception as exc:  # cleanup must not hide the test result
            log.warning("Could not remove test product %s from the cart: %s", asin, exc)
