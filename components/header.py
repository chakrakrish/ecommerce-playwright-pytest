"""Top navigation bar, shared by every page (component object)."""
from playwright.sync_api import Page

from utils.logger import get_logger
from utils.navigation import click_and_check
from utils.steps import step


class Header:
    def __init__(self, page: Page, base_url: str = ""):  # base_url kept so existing callers need no change
        self.page = page
        self.log = get_logger("Header")
        nav = page.locator("#header .shop-menu")
        self.signup_login_link = nav.locator("a[href='/login']")
        self.logout_link = nav.locator("a[href='/logout']")
        self.logged_in_as = nav.locator("a", has_text="Logged in as")

    def logout(self) -> None:
        """Logs out (a GET to /logout -> /login, so a 5xx is retried) and waits for the logged-out header."""
        with step(self.log, "Header", "Click 'Logout'"):
            click_and_check(self.page, self.log, self.logout_link, retry_get=True)
            self.signup_login_link.wait_for(state="visible")
