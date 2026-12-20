"""Amazon.in – product search."""
import re

import allure
import pytest
from playwright.sync_api import expect

from amazon.config import amazon_data
from amazon.pages.header import AmazonHeader
from amazon.pages.shopping_pages import SearchResultsPage

DATA = amazon_data()


@allure.feature("Amazon – Search")
@pytest.mark.regression
def test_amazon_search_returns_relevant_results(guest_page):
    """Searching a product name returns results whose titles match the brand."""
    product = DATA["search_check"]
    header = AmazonHeader(guest_page)
    header.open("/")
    header.search(product["search_term"])

    results = SearchResultsPage(guest_page)
    expect(results.results.first).to_be_visible()
    titles = results.result_titles()
    matching = [t for t in titles if re.search(product["title_keyword"], t, re.I)]
    assert len(matching) >= 3, f"Fewer than 3 of the first {len(titles)} result cards contain '{product['title_keyword']}': {titles}"


@allure.feature("Amazon – Search")
@pytest.mark.negative
def test_amazon_search_with_nonsense_term_shows_no_results(guest_page):
    """A search for a non-existent product shows 'No results for' and no matching products."""
    header = AmazonHeader(guest_page)
    header.open("/")
    header.search(DATA["nonexistent_search_term"])

    expect(SearchResultsPage(guest_page).no_results).to_be_visible()
