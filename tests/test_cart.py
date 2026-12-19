"""Cart behaviour: quantity and totals, removal, persistence across sessions."""
import allure
import pytest
from playwright.sync_api import expect

from components.header import Header
from flows import user_flows
from pages.cart_page import CartPage
from utils.data_factory import product_data

DATA = product_data()


@allure.feature("Cart")
@pytest.mark.cart
@pytest.mark.regression
def test_cart_total_matches_price_times_quantity(page, base_url):
    """Cart line total equals unit price times quantity."""
    item = DATA["quantity_product"]
    added = user_flows.add_product_to_cart(page, base_url, item["search_term"], item["name"], item["quantity"])

    line = CartPage(page, base_url).line(item["name"])
    assert line.quantity == item["quantity"]
    assert line.unit_price == added.unit_price
    assert line.total == added.unit_price * item["quantity"]


@allure.feature("Cart")
@pytest.mark.cart
@pytest.mark.regression
def test_removing_the_only_item_empties_the_cart(page, base_url):
    """Removing the only item empties the cart."""
    item = DATA["primary_product"]
    user_flows.add_product_to_cart(page, base_url, item["search_term"], item["name"])

    cart = CartPage(page, base_url)
    cart.remove(item["name"])
    expect(cart.row_for(item["name"])).to_have_count(0)
    expect(cart.empty_cart).to_be_visible()


@allure.feature("Cart")
@pytest.mark.cart
@pytest.mark.edge
@pytest.mark.regression
def test_cart_is_kept_after_logout_and_login(page, base_url, registered_user):
    """Cart is kept after logging out and back in."""
    item = DATA["primary_product"]
    user_flows.log_in(page, base_url, registered_user)
    user_flows.add_product_to_cart(page, base_url, item["search_term"], item["name"], item["quantity"])

    Header(page, base_url).logout()
    user_flows.log_in(page, base_url, registered_user)

    cart = CartPage(page, base_url).open()
    expect(cart.row_for(item["name"])).to_have_count(1)
    assert cart.line(item["name"]).quantity == item["quantity"]


@allure.feature("Cart")
@pytest.mark.cart
@pytest.mark.regression
def test_adding_the_same_product_again_increases_quantity_and_total(page, base_url):
    """Adding the same product again increases quantity and total.

    The site has no quantity box in the cart, so quantity is modified by adding the same product again.
    """
    item = DATA["quantity_product"]
    first = user_flows.add_product_to_cart(page, base_url, item["search_term"], item["name"], 1)
    cart = CartPage(page, base_url)
    assert cart.line(item["name"]).quantity == 1

    user_flows.add_product_to_cart(page, base_url, item["search_term"], item["name"], 2)

    expect(cart.row_for(item["name"])).to_have_count(1)
    line = cart.line(item["name"])
    assert line.quantity == 3, f"Expected quantity 3, got {line.quantity}"
    assert line.total == first.unit_price * 3
