"""/products – product list and search."""
from playwright.sync_api import Locator

from pages.base_page import BasePage
from utils.helpers import exact


class ProductsPage(BasePage):
    PATH = "/products"

    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.search_input = page.locator("#search_product")
        self.search_button = page.locator("#submit_search")
        self.searched_heading = page.locator("h2.title", has_text="Searched Products")
        self.product_cards = page.locator(".features_items .product-image-wrapper")
        self.product_names = page.locator(".features_items .productinfo p")

    def search(self, term: str) -> None:
        self.fill(self.search_input, term, "Search box")
        self.submit(self.search_button, "Search", retry_get=True)  # GET /products?search=… is safe to retry

    def result_names(self) -> list[str]:
        return [name.strip() for name in self.product_names.all_inner_texts()]

    def card_for(self, product_name: str) -> Locator:
        return self.product_cards.filter(
            has=self.page.locator(".productinfo p", has_text=exact(product_name))
        ).first

    def open_product(self, product_name: str) -> None:
        self.submit(
            self.card_for(product_name).locator(".choose a"), f"View Product: {product_name}", retry_get=True
        )  # a plain link (GET)
