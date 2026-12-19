"""/product_details/<id> – product information and Add to cart."""
from pages.base_page import BasePage
from utils.helpers import parse_price


class ProductDetailsPage(BasePage):
    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        info = page.locator(".product-information")
        self.name = info.locator("h2")
        self.price = info.locator("span:has(#quantity) > span")  # the price sits next to the quantity input
        self.quantity = page.locator("#quantity")
        self.add_to_cart_button = info.locator("button.cart")
        self.added_modal = page.locator("#cartModal")
        self.view_cart_link = self.added_modal.locator("a[href='/view_cart']")

    def product_name(self) -> str:
        return self.text_of(self.name, "Product name")

    def product_price(self) -> int:
        return parse_price(self.text_of(self.price, "Product price"))

    def add_to_cart(self, quantity: int = 1) -> None:
        self.ensure_scripts_ready()
        self.fill(self.quantity, str(quantity), "Quantity")
        self.click_and_expect_response(self.add_to_cart_button, "Add to cart", "/add_to_cart/")
        self.wait_until_visible(self.added_modal, "Added-to-cart dialog")

    def view_cart(self) -> None:
        self.submit(self.view_cart_link, "View Cart (modal)", retry_get=True)  # a plain link (GET /view_cart)
