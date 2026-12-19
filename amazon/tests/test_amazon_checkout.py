"""Amazon.in – checkout (stops before payment; the order guard blocks any order request)."""
import re

import allure
import pytest
from playwright.sync_api import expect

from amazon import flows
from amazon.config import amazon_data
from amazon.pages.auth_pages import SignInPage
from amazon.pages.shopping_pages import CartPage, CheckoutPage

PRODUCT = amazon_data()["product"]


class _NoTracking:
    """A guest cart belongs to a throw-away session: nothing to clean up or protect."""

    def track(self, asin: str) -> None:
        pass


@allure.feature("Amazon – Checkout")
@pytest.mark.negative
def test_amazon_guest_proceed_to_buy_requires_sign_in(guest_page):
    """A guest who proceeds to buy is sent to sign-in instead of checkout."""
    flows.add_product_to_cart(guest_page, PRODUCT["search_term"], PRODUCT["title_keyword"], _NoTracking())
    CartPage(guest_page).proceed()

    expect(guest_page).to_have_url(re.compile(r"/ap/signin"))
    expect(SignInPage(guest_page).email).to_be_visible()


@allure.feature("Amazon – Checkout")
@pytest.mark.edge
@pytest.mark.regression
def test_amazon_back_and_forward_from_checkout_keep_the_cart(signed_in_page, cart_cleanup):
    """Going back from checkout keeps the product in the cart; going forward returns to checkout."""
    chosen = flows.add_product_to_cart(signed_in_page, PRODUCT["search_term"], PRODUCT["title_keyword"], cart_cleanup)
    CartPage(signed_in_page).proceed()
    expect(signed_in_page).to_have_url(CheckoutPage.URL_PATTERN)

    signed_in_page.go_back()
    expect(CartPage(signed_in_page).has_item(chosen.asin)).to_have_count(1)

    signed_in_page.go_forward()
    expect(signed_in_page).to_have_url(CheckoutPage.URL_PATTERN)
