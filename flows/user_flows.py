"""Reusable business flows built from page objects.

Tests call these for set-up steps so that each test reads as a short list of
business actions followed by its own assertions.
"""
from __future__ import annotations

from dataclasses import dataclass

import allure
from playwright.sync_api import Page

from pages.account_info_page import AccountInfoPage
from pages.product_details_page import ProductDetailsPage
from pages.products_page import ProductsPage
from pages.signup_login_page import SignupLoginPage
from utils.data_factory import User


@dataclass
class AddedProduct:
    name: str
    unit_price: int
    quantity: int


@allure.step("Sign up a new user through the UI")
def sign_up(page: Page, base_url: str, user: User) -> None:
    login_page = SignupLoginPage(page, base_url).open()
    login_page.start_signup(user.name, user.email)
    account_page = AccountInfoPage(page, base_url)
    account_page.wait_until_visible(account_page.heading, "Enter Account Information")
    account_page.fill_account_details(user)
    account_page.create_account()
    account_page.wait_until_visible(account_page.account_created, "Account Created!")
    account_page.continue_after_creation()


@allure.step("Log in through the UI")
def log_in(page: Page, base_url: str, user: User) -> None:
    login_page = SignupLoginPage(page, base_url).open()
    login_page.login(user.email, user.password)
    # Wait for the login to finish: a following navigation would otherwise cancel the in-flight request.
    login_page.wait_until_visible(login_page.header.logged_in_as, "Logged in as")


@allure.step("Search, open a product and add it to the cart")
def add_product_to_cart(page: Page, base_url: str, search_term: str, product_name: str,
                        quantity: int = 1) -> AddedProduct:
    products = ProductsPage(page, base_url).open()
    products.search(search_term)
    products.open_product(product_name)
    details = ProductDetailsPage(page, base_url)
    added = AddedProduct(name=details.product_name(), unit_price=details.product_price(), quantity=quantity)
    details.add_to_cart(quantity)
    details.view_cart()
    return added
