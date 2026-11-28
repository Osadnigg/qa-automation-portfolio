import allure

from pages.base_page import BasePage


class CartPage(BasePage):
    path = "/cart.html"

    def item_names(self) -> list[str]:
        return self.by_test("inventory-item-name").all_inner_texts()

    @allure.step("Go to checkout")
    def checkout(self):
        self.by_test("checkout").click()
