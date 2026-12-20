"""Search results, product, cart and checkout pages."""
from __future__ import annotations

import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect

from amazon.pages.base import AmazonPage, ProductUnavailableError, parse_inr
from utils.exceptions import PageActionError


class SearchResultsPage(AmazonPage):
    def __init__(self, page):
        super().__init__(page)
        self.results = page.locator("div[data-component-type='s-search-result'][data-asin]:not([data-asin=''])")
        self.no_results = page.get_by_text(re.compile(r"No results for", re.I)).first

    def result_titles(self, limit: int = 10) -> list[str]:
        """One string per result card (brand label + product title: Amazon renders them as separate headings)."""
        expect(self.results.nth(limit - 1)).to_be_attached()  # the grid renders progressively: wait for the first `limit` cards
        cards = self.results.all()[:limit]
        return [" ".join(t.strip() for t in card.locator("h2").all_inner_texts()) for card in cards]

    def first_result_with(self, keyword: str):
        """First organic (non-sponsored) result whose title contains the keyword."""
        organic = self.results.filter(has_not=self.page.get_by_text("Sponsored", exact=True))
        return organic.filter(has=self.page.locator("h2", has_text=re.compile(keyword, re.I))).first

    def open_result(self, keyword: str) -> str:
        """Opens the product in the same tab (results may open new tabs) and returns its ASIN."""
        card = self.first_result_with(keyword)
        asin = card.get_attribute("data-asin")
        href = card.locator("a[href*='/dp/']").first.get_attribute("href")
        self.open(href if href.startswith("/") else re.sub(r"^https?://[^/]+", "", href))
        return asin


class ProductPage(AmazonPage):
    def __init__(self, page):
        super().__init__(page)
        self.title = page.locator("span#productTitle")
        self.price = page.locator(
            "#corePriceDisplay_desktop_feature_div .priceToPay .a-offscreen, "
            "#corePrice_feature_div .a-price .a-offscreen, #corePrice_desktop .a-offscreen"
        ).first
        self.add_to_cart_button = page.locator("#add-to-cart-button")
        self.cart_count = page.locator("#nav-cart-count")
        self.unavailable = page.get_by_text(re.compile(r"Currently unavailable", re.I))
        # Optional upsell dialog ("Add to your order": extended warranty). Always declined.
        self.upsell_dialog = page.get_by_role("dialog", name="Add to your order")
        self.upsell_decline = self.upsell_dialog.get_by_role("button", name="No thanks")
        # Never clicked: '#buy-now-button' (1-click purchase) – also blocked by the order guard.

    def ensure_purchasable(self) -> None:
        """Fail clearly (instead of timing out on the price) when Amazon shows the product as unavailable."""
        expect(self.title).to_be_visible()
        if self.add_to_cart_button.count() == 0 and self.unavailable.count():
            raise ProductUnavailableError(
                f"'{self.product_title()[:60]}' is currently unavailable on amazon.in (no Add to Cart). "
                "Live inventory changed – environment issue, not a product defect."
            )

    def product_title(self) -> str:
        return self.title.inner_text().strip()

    def product_price(self) -> float:
        return parse_inr(self.price.text_content())

    def _cart_count(self) -> int:
        return int(re.sub(r"\D", "", self.cart_count.inner_text()) or 0)

    def add_to_cart(self) -> None:
        """Adds one unit and proves it: the header cart count must grow by one."""
        before = self._cart_count()
        self.click(self.add_to_cart_button, "Add to Cart")
        # Amazon sometimes offers a protection plan first: decline it (never accept), then check the cart count.
        try:
            self.upsell_decline.wait_for(state="visible", timeout=8000)
        except PlaywrightTimeoutError:
            pass  # no offer this time
        if self.upsell_decline.is_visible():
            self.click(self.upsell_decline, "No thanks (decline protection plan)")
            expect(self.upsell_dialog).to_be_hidden()
        expect(self.cart_count).to_have_text(str(before + 1))


class CartPage(AmazonPage):
    PATH = "/gp/cart/view.html"
    ROWS = "#sc-active-cart div.sc-list-item[data-asin]:not([data-asin=''])"

    def __init__(self, page):
        super().__init__(page)
        self.proceed_to_buy = page.locator("input[name='proceedToRetailCheckout']")

    def _row(self, asin: str):
        return self.page.locator(f"#sc-active-cart div.sc-list-item[data-asin='{asin}']").first

    def asins_in_cart(self) -> set[str]:
        """ASINs currently in the active cart (rows Amazon keeps after 'Delete' are not counted)."""
        rows = self.page.locator(self.ROWS).filter(has_not=self.page.locator(".sc-list-item-removed-msg:visible"))
        return {a for a in (rows.nth(i).get_attribute("data-asin") for i in range(rows.count())) if a}

    def item_quantity(self, asin: str) -> int:
        return int(self._row(asin).get_attribute("data-quantity"))

    def item_price(self, asin: str) -> float:
        return float(self._row(asin).get_attribute("data-price"))

    def has_item(self, asin: str):
        """The item's row, unless Amazon is showing its 'was removed from Shopping Cart' placeholder for it."""
        return self.page.locator(f"#sc-active-cart div.sc-list-item[data-asin='{asin}']").filter(
            has_not=self.page.locator(".sc-list-item-removed-msg:visible"))

    def increase_quantity(self, asin: str, to: int) -> None:
        """Presses the '+' stepper until the quantity is `to` (each press waits for Amazon to confirm)."""
        row = self._row(asin)
        stepper = row.locator("[data-a-selector='increment'], button[aria-label*='Increase quantity']").first
        with self._step(f"Set quantity of {asin} to {to}"):
            while self.item_quantity(asin) < to:
                current = self.item_quantity(asin)
                stepper.click()
                expect(row).not_to_have_attribute("data-quantity", str(current))
            expect(row).to_have_attribute("data-quantity", str(to))

    def delete(self, asin: str) -> None:
        row = self._row(asin)
        self.click(row.locator("input[value='Delete'], [data-action='delete'] input, button[aria-label^='Delete']").first,
                   f"Delete {asin}")

    def confirm_removed(self, asin: str, attempts: int = 5) -> None:
        """Amazon hides a deleted row at once, but the removal is a background request that closing or leaving the
        page can cancel. Prove it from a fresh load of the cart (no sleeps: wait for the network to settle, reload)."""
        for _ in range(attempts):
            self.page.wait_for_load_state("networkidle")
            self.open()
            if asin not in self.asins_in_cart():
                return
        raise PageActionError(f"[CartPage] {asin} is still in the cart after deleting it")

    def remove_if_present(self, asin: str) -> None:
        """Cleanup that touches only the given (test) product, and confirms the removal really happened."""
        self.open()
        if self.has_item(asin).count():
            self.delete(asin)
            expect(self.has_item(asin)).to_have_count(0)
            self.confirm_removed(asin)

    def proceed(self) -> None:
        self.click(self.proceed_to_buy, "Proceed to Buy")


class CheckoutPage(AmazonPage):
    """Checkout is the last screen. This class has no action that places an order."""

    URL_PATTERN = re.compile(r"/(gp/buy|checkout)/")

    def __init__(self, page):
        super().__init__(page)
        # First *visible* match: the page also holds hidden headings such as "Select a delivery address".
        self.delivery_section = page.get_by_text(re.compile(r"(Delivering to|Delivery address)", re.I)).locator("visible=true").first
        self.order_total_value = page.get_by_text("Order Total:", exact=False).locator("visible=true").first.locator(
            "xpath=following::*[contains(normalize-space(.), '₹')][1]")

    def order_total(self) -> float:
        """'Order Total' of the order summary (the 'Items:' row shows '--' until a payment method is chosen)."""
        return parse_inr(self.order_total_value.inner_text())
