import allure

from pages.base_page import BasePage


class CheckoutPage(BasePage):
    path = "/checkout-step-one.html"

    @property
    def error(self):
        return self.by_test("error")

    @property
    def total(self):
        return self.by_test("total-label")

    @property
    def complete_header(self):
        return self.by_test("complete-header")

    @allure.step("Fill checkout info: '{first}' '{last}' '{postal}'")
    def fill_info(self, first: str, last: str, postal: str):
        self.by_test("firstName").fill(first)
        self.by_test("lastName").fill(last)
        self.by_test("postalCode").fill(postal)
        self.by_test("continue").click()

    @allure.step("Finish order")
    def finish(self):
        self.by_test("finish").click()
