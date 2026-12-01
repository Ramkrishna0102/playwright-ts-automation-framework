import pytest
from playwright.sync_api import expect

pytestmark = [pytest.mark.ui]

PASSWORD = "secret_sauce"  # public demo credential published on saucedemo.com


@pytest.mark.smoke
def test_standard_user_can_login(login_page):
    inventory = login_page.login("standard_user", PASSWORD)
    inventory.expect_loaded()
    expect(inventory.items).to_have_count(6)


@pytest.mark.parametrize(
    "user, pwd, message",
    [
        ("locked_out_user", PASSWORD, "Sorry, this user has been locked out."),
        ("standard_user", "wrong", "Username and password do not match"),
        ("", PASSWORD, "Username is required"),
        ("standard_user", "", "Password is required"),
    ],
    ids=["locked_user", "wrong_password", "empty_username", "empty_password"],
)
def test_login_errors(login_page, user, pwd, message):
    login_page.login(user, pwd)
    expect(login_page.error).to_contain_text(message)


def test_sort_price_low_to_high(login_page):
    inventory = login_page.login("standard_user", PASSWORD).expect_loaded()
    prices = inventory.sort_by("lohi").prices()
    assert prices == sorted(prices)


@pytest.mark.e2e
def test_checkout_two_items(login_page):
    inventory = login_page.login("standard_user", PASSWORD).expect_loaded()
    inventory.add_to_cart("sauce-labs-backpack").add_to_cart("sauce-labs-bike-light")
    expect(inventory.cart_badge).to_have_text("2")

    cart = inventory.open_cart()
    expect(cart.items).to_have_count(2)

    checkout = cart.checkout().fill_details("Ram", "QA", "122001")
    assert checkout.item_total() == pytest.approx(29.99 + 9.99)
    checkout.finish().expect_complete()
