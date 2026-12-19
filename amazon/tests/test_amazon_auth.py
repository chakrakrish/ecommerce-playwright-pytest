"""Amazon.in – sign-up validation and login.

New-user sign-up is NOT completed on Amazon: it sends an OTP to a real mobile number.
Only validation is tested here: nothing is ever entered into the create-account form, so no OTP is requested. Full sign-up is covered
in the automationexercise suite.
"""
import re
import uuid

import allure
import pytest
from playwright.sync_api import expect

from amazon.config import amazon_data
from amazon.pages.auth_pages import CreateAccountPage, SignInPage
from amazon.pages.header import AmazonHeader

DATA = amazon_data()


def _open_create_account(page) -> CreateAccountPage:
    """Sign-in page -> an email that has no account -> 'Proceed to create an account' (no OTP at this point)."""
    header = AmazonHeader(page)
    header.open("/")
    header.go_to_sign_in()
    signin = SignInPage(page)
    signin.submit_email(f"{DATA['unknown_email_prefix']}.{uuid.uuid4().hex[:10]}@example.com")
    signin.click(signin.proceed_to_create, "Proceed to create an account")
    form = CreateAccountPage(page)
    expect(form.heading).to_be_visible()
    return form


@allure.feature("Amazon – Authentication")
@pytest.mark.negative
def test_amazon_signup_requires_all_fields(guest_page):
    """Amazon sign-up shows an error for every missing field and requests no OTP."""
    form = _open_create_account(guest_page)
    form.press_submit()

    expect(form.name_missing).to_be_visible()
    expect(form.mobile_missing).to_be_visible()
    expect(form.otp_screen).to_have_count(0)
    expect(guest_page).to_have_url(re.compile(r"/ap/register"))


@allure.feature("Amazon – Authentication")
@pytest.mark.negative
@pytest.mark.parametrize("value, alert", [
    ("", "empty_error"),
    ("not-an-email", "invalid_email_error"),
], ids=["empty", "malformed_email"])
def test_amazon_signin_rejects_invalid_identifier(guest_page, value, alert):
    """Sign-in/sign-up entry rejects an empty or malformed email before anything is sent."""
    header = AmazonHeader(guest_page)
    header.open("/")
    header.go_to_sign_in()
    signin = SignInPage(guest_page)
    signin.submit_email(value)

    expect(getattr(signin, alert)).to_be_visible()
    expect(guest_page.locator("#ap_password")).to_have_count(0)


@allure.feature("Amazon – Authentication")
@pytest.mark.regression
def test_amazon_saved_session_is_signed_in(signed_in_page):
    """The saved session (from the one-time manual login with OTP) opens Amazon signed in."""
    header = AmazonHeader(signed_in_page)
    expect(header.account_greeting).to_contain_text(re.compile(r"^Hello, (?!sign in)", re.I))


@allure.feature("Amazon – Authentication")
@pytest.mark.negative
def test_amazon_login_with_unknown_email_is_rejected(guest_page):
    """Login with an email that has no Amazon account does not sign in."""
    header = AmazonHeader(guest_page)
    header.open("/")
    header.go_to_sign_in()
    signin = SignInPage(guest_page)
    signin.submit_email(f"{DATA['unknown_email_prefix']}.{uuid.uuid4().hex[:10]}@example.com")

    # Amazon either shows "cannot find an account" or offers to create a new account – both mean no sign-in.
    expect(signin.error_box.or_(guest_page.get_by_text(re.compile(r"(cannot find an account|new to Amazon|create.*account)", re.I)).first)).to_be_visible()
    expect(guest_page.locator("#ap_password")).to_have_count(0)
