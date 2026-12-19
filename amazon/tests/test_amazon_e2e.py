"""Amazon.in – happy flow for a signed-in user, up to the checkout screen (no order is placed).

Sign-up is not part of this flow on Amazon (it requires an OTP on a real mobile number);
login uses the session saved by the one-time manual login.
"""
import re

import allure
import pytest
from playwright.sync_api import expect

from amazon.config import amazon_data
from amazon.pages.header import AmazonHeader
from amazon.pages.shopping_pages import CartPage, CheckoutPage, ProductPage, SearchResultsPage

PRODUCT = amazon_data()["product"]


@allure.feature("Amazon – End-to-end")
@pytest.mark.smoke
@pytest.mark.regression
def test_amazon_signed_in_user_can_add_to_cart_and_reach_checkout(signed_in_page, cart_cleanup):
    """Signed-in user searches, selects, adds to cart, validates the cart and reaches checkout."""
    page = signed_in_page
    header = AmazonHeader(page)

    with allure.step("1. Signed in (saved session)"):
        expect(header.account_greeting).to_contain_text(re.compile(r"^Hello, (?!sign in)", re.I))

    with allure.step("2. Search"):
        header.search(PRODUCT["search_term"])
        results = SearchResultsPage(page)
        expect(results.results.first).to_be_visible()

    with allure.step("3. Select the product"):
        asin = results.open_result(PRODUCT["title_keyword"])
        cart_cleanup.append(asin)
        product = ProductPage(page)
        title = product.product_title()
        assert re.search(PRODUCT["title_keyword"], title, re.I), f"Opened the wrong product: {title}"
        price = product.product_price()

    with allure.step("4. Add to cart"):
        product.add_to_cart()

    with allure.step("5. Validate the cart"):
        cart = CartPage(page).open()
        expect(cart.has_item(asin)).to_have_count(1)
        quantity = cart.item_quantity(asin)
        assert cart.item_price(asin) == pytest.approx(price), "Cart price differs from the product page"

    with allure.step("6. Proceed to checkout and validate (no order placed)"):
        cart.proceed()
        checkout = CheckoutPage(page)
        checkout.check_not_blocked()
        expect(page).to_have_url(CheckoutPage.URL_PATTERN)
        expect(checkout.delivery_section).to_be_visible()
        if checkout.items_amount.count():
            assert checkout.items_total() >= price * quantity - 0.01, "Order summary items total is below the cart value"
