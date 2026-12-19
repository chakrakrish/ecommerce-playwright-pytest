"""Search results, product, cart and checkout pages."""
from __future__ import annotations

import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect

from amazon.pages.base import AmazonPage, parse_inr


class SearchResultsPage(AmazonPage):
    def __init__(self, page):
        super().__init__(page)
        self.results = page.locator("div[data-component-type='s-search-result'][data-asin]:not([data-asin=''])")
        self.no_results = page.get_by_text(re.compile(r"No results for", re.I)).first

    def result_titles(self, limit: int = 10) -> list[str]:
        return [t.strip() for t in self.results.locator("h2").all_inner_texts()[:limit]]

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
        self.added_confirmation = page.get_by_text(re.compile(r"Added to (Cart|cart)")).first
        # Optional upsell dialog ("Add to your order": extended warranty). Always declined.
        self.upsell_dialog = page.get_by_role("dialog", name="Add to your order")
        self.upsell_decline = self.upsell_dialog.get_by_role("button", name="No thanks")
        # Never clicked: '#buy-now-button' (1-click purchase) – also blocked by the order guard.

    def product_title(self) -> str:
        return self.title.inner_text().strip()

    def product_price(self) -> float:
        return parse_inr(self.price.text_content())

    def add_to_cart(self) -> None:
        self.click(self.add_to_cart_button, "Add to Cart")
        # Amazon either confirms directly or first offers protection: wait for whichever appears, decline the offer.
        try:
            self.upsell_decline.wait_for(state="visible", timeout=8000)
        except PlaywrightTimeoutError:
            pass  # no offer this time
        if self.upsell_decline.is_visible():
            self.click(self.upsell_decline, "No thanks (decline protection plan)")
            expect(self.upsell_dialog).to_be_hidden()
        expect(self.added_confirmation).to_be_attached()


class CartPage(AmazonPage):
    PATH = "/gp/cart/view.html"

    def __init__(self, page):
        super().__init__(page)
        self.active_items = page.locator("#sc-active-cart div.sc-list-item[data-asin]")
        self.subtotal = page.locator("#sc-subtotal-amount-activecart .sc-price, #sc-subtotal-amount-buybox .sc-price").first
        self.proceed_to_buy = page.locator("input[name='proceedToRetailCheckout']")

    def item_quantity(self, asin: str) -> int:
        return int(self.page.locator(f"#sc-active-cart div.sc-list-item[data-asin='{asin}']").first.get_attribute("data-quantity"))

    def item_price(self, asin: str) -> float:
        return float(self.page.locator(f"#sc-active-cart div.sc-list-item[data-asin='{asin}']").first.get_attribute("data-price"))

    def subtotal_amount(self) -> float:
        return parse_inr(self.subtotal.inner_text())

    def has_item(self, asin: str):
        """The item's row, unless Amazon is showing its 'was removed from Shopping Cart' placeholder for it."""
        return self.page.locator(f"#sc-active-cart div.sc-list-item[data-asin='{asin}']").filter(
            has_not=self.page.locator(".sc-list-item-removed-msg:visible"))

    def increase_quantity(self, asin: str, to: int) -> None:
        """Supports both cart layouts: the '+' stepper and the quantity dropdown."""
        row = self.page.locator(f"#sc-active-cart div.sc-list-item[data-asin='{asin}']").first
        stepper = row.locator("[data-a-selector='increment'], button[aria-label*='Increase quantity']").first
        with self._step(f"Set quantity of {asin} to {to}"):
            if stepper.count():
                while self.item_quantity(asin) < to:
                    current = self.item_quantity(asin)
                    stepper.click()
                    expect(row).not_to_have_attribute("data-quantity", str(current))
            else:
                row.locator(".a-dropdown-prompt, span[data-action='a-dropdown-button']").first.click()
                self.page.locator(f"a#quantity_{to}, li a:text-is('{to}')").first.click()
            expect(row).to_have_attribute("data-quantity", str(to))

    def delete(self, asin: str) -> None:
        row = self.page.locator(f"#sc-active-cart div.sc-list-item[data-asin='{asin}']").first
        self.click(row.locator("input[value='Delete'], [data-action='delete'] input, button[aria-label^='Delete']").first,
                   f"Delete {asin}")

    def remove_if_present(self, asin: str) -> None:
        """Best-effort cleanup that touches only the test product."""
        self.open()
        if self.has_item(asin).count():
            self.delete(asin)
            expect(self.has_item(asin)).to_have_count(0)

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
