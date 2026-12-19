"""Amazon sign-in and create-account pages (used only for validation tests; no account is created)."""
from amazon.pages.base import AmazonPage


class SignInPage(AmazonPage):
    def __init__(self, page):
        super().__init__(page)
        self.email = page.locator("#ap_email, #ap_email_login").first
        self.continue_button = page.locator("#continue, input[type='submit'][aria-labelledby='continue-announce']").first
        self.error_box = page.locator("#auth-error-message-box, #auth-email-invalid-claim-alert, .a-alert-error").first
        self.create_account = page.locator("#createAccountSubmit, a#register_accordion_header, a[href*='/ap/register']").first

    def submit_email(self, email: str) -> None:
        self.fill(self.email, email, "Email or mobile")
        self.click(self.continue_button, "Continue")


class CreateAccountPage(AmazonPage):
    def __init__(self, page):
        super().__init__(page)
        self.name = page.locator("#ap_customer_name")
        self.mobile = page.locator("#ap_phone_number")
        self.password = page.locator("#ap_password")
        self.submit = page.locator("#continue")
        self.name_missing = page.locator("#auth-customerName-missing-alert")
        self.mobile_missing = page.locator("#auth-phoneNumber-missing-alert")
        self.password_missing = page.locator("#auth-password-missing-alert")
        self.password_invalid = page.locator("#auth-password-invalid-password-alert")
        self.mobile_invalid = page.locator(
            "#auth-phoneNumber-invalid-phone-alert, #auth-phoneNumber-invalid-alert, .a-alert-error"
        ).first
        self.otp_screen = page.locator("input[name='code'], #cvf-input-code, #auth-pv-enter-code")

    def fill_form(self, name: str, mobile: str, password: str) -> None:
        self.fill(self.name, name, "Your name")
        self.fill(self.mobile, mobile, "Mobile number")
        self.fill(self.password, password, "Password", secret=True)

    def press_submit(self) -> None:
        self.click(self.submit, "Verify mobile number / Continue")
