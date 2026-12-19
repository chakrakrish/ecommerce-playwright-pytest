"""/login – holds both the 'New User Signup!' and 'Login to your account' forms."""
from pages.base_page import BasePage
from utils.exceptions import SiteUnavailableError


class SignupLoginPage(BasePage):
    PATH = "/login"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        # Sign-up form
        self.signup_name = page.locator("[data-qa='signup-name']")
        self.signup_email = page.locator("[data-qa='signup-email']")
        self.signup_button = page.locator("[data-qa='signup-button']")
        self.signup_error = page.locator("form[action='/signup'] p")
        # Login form
        self.login_email = page.locator("[data-qa='login-email']")
        self.login_password = page.locator("[data-qa='login-password']")
        self.login_button = page.locator("[data-qa='login-button']")
        self.login_error = page.locator("form[action='/login'] p")

    def start_signup(self, name: str, email: str) -> None:
        self.fill(self.signup_name, name, "Signup name")
        self.fill(self.signup_email, email, "Signup email")
        self.submit(self.signup_button, "Signup")

    def login(self, email: str, password: str) -> None:
        """Logging in creates no data, so a 5xx / missing answer is retried once (sign-up is never retried)."""
        try:
            self._submit_login(email, password)
        except SiteUnavailableError as exc:
            self.log.warning("%s – retry 1/1", exc.reason)
            self.page.wait_for_timeout(1000)
            self.open()  # the failed submit left an error page; start from a fresh form
            self._submit_login(email, password)

    def _submit_login(self, email: str, password: str) -> None:
        self.fill(self.login_email, email, "Login email")
        self.fill(self.login_password, password, "Login password", secret=True)
        self.submit(self.login_button, "Login")
