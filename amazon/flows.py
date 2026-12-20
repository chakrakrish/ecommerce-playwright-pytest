"""Reusable Amazon business flows."""
from __future__ import annotations

from dataclasses import dataclass

import allure
from playwright.sync_api import Page, expect
from playwright.sync_api import TimeoutError as PlaywrightTimeoutError

from amazon.pages.base import ProductUnavailableError
from amazon.pages.header import AmazonHeader
from amazon.pages.shopping_pages import CartPage, ProductPage, SearchResultsPage
from utils.logger import get_logger

log = get_logger("amazon.flows")


@dataclass
class ChosenProduct:
    asin: str
    title: str
    price: float
    title_keyword: str


@allure.step("Amazon: choose the first currently buyable product from the candidates")
def select_buyable_product(page: Page, candidates: list[dict], tracker) -> ChosenProduct:
    """Tries the candidates in order and stops on the first product that has an Add to Cart button right now
    (not "Currently unavailable", not "See All Buying Options" only) and is not already in the account's cart.
    The chosen ASIN is registered with `tracker` (the cart_cleanup fixture) BEFORE anything is added, so cleanup
    always covers it. Raises ProductUnavailableError, listing every candidate and why it was rejected, if none fit."""
    rejected: list[str] = []
    for candidate in candidates:
        term, keyword = candidate["search_term"], candidate["title_keyword"]
        header = AmazonHeader(page)
        header.open("/")
        header.search(term)
        results = SearchResultsPage(page)
        card = results.first_result_with(keyword)
        try:
            card.wait_for(state="visible", timeout=10_000)
        except PlaywrightTimeoutError:
            rejected.append(f"'{term}': no organic result matching /{keyword}/")
            continue
        asin = results.open_result(keyword)
        product = ProductPage(page)
        if asin in tracker.preexisting:
            rejected.append(f"'{term}' ({asin}): already in the account's cart – not touched")
            continue
        if not product.is_purchasable():
            rejected.append(f"'{term}' ({asin}): no Add to Cart (unavailable or buying options only)")
            continue
        chosen = ChosenProduct(asin=asin, title=product.product_title(), price=product.product_price(),
                               title_keyword=keyword)
        tracker.track(asin)
        with allure.step(f"Chosen product: {chosen.title} ({asin})"):
            allure.attach(f"{chosen.title}\nASIN: {asin}\nPrice: {chosen.price}", name="Chosen product",
                          attachment_type=allure.attachment_type.TEXT)
        log.info("Chosen product: %s (%s)", chosen.title, asin)
        return chosen
    raise ProductUnavailableError(
        "No buyable product among the candidates – live inventory/cart state, environment issue, not a product "
        "defect:\n  - " + "\n  - ".join(rejected)
    )


@allure.step("Amazon: choose a buyable product and add it to the cart")
def add_product_to_cart(page: Page, candidates: list[dict], tracker) -> ChosenProduct:
    chosen = select_buyable_product(page, candidates, tracker)
    ProductPage(page).add_to_cart()
    cart = CartPage(page).open()
    expect(cart.has_item(chosen.asin)).to_have_count(1)  # the cart really holds the chosen product
    return chosen
