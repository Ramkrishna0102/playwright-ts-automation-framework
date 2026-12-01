from playwright.sync_api import Page, expect


class BasePage:
    """Common actions for every page. Playwright auto-waits, so no sleeps."""

    def __init__(self, page: Page, base_url: str):
        self.page = page
        self.base_url = base_url.rstrip("/")

    def open(self, path: str = "/"):
        self.page.goto(f"{self.base_url}{path}")
        return self

    def expect_url_contains(self, fragment: str):
        expect(self.page).to_have_url(f"{self.base_url}{fragment}" if fragment.startswith("/") else fragment)
