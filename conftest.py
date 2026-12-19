"""Shared fixtures and hooks.

Browser, context and page come from pytest-playwright (headed/headless, browser
choice, video and trace are command-line options). This file adds:
  * environment selection (--env) and configuration,
  * per-test context set-up: timeouts, ad blocking, and a hard guard against payment,
  * test data: unique users, created through the API where possible, always cleaned up,
  * screenshot on failure, attached to the Allure and HTML reports.
"""
from __future__ import annotations

import base64
import html
import re
from datetime import datetime
from pathlib import Path

import allure
import pytest
from playwright.sync_api import BrowserContext, Playwright, expect

from utils.api_client import AccountApi
from utils.config import ROOT_DIR, Settings, load_settings
from utils.data_factory import User, build_user
from utils.exceptions import UnsafeActionError
from utils.logger import get_logger

log = get_logger("conftest")
# Limited to the automationexercise host so it can never interfere with other sites (e.g. the opt-in Amazon suite).
PAYMENT_URL = re.compile(r"^https?://([^/]*\.)?automationexercise\.com/payment(_done)?(/|\?|$)")
AMAZON_RUN = False  # True when Amazon tests are part of this run (changes the HTML report header only)


# ---------- options & configuration ----------
def pytest_addoption(parser):
    parser.addoption("--env", action="store", default=None, help="Environment from config/settings.yaml (default: qa)")


def pytest_configure(config):
    (ROOT_DIR / "reports" / "logs").mkdir(parents=True, exist_ok=True)
    global AMAZON_RUN
    AMAZON_RUN = any("amazon" in str(a).replace("\\", "/").split("::")[0] for a in config.args)
    worker = getattr(config, "workerinput", {}).get("workerid")
    if worker:  # one log file per parallel worker, so logs do not interleave
        config.option.log_file = str(ROOT_DIR / "reports" / "logs" / f"test_run_{worker}.log")


@pytest.fixture(scope="session")
def settings(pytestconfig) -> Settings:
    s = load_settings(pytestconfig.getoption("--env"))
    log.info("Environment: %s (%s)", s.env, s.base_url)
    return s


@pytest.fixture(scope="session")
def base_url(settings) -> str:
    """Overrides pytest-base-url so page.goto('/path') and page objects use the configured URL."""
    return settings.base_url


@pytest.fixture(scope="session")
def browser_context_args(browser_context_args):
    return {**browser_context_args, "viewport": {"width": 1440, "height": 900}}


# ---------- per-test browser context set-up ----------
@pytest.fixture(autouse=True)
def _prepare_context(context: BrowserContext, settings: Settings):
    context.set_default_timeout(settings.timeouts.action)
    context.set_default_navigation_timeout(settings.timeouts.navigation)
    expect.set_options(timeout=settings.timeouts.assertion)

    # Block third-party ads/trackers: not part of the system under test and a common cause of flaky pop-ups.
    context.route(re.compile(settings.blocked_hosts_pattern), lambda route: route.abort())

    # Safety net: the suite stops at checkout. Any request to the payment pages is blocked and fails the test.
    payment_attempts: list[str] = []

    def _block_payment(route):
        payment_attempts.append(route.request.url)
        route.abort()

    context.route(PAYMENT_URL, _block_payment)
    yield
    if payment_attempts:
        raise UnsafeActionError(f"Test tried to open payment pages: {payment_attempts}")


# ---------- test data ----------
@pytest.fixture(scope="session")
def account_api(playwright: Playwright, settings: Settings):
    request = playwright.request.new_context()
    yield AccountApi(request, settings.api_base_url)
    request.dispose()


@pytest.fixture
def new_user(account_api) -> User:
    """A unique user that does NOT exist yet (for sign-up through the UI). Deleted afterwards if created."""
    user = build_user()
    yield user
    account_api.delete_account(user.email, user.password)


@pytest.fixture
def registered_user(account_api) -> User:
    """A unique user created through the API before the test and deleted after it."""
    user = build_user()
    account_api.create_account(user)
    yield user
    account_api.delete_account(user.email, user.password)


# ---------- HTML report customisation (pytest-html 4 / pytest-metadata 3) ----------
TYPE_ORDER = (("smoke", "Smoke"), ("negative", "Negative"), ("edge", "Edge"), ("regression", "Regression"))


def _scenario(item) -> str:
    """First docstring line, else the test name in sentence case; the parametrize id (without the browser) in brackets."""
    doc = (item.function.__doc__ or "").strip()
    text = doc.splitlines()[0].strip().rstrip(".") if doc else item.originalname.removeprefix("test_").replace("_", " ")
    text = text[:1].upper() + text[1:]
    callspec = getattr(item, "callspec", None)
    if callspec:
        browser = str(callspec.params.get("browser_name", ""))
        parts = [p for p in callspec.id.split("-") if p != browser]
        if parts:
            text += f" ({'-'.join(parts).replace('_', ' ')})"
    return text


def _test_type(item) -> str:
    return next((label for marker, label in TYPE_ORDER if item.get_closest_marker(marker)), "Regression")


def pytest_html_report_title(report):
    report.title = "E-commerce UI Automation – Test Execution Report"


def pytest_metadata(metadata, config):
    """Environment table: keep Python and Platform, drop local paths / package lists, add run information."""
    for key in [k for k, v in metadata.items()
                if k in ("Packages", "Plugins", "JAVA_HOME") or (isinstance(v, str) and (v.startswith("/") or ":\\" in v))]:
        metadata.pop(key, None)
    settings = load_settings(config.getoption("--env"))
    # On an xdist worker numprocesses is 0; the real worker count is in workerinput.
    workers = getattr(config, "workerinput", {}).get("workercount") or getattr(config.option, "numprocesses", None)
    if AMAZON_RUN:
        from amazon.config import amazon_settings
        metadata["Application under test"] = "amazon.in (live site)"
        metadata["Environment"] = "live (opt-in Amazon suite)"
        metadata["Base URL"] = amazon_settings().base_url
    else:
        metadata["Application under test"] = "automationexercise.com (public e-commerce demo)"
        metadata["Environment"] = settings.env
        metadata["Base URL"] = settings.base_url
    metadata["Browser"] = ", ".join(config.getoption("browser", None) or ["chromium"])
    metadata["Parallel workers"] = str(workers) if isinstance(workers, int) and workers > 0 else "1"
    metadata["Executed on"] = datetime.now().strftime("%d %b %Y, %H:%M")


def pytest_html_results_summary(prefix, summary, postfix):
    if AMAZON_RUN:
        prefix.append(
            "<p><b>Scope:</b> opt-in Amazon.in suite on the live site: sign-up validation, login (saved session), search, "
            "cart, quantity, removal, persistence and the checkout entry. No order is placed (an order guard blocks it), "
            "and only the test product is added to or removed from the cart. A robot check or Amazon outage is reported "
            "as an environment issue.</p>"
        )
        return
    prefix.append(
        "<p><b>Scope:</b> sign-up, login, search, product, cart and checkout (15 scenarios from the brief). "
        "The suite stops at the checkout screen; no order is placed and no payment details are used. "
        "Environment failures from the demo site are reported as SiteUnavailableError.</p>"
    )


def pytest_html_results_table_header(cells):
    cells[:] = [c for c in cells if "Links" not in c]
    test_at = next(i for i, c in enumerate(cells) if ">Test<" in c)
    cells.insert(test_at + 1, '<th class="sortable" data-column-type="scenario">Scenario</th>')
    cells.insert(test_at + 2, '<th class="sortable" data-column-type="type">Type</th>')


def pytest_html_results_table_row(report, cells):
    del cells[-1]  # the empty Links cell
    cells.insert(2, f'<td class="col-scenario">{html.escape(getattr(report, "scenario", ""))}</td>')
    cells.insert(3, f'<td class="col-type">{html.escape(getattr(report, "test_type", ""))}</td>')


# ---------- evidence on failure ----------
@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    report.scenario = _scenario(item)  # shown in the HTML report; also sent from xdist workers
    report.test_type = _test_type(item)
    if report.when != "call" or not report.failed:
        return
    # `page` for most tests; Amazon guest tests use `guest_page` (a separate context without a login).
    page = next((p for p in (item.funcargs.get("page"), item.funcargs.get("guest_page")) if p is not None), None)
    if page is None or page.is_closed():
        return
    try:
        shots = ROOT_DIR / "reports" / "screenshots"
        shots.mkdir(parents=True, exist_ok=True)
        path = Path(shots / f"{item.name}.png")
        if item.get_closest_marker("amazon"):
            # Real account: mask name, delivery address and payment areas, and keep the URL query out of the report.
            from amazon.privacy import privacy_masks
            png = page.screenshot(path=str(path), full_page=True, mask=privacy_masks(page))
            shown_url = page.url.split("?")[0]
        else:
            png = page.screenshot(path=str(path), full_page=True)
            shown_url = page.url
        allure.attach(png, name="screenshot on failure", attachment_type=allure.attachment_type.PNG)
        allure.attach(shown_url, name="url at failure", attachment_type=allure.attachment_type.TEXT)
        try:
            from pytest_html import extras as html_extras
            report.extras = getattr(report, "extras", []) + [html_extras.png(base64.b64encode(png).decode())]
        except ImportError:
            pass
        log.error("Test failed at %s – screenshot saved to %s", shown_url, path)
    except Exception as exc:  # evidence capture must never hide the real failure
        log.warning("Could not capture failure screenshot: %s", exc)
