"""Product search."""
import allure
import pytest
from playwright.sync_api import expect

from pages.products_page import ProductsPage
from utils.data_factory import product_data

DATA = product_data()


@allure.feature("Search")
@pytest.mark.search
@pytest.mark.regression
@pytest.mark.parametrize("term", DATA["search_terms"])
def test_search_returns_the_matching_product(page, base_url, term):
    """Search returns the matching product."""
    products = ProductsPage(page, base_url).open()
    products.search(term)

    expect(products.searched_heading).to_be_visible()
    names = products.result_names()
    assert names, f"No results for '{term}'"
    assert term in names, f"'{term}' not found in results {names}"


@allure.feature("Search")
@pytest.mark.search
@pytest.mark.negative
@pytest.mark.regression
def test_search_for_a_non_existent_product_returns_no_results(page, base_url):
    """Search for a non-existent product returns no results."""
    products = ProductsPage(page, base_url).open()
    products.search(DATA["nonexistent_search_term"])

    expect(products.searched_heading).to_be_visible()
    expect(products.product_cards).to_have_count(0)
