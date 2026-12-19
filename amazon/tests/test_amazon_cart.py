"""Amazon.in – cart (signed in). Tests only touch the product they add."""
import allure
import pytest
from playwright.sync_api import expect

from amazon import flows
from amazon.config import amazon_data
from amazon.pages.shopping_pages import CartPage

PRODUCT = amazon_data()["product"]


@allure.feature("Amazon – Cart")
@pytest.mark.regression
def test_amazon_increasing_quantity_updates_the_cart(signed_in_page, cart_cleanup):
    """Changing quantity from 1 to 2 updates the item quantity and keeps the item price."""
    chosen = flows.add_product_to_cart(signed_in_page, PRODUCT["search_term"], PRODUCT["title_keyword"])
    cart_cleanup.append(chosen.asin)
    cart = CartPage(signed_in_page)
    expect(cart.has_item(chosen.asin)).to_have_count(1)
    start_qty = cart.item_quantity(chosen.asin)

    cart.increase_quantity(chosen.asin, start_qty + 1)

    assert cart.item_quantity(chosen.asin) == start_qty + 1
    assert cart.item_price(chosen.asin) == pytest.approx(chosen.price), "Cart price differs from the product page"


@allure.feature("Amazon – Cart")
@pytest.mark.regression
def test_amazon_remove_product_from_cart(signed_in_page, cart_cleanup):
    """Deleting the test product removes it from the active cart."""
    chosen = flows.add_product_to_cart(signed_in_page, PRODUCT["search_term"], PRODUCT["title_keyword"])
    cart_cleanup.append(chosen.asin)
    cart = CartPage(signed_in_page)
    expect(cart.has_item(chosen.asin)).to_have_count(1)

    cart.delete(chosen.asin)

    expect(cart.has_item(chosen.asin)).to_have_count(0)


@allure.feature("Amazon – Cart")
@pytest.mark.edge
@pytest.mark.regression
def test_amazon_cart_persists_in_a_new_session(signed_in_page, cart_cleanup, browser, browser_context_args):
    """A product added in one browser session is still in the cart in a new session of the same account."""
    chosen = flows.add_product_to_cart(signed_in_page, PRODUCT["search_term"], PRODUCT["title_keyword"])
    cart_cleanup.append(chosen.asin)

    second = browser.new_context(**browser_context_args)  # new browser session, same saved login
    try:
        page2 = second.new_page()
        CartPage(page2).open()
        expect(CartPage(page2).has_item(chosen.asin)).to_have_count(1)
    finally:
        second.close()
