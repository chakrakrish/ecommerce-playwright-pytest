"""Amazon sign-in and create-account pages.

Amazon.in uses one unified entry ("Sign in or create account"). Only validation is exercised:
the create-account form is opened and submitted EMPTY (its name/mobile fields are deliberately not modelled); it is never filled with data, because a
filled form moves on to mobile verification (an OTP to a real phone number).
"""
import re

from amazon.pages.base import AmazonPage


class SignInPage(AmazonPage):
    def __init__(self, page):
        super().__init__(page)
        self.email = page.locator("#ap_email_login, #ap_email").first
        self.continue_button = page.locator("#continue").first
        self.empty_error = page.locator("#empty-claim-alert")
        self.invalid_email_error = page.locator("#invalid-email-alert")
        self.new_to_amazon = page.get_by_role("heading", name="It looks like you are new to Amazon")
        self.password = page.locator("#ap_password")
        self.proceed_to_create = page.get_by_role("button", name="Proceed to create an account")

    def submit_email(self, email: str) -> None:
        self.fill(self.email, email, "Email or mobile")
        self.click(self.continue_button, "Continue")


class CreateAccountPage(AmazonPage):
    def __init__(self, page):
        super().__init__(page)
        self.heading = page.get_by_role("heading", name="Create Account")
        self.submit = page.locator("#continue")
        self.name_missing = page.get_by_text("Enter your name").first
        self.mobile_missing = page.get_by_text(re.compile(r"Enter your (mobile number|email or mobile phone number)")).first
        self.otp_screen = page.locator("input[name='code'], #cvf-input-code, #auth-pv-enter-code")

    def press_submit(self) -> None:
        self.click(self.submit, "Continue (empty form)")
