"""Page Objects for https://www.saucedemo.com (public demo shop).

Locators live here only; tests read like user steps.
"""
from playwright.sync_api import expect

from pages.base_page import BasePage


class LoginPage(BasePage):
    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.username = page.locator("[data-test='username']")
        self.password = page.locator("[data-test='password']")
        self.login_btn = page.locator("[data-test='login-button']")
        self.error = page.locator("[data-test='error']")

    def login(self, user: str, pwd: str) -> "InventoryPage":
        self.username.fill(user)
        self.password.fill(pwd)
        self.login_btn.click()
        return InventoryPage(self.page, self.base_url)


class InventoryPage(BasePage):
    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.title = page.locator("[data-test='title']")
        self.items = page.locator("[data-test='inventory-item']")
        self.cart_badge = page.locator("[data-test='shopping-cart-badge']")
        self.sort = page.locator("[data-test='product-sort-container']")

    def expect_loaded(self):
        expect(self.title).to_have_text("Products")
        return self

    def add_to_cart(self, product_slug: str):
        self.page.locator(f"[data-test='add-to-cart-{product_slug}']").click()
        return self

    def sort_by(self, option_value: str):  # az, za, lohi, hilo
        self.sort.select_option(option_value)
        return self

    def prices(self) -> list[float]:
        texts = self.page.locator("[data-test='inventory-item-price']").all_inner_texts()
        return [float(t.replace("$", "")) for t in texts]

    def open_cart(self) -> "CartPage":
        self.page.locator("[data-test='shopping-cart-link']").click()
        return CartPage(self.page, self.base_url)


class CartPage(BasePage):
    def __init__(self, page, base_url):
        super().__init__(page, base_url)
        self.items = page.locator("[data-test='inventory-item']")

    def checkout(self) -> "CheckoutPage":
        self.page.locator("[data-test='checkout']").click()
        return CheckoutPage(self.page, self.base_url)


class CheckoutPage(BasePage):
    def fill_details(self, first: str, last: str, postal: str):
        self.page.locator("[data-test='firstName']").fill(first)
        self.page.locator("[data-test='lastName']").fill(last)
        self.page.locator("[data-test='postalCode']").fill(postal)
        self.page.locator("[data-test='continue']").click()
        return self

    def item_total(self) -> float:
        text = self.page.locator("[data-test='subtotal-label']").inner_text()
        return float(text.split("$")[1])

    def finish(self):
        self.page.locator("[data-test='finish']").click()
        return self

    def expect_complete(self):
        expect(self.page.locator("[data-test='complete-header']")).to_have_text("Thank you for your order!")
