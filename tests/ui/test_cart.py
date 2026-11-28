import allure
import pytest
from playwright.sync_api import expect

from pages.cart_page import CartPage

pytestmark = [pytest.mark.ui, allure.epic("UI"), allure.feature("Cart")]


@pytest.mark.smoke
@allure.severity(allure.severity_level.CRITICAL)
def test_add_item_updates_badge(inventory):
    inventory.add_to_cart("sauce-labs-backpack")

    expect(inventory.cart_badge).to_have_text("1")


def test_add_two_items_shows_both_in_cart(inventory, page):
    inventory.add_to_cart("sauce-labs-backpack")
    inventory.add_to_cart("sauce-labs-bike-light")
    inventory.open_cart()

    assert CartPage(page).item_names() == ["Sauce Labs Backpack", "Sauce Labs Bike Light"]


def test_remove_item_clears_badge(inventory):
    inventory.add_to_cart("sauce-labs-backpack")
    inventory.remove_from_cart("sauce-labs-backpack")

    expect(inventory.cart_badge).to_have_count(0)
