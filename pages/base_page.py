import allure
from playwright.sync_api import Locator, Page

from config import UI_BASE_URL as BASE_URL


class BasePage:
    """Common helpers for all pages. saucedemo marks elements with data-test."""

    path = "/"

    def __init__(self, page: Page):
        self.page = page

    def open(self):
        with allure.step(f"Open {self.path}"):
            self.page.goto(BASE_URL + self.path)
        return self

    def by_test(self, value: str) -> Locator:
        return self.page.locator(f"[data-test='{value}']")
