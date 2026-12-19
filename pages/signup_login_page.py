"""/login – holds both the 'New User Signup!' and 'Login to your account' forms."""
from pages.base_page import BasePage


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
        self.fill(self.login_email, email, "Login email")
        self.fill(self.login_password, password, "Login password", secret=True)
        self.submit(self.login_button, "Login")
