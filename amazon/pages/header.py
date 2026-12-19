"""Amazon navigation bar (search, account greeting, cart count)."""
from amazon.pages.base import AmazonPage


class AmazonHeader(AmazonPage):
    def __init__(self, page):
        super().__init__(page)
        self.search_box = page.locator("#twotabsearchtextbox")
        self.search_button = page.locator("#nav-search-submit-button")
        self.account_greeting = page.locator("#nav-link-accountList-nav-line-1")
        self.account_link = page.locator("#nav-link-accountList")
        self.cart_count = page.locator("#nav-cart-count")

    def search(self, term: str) -> None:
        self.fill(self.search_box, term, "Search box")
        self.click(self.search_button, "Search")

    def greeting(self) -> str:
        return self.account_greeting.inner_text().strip()

    def is_signed_in(self) -> bool:
        text = self.greeting().lower()
        return text.startswith("hello") and "sign in" not in text

    def go_to_sign_in(self) -> None:
        self.click(self.account_link, "Account & Lists (sign in)")
