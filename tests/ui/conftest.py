"""UI fixtures. pytest-playwright gives `page`; we add screenshots on failure."""
from pathlib import Path

import pytest

from pages.saucedemo import LoginPage

SHOTS = Path(__file__).resolve().parents[2] / "reports" / "screenshots"


@pytest.fixture
def login_page(page, config) -> LoginPage:
    return LoginPage(page, config.ui_url).open()


@pytest.hookimpl(hookwrapper=True)
def pytest_runtest_makereport(item, call):
    outcome = yield
    report = outcome.get_result()
    if report.when == "call" and report.failed and "page" in item.funcargs:
        SHOTS.mkdir(parents=True, exist_ok=True)
        path = SHOTS / f"{item.name}.png"
        item.funcargs["page"].screenshot(path=str(path), full_page=True)
        report.sections.append(("screenshot", str(path)))
