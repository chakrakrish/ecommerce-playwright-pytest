"""Reusable Amazon business flows."""
from __future__ import annotations

from dataclasses import dataclass

import allure
from playwright.sync_api import Page

from amazon.pages.header import AmazonHeader
from amazon.pages.shopping_pages import CartPage, ProductPage, SearchResultsPage


@dataclass
class ChosenProduct:
    asin: str
    title: str
    price: float


@allure.step("Amazon: search, open a product and add it to the cart")
def add_product_to_cart(page: Page, search_term: str, title_keyword: str, tracker) -> ChosenProduct:
    """`tracker` (the cart_cleanup fixture) is told the ASIN BEFORE anything is added, so cleanup always covers it."""
    header = AmazonHeader(page)
    header.open("/")
    header.search(search_term)
    asin = SearchResultsPage(page).open_result(title_keyword)
    tracker.track(asin)
    product = ProductPage(page)
    product.ensure_purchasable()
    chosen = ChosenProduct(asin=asin, title=product.product_title(), price=product.product_price())
    product.add_to_cart()
    CartPage(page).open()
    return chosen
