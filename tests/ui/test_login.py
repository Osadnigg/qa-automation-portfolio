import allure
import pytest
from playwright.sync_api import expect

from config import LOCKED_USER, PASSWORD, STANDARD_USER, UI_BASE_URL
from pages.inventory_page import InventoryPage

pytestmark = [pytest.mark.ui, allure.epic("UI"), allure.feature("Login")]


@pytest.mark.smoke
@allure.severity(allure.severity_level.CRITICAL)
def test_login_success(login_page, page):
    login_page.login(STANDARD_USER, PASSWORD)

    expect(page).to_have_url(UI_BASE_URL + InventoryPage.path)
    expect(InventoryPage(page).title).to_have_text("Products")


@pytest.mark.parametrize(
    "username, password, message",
    [
        (LOCKED_USER, PASSWORD, "Sorry, this user has been locked out."),
        (STANDARD_USER, "wrong_password", "Username and password do not match any user in this service"),
        ("", PASSWORD, "Username is required"),
        (STANDARD_USER, "", "Password is required"),
    ],
    ids=["locked_user", "wrong_password", "empty_username", "empty_password"],
)
def test_login_errors(login_page, username, password, message):
    login_page.login(username, password)

    expect(login_page.error).to_be_visible()
    expect(login_page.error).to_contain_text(message)


def test_inventory_requires_login(page):
    page.goto(UI_BASE_URL + InventoryPage.path)

    expect(page.locator("[data-test='error']")).to_contain_text(
        "You can only access '/inventory.html' when you are logged in"
    )
