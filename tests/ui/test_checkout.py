import allure
import pytest
from playwright.sync_api import expect

from pages.cart_page import CartPage
from pages.checkout_page import CheckoutPage

pytestmark = [pytest.mark.ui, allure.epic("UI"), allure.feature("Checkout")]


@pytest.fixture
def checkout(inventory, page) -> CheckoutPage:
    inventory.add_to_cart("sauce-labs-backpack")
    inventory.open_cart()
    CartPage(page).checkout()
    return CheckoutPage(page)


@pytest.mark.smoke
@allure.severity(allure.severity_level.CRITICAL)
def test_checkout_end_to_end(checkout):
    checkout.fill_info("Mikheil", "Tester", "0102")
    expect(checkout.total).to_contain_text("Total: $32.39")

    checkout.finish()
    expect(checkout.complete_header).to_have_text("Thank you for your order!")


@pytest.mark.parametrize(
    "first, last, postal, message",
    [
        ("", "Tester", "0102", "First Name is required"),
        ("Mikheil", "", "0102", "Last Name is required"),
        ("Mikheil", "Tester", "", "Postal Code is required"),
    ],
    ids=["no_first_name", "no_last_name", "no_postal_code"],
)
def test_checkout_required_fields(checkout, first, last, postal, message):
    checkout.fill_info(first, last, postal)

    expect(checkout.error).to_contain_text(message)
