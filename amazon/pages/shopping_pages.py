"""Search results, product, cart and checkout pages."""
from __future__ import annotations

import re

from playwright.sync_api import TimeoutError as PlaywrightTimeoutError
from playwright.sync_api import expect

from amazon.pages.base import AmazonPage, ReauthenticationRequiredError, parse_inr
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
        # Two Amazon layouts: a side sheet saying "Added to cart" (header count only updates on the next page load),
        # or the header count growing (optionally after the protection-plan dialog below).
        self.added_sheet = page.locator(".attach-base-atc-success").filter(has_text=re.compile(r"Added to cart", re.I))
        # Optional upsell dialog ("Add to your order": extended warranty). Always declined.
        self.upsell_dialog = page.get_by_role("dialog", name="Add to your order")
        self.upsell_decline = self.upsell_dialog.get_by_role("button", name="No thanks")
        # Never clicked: '#buy-now-button' (1-click purchase) – also blocked by the order guard.

    def is_purchasable(self) -> bool:
        """True when the product page offers Add to Cart. "Currently unavailable" and "See All Buying Options"
        pages have no such button, so they are not purchasable."""
        expect(self.title).to_be_visible()
        try:
            self.add_to_cart_button.wait_for(state="visible", timeout=8000)
            return True
        except PlaywrightTimeoutError:
            return False

    def product_title(self) -> str:
        return self.title.inner_text().strip()

    def product_price(self) -> float:
        return parse_inr(self.price.text_content())

    def _cart_count(self) -> int:
        return int(re.sub(r"\D", "", self.cart_count.inner_text()) or 0)

    def add_to_cart(self) -> None:
        """Adds one unit and proves it: Amazon's "Added to cart" side sheet, or the header cart count growing by one."""
        before = self._cart_count()
        self.click(self.add_to_cart_button, "Add to Cart")
        # Wait for whichever layout appears; a protection-plan dialog is declined (never accepted).
        grown = self.cart_count.filter(has_text=re.compile(rf"^\s*{before + 1}\s*$"))
        expect(self.added_sheet.or_(grown).or_(self.upsell_decline).first).to_be_visible()
        if self.upsell_decline.is_visible():
            self.click(self.upsell_decline, "No thanks (decline protection plan)")
            expect(self.upsell_dialog).to_be_hidden()
        expect(self.added_sheet.or_(grown).first).to_be_visible()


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

    def confirm_removed(self, asin: str, attempts: int = 4) -> None:
        """Amazon hides a deleted row at once, but the removal is a background request that leaving the page can
        cancel. Prove it from a fresh load of the cart; if the item is still there, delete it again (it is the test
        product). The cart page never goes network-idle for long, so the idle wait is short and its timeout is fine."""
        for attempt in range(attempts):
            try:
                self.page.wait_for_load_state("networkidle", timeout=5000)
            except PlaywrightTimeoutError:
                pass
            self.open()
            if asin not in self.asins_in_cart():
                return
            if attempt < attempts - 1:
                self.delete(asin)
                expect(self.has_item(asin)).to_have_count(0)
        raise PageActionError(f"[CartPage] {asin} is still in the cart after deleting it {attempts} times")

    def remove_if_present(self, asin: str) -> None:
        """Cleanup that touches only the given (test) product, and confirms the removal really happened."""
        self.open()
        if self.has_item(asin).count():
            self.delete(asin)
            expect(self.has_item(asin)).to_have_count(0)
            self.confirm_removed(asin)

    def proceed(self) -> None:
        self.click(self.proceed_to_buy, "Proceed to Buy")

    def proceed_to_checkout(self) -> None:
        """Proceed to Buy for a signed-in user. If Amazon sends the user back to sign-in (password required again
        before checkout), fail with an explicit, actionable error instead of a URL mismatch."""
        self.proceed()
        self.page.wait_for_url(re.compile(r"/(gp/buy|checkout|ap/signin)"))
        if "/ap/signin" in self.page.url:
            raise ReauthenticationRequiredError(
                "Amazon asks for the password again before checkout (saved session too old for this step). "
                "Run `python -m amazon.auth_setup`, sign in, and re-run the suite promptly. "
                "Environment/session issue, not a product defect."
            )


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
