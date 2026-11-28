import allure
import pytest

from api.booker_client import BookerClient
from config import API_PASSWORD, API_USER, PASSWORD, STANDARD_USER
from pages.inventory_page import InventoryPage
from pages.login_page import LoginPage


# ---------- failure artifacts ----------

@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    """Attach a full-page screenshot and the URL to Allure when a UI test fails."""
    outcome = yield
    report = outcome.get_result()
    page = item.funcargs.get("page") if hasattr(item, "funcargs") else None
    if report.when == "call" and report.failed and page is not None:
        try:
            allure.attach(page.screenshot(full_page=True), "screenshot on failure", allure.attachment_type.PNG)
            allure.attach(page.url, "url on failure", allure.attachment_type.URI_LIST)
        except Exception:  # browser may already be closed; the test result matters more
            pass


# ---------- UI ----------

@pytest.fixture
def login_page(page) -> LoginPage:
    return LoginPage(page).open()


@pytest.fixture
def inventory(login_page, page) -> InventoryPage:
    """Logged-in user on the products page."""
    login_page.login(STANDARD_USER, PASSWORD)
    return InventoryPage(page)


# ---------- API ----------

@pytest.fixture(scope="session")
def api() -> BookerClient:
    return BookerClient()


@pytest.fixture(scope="session")
def token(api) -> str:
    return api.get_token(API_USER, API_PASSWORD)


@pytest.fixture
def booking_payload() -> dict:
    return {
        "firstname": "Mikheil",
        "lastname": "Tester",
        "totalprice": 150,
        "depositpaid": True,
        "bookingdates": {"checkin": "2026-12-01", "checkout": "2026-12-05"},
        "additionalneeds": "Breakfast",
    }


@pytest.fixture
def booking(api, token, booking_payload):
    """Creates a booking and cleans it up after the test."""
    response = api.create(booking_payload)
    assert response.status_code == 200
    booking_id = response.json()["bookingid"]
    yield booking_id
    api.delete(booking_id, token)
