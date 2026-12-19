"""Sign-up and login: negative cases and the login/logout round trip."""
import allure
import pytest
from playwright.sync_api import expect

from components.header import Header
from flows import user_flows
from pages.account_info_page import AccountInfoPage
from pages.signup_login_page import SignupLoginPage


@allure.feature("Authentication")
@pytest.mark.auth
@pytest.mark.negative
@pytest.mark.regression
def test_sign_up_with_an_existing_email_is_rejected(page, base_url, registered_user):
    """Sign-up with an already registered email is rejected."""
    login_page = SignupLoginPage(page, base_url).open()
    login_page.start_signup("Duplicate User", registered_user.email)

    expect(login_page.signup_error).to_have_text("Email Address already exist!")
    expect(AccountInfoPage(page, base_url).heading).to_have_count(0)  # no account form is offered


@allure.feature("Authentication")
@pytest.mark.auth
@pytest.mark.negative
@pytest.mark.regression
@pytest.mark.parametrize("case", ["wrong_password", "unknown_email"])
def test_login_with_invalid_credentials_is_rejected(page, base_url, registered_user, case):
    """Login with invalid credentials is rejected."""
    email = registered_user.email if case == "wrong_password" else f"unknown.{registered_user.email}"
    login_page = SignupLoginPage(page, base_url).open()
    login_page.login(email, "Wrong-Password-123")

    expect(login_page.login_error).to_have_text("Your email or password is incorrect!")
    expect(Header(page, base_url).logged_in_as).to_have_count(0)


@allure.feature("Authentication")
@pytest.mark.auth
@pytest.mark.regression
def test_registered_user_can_log_in_and_log_out(page, base_url, registered_user):
    """Registered user can log in and log out."""
    header = Header(page, base_url)
    user_flows.log_in(page, base_url, registered_user)
    expect(header.logged_in_as).to_contain_text(registered_user.name)

    header.logout()
    expect(header.logged_in_as).to_have_count(0)
    expect(header.signup_login_link).to_be_visible()


@allure.feature("Authentication")
@pytest.mark.auth
@pytest.mark.negative
@pytest.mark.regression
@pytest.mark.parametrize(
    "name, email, invalid_field",
    [
        ("Test User", "not-an-email", "signup_email"),
        ("", "valid.address@example.com", "signup_name"),
    ],
    ids=["malformed_email", "empty_name"],
)
def test_sign_up_with_invalid_data_is_blocked(page, base_url, name, email, invalid_field):
    """Sign-up with invalid data is blocked by form validation."""
    login_page = SignupLoginPage(page, base_url).open()
    login_page.start_signup(name, email)

    field = getattr(login_page, invalid_field)
    assert not field.evaluate("el => el.checkValidity()"), f"{invalid_field} accepted {name!r}/{email!r}"
    assert field.evaluate("el => el.validationMessage"), f"No validation message for {invalid_field}"
    expect(AccountInfoPage(page, base_url).heading).to_have_count(0)
