"""Fixtures for the opt-in Amazon.in suite.

* Logged-in tests reuse the session saved by `python -m amazon.auth_setup` (storage state).
* Guest tests get a fresh context with no session.
* An order guard blocks every request that could place an order and fails the test.
* Tests touch only the product they add; they never empty the user's cart.
"""
from __future__ import annotations

import re

import pytest
from playwright.sync_api import Browser, BrowserContext

from amazon.config import amazon_settings
from amazon.pages.header import AmazonHeader
from amazon.pages.shopping_pages import CartPage
from utils.exceptions import UnsafeActionError
from utils.logger import get_logger

log = get_logger("amazon.conftest")
CONTEXT_OPTIONS = {"locale": "en-IN", "timezone_id": "Asia/Kolkata", "viewport": {"width": 1440, "height": 900}}


def pytest_collection_modifyitems(items):
    for item in items:
        if "/amazon/" in str(item.fspath).replace("\\", "/"):
            item.add_marker(pytest.mark.amazon)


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


def _install_order_guard(context: BrowserContext) -> list[str]:
    attempts: list[str] = []

    def block(route):
        attempts.append(route.request.url)
        route.abort()

    context.route(re.compile(amazon_settings().order_guard_pattern, re.I), block)
    return attempts


@pytest.fixture(autouse=True)
def _amazon_order_guard(context: BrowserContext):
    attempts = _install_order_guard(context)
    yield
    if attempts:
        raise UnsafeActionError(f"Amazon test tried to place an order: {attempts}")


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


@pytest.fixture
def guest_page(browser: Browser):
    """A page with no Amazon session (fresh context, order guard installed)."""
    context = browser.new_context(**CONTEXT_OPTIONS)
    context.set_default_timeout(15000)
    context.set_default_navigation_timeout(30000)
    attempts = _install_order_guard(context)
    page = context.new_page()
    yield page
    context.close()
    if attempts:
        raise UnsafeActionError(f"Amazon guest test tried to place an order: {attempts}")


@pytest.fixture
def second_session(browser: Browser, browser_context_args):
    """A second browser session of the same saved login, with the order guard installed."""
    context = browser.new_context(**browser_context_args)
    context.set_default_timeout(15000)
    context.set_default_navigation_timeout(30000)
    attempts = _install_order_guard(context)
    yield context
    context.close()
    if attempts:
        raise UnsafeActionError(f"Amazon second-session test tried to place an order: {attempts}")


@pytest.fixture
def cart_cleanup(signed_in_page):
    """Collects ASINs a test adds and removes only those afterwards (never the user's other items)."""
    added: list[str] = []
    yield added
    cart = CartPage(signed_in_page)
    for asin in added:
        try:
            cart.remove_if_present(asin)
        except Exception as exc:  # cleanup must not hide the test result
            log.warning("Could not remove test product %s from the cart: %s", asin, exc)
