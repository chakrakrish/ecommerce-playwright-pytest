"""/checkout – address details and order review.

This is the last screen the suite is allowed to reach. The page object deliberately
has NO method that clicks 'Place Order'; conftest.py also blocks the payment URLs.
"""
from __future__ import annotations

from dataclasses import dataclass

from pages.base_page import BasePage
from utils.helpers import parse_price


@dataclass
class DeliveryAddress:
    full_name: str
    address_lines: list[str]
    city_state_zip: str
    country: str
    phone: str


class CheckoutPage(BasePage):
    PATH = "/checkout"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.address_details_heading = page.locator("h2.heading", has_text="Address Details")
        self.review_order_heading = page.locator("h2.heading", has_text="Review Your Order")
        delivery = page.locator("#address_delivery")
        self.delivery_name = delivery.locator(".address_firstname")
        self.delivery_lines = delivery.locator(".address_address1")
        self.delivery_city = delivery.locator(".address_city")
        self.delivery_country = delivery.locator(".address_country_name")
        self.delivery_phone = delivery.locator(".address_phone")
        self.order_rows = page.locator("#cart_info tbody tr[id^='product-']")
        self.order_total = page.locator("#cart_info tr", has_text="Total Amount").locator(".cart_total_price")
        self.place_order = page.locator("a[href='/payment']")  # visibility check only – never clicked

    def delivery_address(self) -> DeliveryAddress:
        return DeliveryAddress(
            full_name=self.text_of(self.delivery_name, "Delivery name"),
            address_lines=[t.strip() for t in self.delivery_lines.all_inner_texts()],
            city_state_zip=self.text_of(self.delivery_city, "Delivery city/state/zip"),
            country=self.text_of(self.delivery_country, "Delivery country"),
            phone=self.text_of(self.delivery_phone, "Delivery phone"),
        )

    def order_product_names(self) -> list[str]:
        return [t.strip() for t in self.order_rows.locator(".cart_description h4 a").all_inner_texts()]

    def total_amount(self) -> int:
        return parse_price(self.text_of(self.order_total, "Order total"))
