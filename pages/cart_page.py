"""/view_cart – cart contents and Proceed To Checkout."""
from __future__ import annotations

from dataclasses import dataclass

from playwright.sync_api import Locator

from pages.base_page import BasePage
from utils.helpers import exact, parse_price


@dataclass
class CartLine:
    name: str
    unit_price: int
    quantity: int
    total: int


class CartPage(BasePage):
    PATH = "/view_cart"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.rows = page.locator("#cart_info_table tbody tr")
        self.empty_cart = page.locator("#empty_cart")
        self.proceed_to_checkout = page.locator(".check_out", has_text="Proceed To Checkout")
        self.checkout_modal = page.locator("#checkoutModal")
        self.modal_register_login = self.checkout_modal.locator("a[href='/login']")

    def row_for(self, product_name: str) -> Locator:
        return self.rows.filter(has=self.page.locator(".cart_description h4 a", has_text=exact(product_name)))

    def line(self, product_name: str) -> CartLine:
        row = self.row_for(product_name)
        return CartLine(
            name=self.text_of(row.locator(".cart_description h4 a"), "Cart item name"),
            unit_price=parse_price(self.text_of(row.locator(".cart_price p"), "Cart unit price")),
            quantity=int(self.text_of(row.locator(".cart_quantity button"), "Cart quantity")),
            total=parse_price(self.text_of(row.locator(".cart_total_price"), "Cart line total")),
        )

    def remove(self, product_name: str) -> None:
        self.ensure_scripts_ready()
        self.click_and_expect_response(
            self.row_for(product_name).locator(".cart_quantity_delete"), f"Remove {product_name}", "/delete_cart/"
        )

    def checkout(self) -> None:
        self.ensure_scripts_ready()
        # A GET link for logged-in users; for guests it only opens a modal (no navigation), which is fine.
        self.submit(self.proceed_to_checkout, "Proceed To Checkout", retry_get=True)
