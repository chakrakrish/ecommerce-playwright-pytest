"""Minimum happy flow from the brief:
sign-up -> login -> search -> select -> add to cart -> cart validation -> checkout (no payment)."""
import allure
import pytest
from playwright.sync_api import expect

from components.header import Header
from flows import user_flows
from pages.cart_page import CartPage
from pages.checkout_page import CheckoutPage
from pages.product_details_page import ProductDetailsPage
from pages.products_page import ProductsPage
from utils.data_factory import product_data


@allure.feature("End-to-end purchase journey")
@pytest.mark.smoke
@pytest.mark.regression
@pytest.mark.checkout
def test_new_user_can_sign_up_buy_and_reach_checkout(page, base_url, new_user):
    """Happy flow: sign up, log in, search, add to cart and reach checkout (no payment)."""
    # The journey is spelled out step by step (instead of reusing flows.add_product_to_cart) so each stage
    # appears as its own Allure step and is asserted where it happens.
    product = product_data()["primary_product"]
    header = Header(page, base_url)

    with allure.step("1. New user sign-up"):
        user_flows.sign_up(page, base_url, new_user)
        expect(header.logged_in_as).to_contain_text(new_user.name)

    with allure.step("2. Log out and log in with the new account"):
        header.logout()
        user_flows.log_in(page, base_url, new_user)
        expect(header.logged_in_as).to_contain_text(new_user.name)

    with allure.step("3. Search for the product"):
        products = ProductsPage(page, base_url).open()
        products.search(product["search_term"])
        expect(products.searched_heading).to_be_visible()
        assert product["name"] in products.result_names(), \
            f"'{product['name']}' not in search results {products.result_names()}"

    with allure.step("4. Select the product"):
        products.open_product(product["name"])
        details = ProductDetailsPage(page, base_url)
        expect(details.name).to_have_text(product["name"])
        unit_price = details.product_price()

    with allure.step("5. Add to cart"):
        details.add_to_cart(product["quantity"])
        expect(details.added_modal).to_contain_text("added to cart")
        details.view_cart()

    with allure.step("6. Validate the cart"):
        cart = CartPage(page, base_url)
        expect(cart.rows).to_have_count(1)
        line = cart.line(product["name"])
        assert line.unit_price == unit_price, "Cart price differs from the product page"
        assert line.quantity == product["quantity"], "Cart quantity differs from what was added"
        assert line.total == unit_price * product["quantity"], "Cart line total is not price x quantity"

    with allure.step("7. Proceed to checkout and verify the order (payment is NOT done)"):
        cart.checkout()
        checkout = CheckoutPage(page, base_url)
        expect(checkout.review_order_heading).to_be_visible()
        address = checkout.delivery_address()
        assert new_user.name in address.full_name, "Delivery name is not the signed-up user"
        assert new_user.address1 in address.address_lines, "Delivery street differs from sign-up data"
        assert new_user.city in address.city_state_zip and new_user.zipcode in address.city_state_zip
        assert address.country == new_user.country
        assert checkout.order_product_names() == [product["name"]]
        assert checkout.total_amount() == unit_price * product["quantity"], "Order total is wrong"
        expect(checkout.place_order).to_be_visible()  # reached the last screen before payment; not clicked
