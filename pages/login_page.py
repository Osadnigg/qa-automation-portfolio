import allure

from pages.base_page import BasePage


class LoginPage(BasePage):
    path = "/"

    @property
    def username(self):
        return self.by_test("username")

    @property
    def password(self):
        return self.by_test("password")

    @property
    def login_button(self):
        return self.by_test("login-button")

    @property
    def error(self):
        return self.by_test("error")

    @allure.step("Log in as '{username}'")
    def login(self, username: str, password: str):
        self.username.fill(username)
        self.password.fill(password)
        self.login_button.click()
