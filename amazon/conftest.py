"""Fixtures for the opt-in Amazon.in suite.

* Logged-in tests reuse the session saved by `python -m amazon.auth_setup` (storage state).
* Guest tests get a fresh context with no session.
* An order guard is installed on EVERY browser context used here and fails the test if an order request is made.
* Tests touch only the product they add; they never empty the user's cart and never touch a product
  that was already in it.
* Privacy: video and tracing are forced off for these tests, failure text is redacted, screenshots are masked
  (see amazon/privacy.py and the failure hook in the root conftest.py). The only exception is the explicit opt-in
  `--amazon-record`, which saves a video per test to reports/amazon/videos/ (tracing stays off).
* The suite uses one real account and cart, so it refuses to run in parallel.
"""
from __future__ import annotations

import re
from pathlib import Path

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


def _recording(config) -> bool:
    return bool(config.getoption("--amazon-record"))


_VIDEO_PAGES = pytest.StashKey[list]()


def _videos_dir(config) -> Path:
    return Path(config.option.output).parent / "videos"  # <suite report folder>/videos


def _safe_name(name: str) -> str:
    return re.sub(r"[^\w.-]+", "_", name).strip("_")


def _track_pages(request, context: BrowserContext) -> None:
    """With --amazon-record: remember every page of this test's contexts, to save their videos afterwards."""
    if _recording(request.config):
        context.on("page", request.node.stash.setdefault(_VIDEO_PAGES, []).append)


def _save_videos(item) -> None:
    pages = item.stash.get(_VIDEO_PAGES, [])
    folder = _videos_dir(item.config)
    for index, page in enumerate(pages, start=1):
        try:
            video = page.video
            if not video:
                continue
            folder.mkdir(parents=True, exist_ok=True)
            page.close()  # closing the page finishes its video (its context may still be open at this point)
            suffix = "" if len(pages) == 1 else f"_{index}"
            video.save_as(folder / f"{_safe_name(item.name)}{suffix}.webm")  # waits until the page is closed
            video.delete()
        except Exception as exc:  # a missing video must not change the test result
            log.warning("Could not save the video of %s: %s", item.name, exc)


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_setup(item):
    """Amazon pages show a name, delivery address and payment methods: never record video or traces of them,
    whatever pytest.ini or the command line says. Restored afterwards so other suites are unaffected."""
    opts = item.config.option
    saved = (getattr(opts, "video", None), getattr(opts, "tracing", None))
    opts.video, opts.tracing = "off", "off"  # the plugin never records; --amazon-record records the pages itself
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
def _video_options(config) -> dict:
    if not _recording(config):
        return {}
    folder = Path(config.option.output) / "_recording"  # temporary: videos are renamed into reports/amazon/videos/
    return {"record_video_dir": str(folder), "record_video_size": {"width": 1280, "height": 720}}


@pytest.fixture(scope="session")
def base_url() -> str:
    """Overrides the automationexercise base URL for tests in this folder."""
    return amazon_settings().base_url


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args, pytestconfig):
    args = {**browser_context_args, **CONTEXT_OPTIONS, **_video_options(pytestconfig)}
    state = amazon_settings().storage_state
    if state.exists():
        args["storage_state"] = str(state)
    return args


@pytest.fixture(scope="session", autouse=True)
def _suite_banner(pytestconfig):
    log.info("Suite: amazon (%s)", amazon_settings().base_url)
    if _recording(pytestconfig):
        log.warning("--amazon-record: videos in %s show account details (name, address). Do not share them.",
                    _videos_dir(pytestconfig))


@pytest.fixture(autouse=True)
def _amazon_video_saver(request):
    """With --amazon-record: after the test's contexts are closed (function fixtures finish before the session's
    Playwright is stopped, which is too late for a teardown hook on the last test), save the videos."""
    yield
    _save_videos(request.node)


@pytest.fixture(autouse=True)
def _prepare_context(context: BrowserContext, request):
    """Replaces the root fixture of the same name, which uses the automationexercise settings (URLs, timeouts,
    ad blocking). Amazon tests take everything from amazon/settings.yaml."""
    s = amazon_settings()
    context.set_default_timeout(s.action_timeout_ms)
    context.set_default_navigation_timeout(s.navigation_timeout_ms)
    expect.set_options(timeout=s.assertion_timeout_ms)
    _track_pages(request, context)
    yield


# ---------- order guard (installed on every context) ----------
def _install_order_guard(context: BrowserContext) -> list[str]:
    attempts: list[str] = []

    def block(route):
        attempts.append(route.request.url)
        route.abort()

    context.route(re.compile(amazon_settings().order_guard_pattern, re.I), block)
    return attempts


def _guarded_context(browser: Browser, request, **options):
    """A new context with Amazon timeouts and the order guard (and video, if opted in). Returns (context, attempts)."""
    s = amazon_settings()
    context = browser.new_context(**{**_video_options(request.config), **options})
    _track_pages(request, context)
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
def guest_page(browser: Browser, request):
    """A page with no Amazon session (fresh context, order guard installed)."""
    context, attempts = _guarded_context(browser, request, **CONTEXT_OPTIONS)
    yield context.new_page()
    context.close()
    if attempts:
        raise UnsafeActionError(f"Amazon guest test tried to place an order: {attempts}")


@pytest.fixture
def second_session(browser: Browser, browser_context_args, request):
    """A second browser session of the same saved login, with the order guard installed."""
    context, attempts = _guarded_context(browser, request, **browser_context_args)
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
    """Registers every product a test is about to add and removes at the end only those. `preexisting` holds the
    ASINs the account already had in its cart before the test: the flow never picks (or touches) those."""

    def __init__(self, page, preexisting: set[str]):
        self.page, self.preexisting, self.added = page, preexisting, []

    def track(self, asin: str) -> None:
        if asin in self.preexisting:
            raise UnsafeActionError(f"{asin} was already in the user's cart: refusing to touch it")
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
