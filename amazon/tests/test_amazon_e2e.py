"""Amazon.in – happy flow for a signed-in user, up to the checkout screen (no order is placed).

Sign-up is not part of this flow on Amazon (it requires an OTP on a real mobile number);
login uses the session saved by the one-time manual login.
"""
import re

import allure
import pytest
from playwright.sync_api import expect

from amazon import flows
from amazon.config import amazon_data
from amazon.pages.header import AmazonHeader
from amazon.pages.shopping_pages import CartPage, CheckoutPage, ProductPage

CANDIDATES = amazon_data()["products"]


@allure.feature("Amazon – End-to-end")
@pytest.mark.smoke
@pytest.mark.regression
def test_amazon_signed_in_user_can_add_to_cart_and_reach_checkout(signed_in_page, cart_cleanup):
    """Signed-in user searches, selects, adds to cart, validates the cart and reaches checkout."""
    page = signed_in_page
    header = AmazonHeader(page)

    with allure.step("1. Signed in (saved session)"):
        expect(header.account_greeting).to_contain_text(re.compile(r"^Hello, (?!sign in)", re.I))

    with allure.step("2. Search and select the first currently buyable product"):
        chosen = flows.select_buyable_product(page, CANDIDATES, cart_cleanup)  # registered for cleanup before adding
        asin, price = chosen.asin, chosen.price
        assert re.search(chosen.title_keyword, chosen.title, re.I), f"Opened the wrong product: {chosen.title}"

    with allure.step("3. Add to cart"):
        ProductPage(page).add_to_cart()

    with allure.step("4. Validate the cart"):
        cart = CartPage(page).open()
        expect(cart.has_item(asin)).to_have_count(1)
        quantity = cart.item_quantity(asin)
        assert cart.item_price(asin) == pytest.approx(price), "Cart price differs from the product page"

    with allure.step("5. Proceed to checkout and validate (no order placed)"):
        cart.proceed_to_checkout()
        checkout = CheckoutPage(page)
        checkout.check_not_blocked()
        expect(page).to_have_url(CheckoutPage.URL_PATTERN)
        expect(checkout.delivery_section).to_be_visible()
        assert checkout.order_total() >= price * quantity - 0.01, "Order total is below the cart value"
