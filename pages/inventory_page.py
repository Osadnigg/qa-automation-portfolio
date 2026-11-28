import allure

from pages.base_page import BasePage


class InventoryPage(BasePage):
    path = "/inventory.html"

    @property
    def title(self):
        return self.by_test("title")

    @property
    def cart_badge(self):
        return self.by_test("shopping-cart-badge")

    @property
    def cart_link(self):
        return self.by_test("shopping-cart-link")

    @property
    def sort_select(self):
        return self.by_test("product-sort-container")

    @allure.step("Add '{product_slug}' to cart")
    def add_to_cart(self, product_slug: str):
        """product_slug like 'sauce-labs-backpack'."""
        self.by_test(f"add-to-cart-{product_slug}").click()

    @allure.step("Remove '{product_slug}' from cart")
    def remove_from_cart(self, product_slug: str):
        self.by_test(f"remove-{product_slug}").click()

    @allure.step("Sort products by '{option}'")
    def sort_by(self, option: str):
        """option: az, za, lohi, hilo."""
        self.sort_select.select_option(option)

    def item_names(self) -> list[str]:
        return self.by_test("inventory-item-name").all_inner_texts()

    def item_prices(self) -> list[float]:
        return [float(p.replace("$", "")) for p in self.by_test("inventory-item-price").all_inner_texts()]

    @allure.step("Open cart")
    def open_cart(self):
        self.cart_link.click()
