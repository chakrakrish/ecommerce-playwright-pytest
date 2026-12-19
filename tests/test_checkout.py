"""Checkout screen: blocked for guests, stable under browser back/forward."""
import allure
import pytest
from playwright.sync_api import expect

from flows import user_flows
from pages.cart_page import CartPage
from pages.checkout_page import CheckoutPage
from utils.data_factory import product_data

ITEM = product_data()["primary_product"]


@allure.feature("Checkout")
@pytest.mark.checkout
@pytest.mark.negative
@pytest.mark.regression
def test_guest_cannot_checkout_without_logging_in(page, base_url):
    """Guest cannot check out without logging in."""
    user_flows.add_product_to_cart(page, base_url, ITEM["search_term"], ITEM["name"])

    cart = CartPage(page, base_url)
    cart.checkout()
    expect(cart.checkout_modal).to_be_visible()
    expect(cart.checkout_modal).to_contain_text("Register / Login account to proceed on checkout.")
    expect(page).to_have_url(f"{base_url}/view_cart")  # not taken to the checkout screen


@allure.feature("Checkout")
@pytest.mark.checkout
@pytest.mark.edge
@pytest.mark.regression
def test_back_and_forward_from_checkout_keep_the_order(page, base_url, registered_user):
    """Browser back and forward from checkout keep the order intact."""
    user_flows.log_in(page, base_url, registered_user)
    added = user_flows.add_product_to_cart(page, base_url, ITEM["search_term"], ITEM["name"], ITEM["quantity"])
    CartPage(page, base_url).checkout()
    checkout = CheckoutPage(page, base_url)
    expect(checkout.review_order_heading).to_be_visible()

    page.go_back()
    expect(page).to_have_url(f"{base_url}/view_cart")
    expect(CartPage(page, base_url).row_for(ITEM["name"])).to_have_count(1)

    page.go_forward()
    expect(checkout.review_order_heading).to_be_visible()
    assert checkout.order_product_names() == [ITEM["name"]]
    assert checkout.total_amount() == added.unit_price * ITEM["quantity"]
