"""Same framework against a real public API: https://restful-booker.herokuapp.com

Marked `external` - skipped automatically if the site is unreachable, so CI
never fails because of someone else's server.
"""
import pytest
import requests

from framework.assertions import assert_schema, assert_status, assert_subset
from framework.clients import RestfulBookerClient

pytestmark = [pytest.mark.external, pytest.mark.api]


@pytest.fixture(scope="module")
def booker(config):
    try:
        requests.get(f"{config.booker_url}/ping", timeout=10)
    except requests.RequestException:
        pytest.skip("restful-booker is not reachable")
    return RestfulBookerClient(config.booker_url, timeout=20, retries=config.retries)


@pytest.fixture(scope="module")
def booker_token(booker):
    resp = booker.auth()
    assert_status(resp, 200)
    return resp.body["token"]


@pytest.fixture
def booking_payload():
    return {
        "firstname": "Ram",
        "lastname": "QA",
        "totalprice": 1500,
        "depositpaid": True,
        "bookingdates": {"checkin": "2027-01-10", "checkout": "2027-01-12"},
        "additionalneeds": "Breakfast",
    }


def test_booking_crud_flow(booker, booker_token, booking_payload):
    created = booker.create_booking(booking_payload)
    assert_status(created, 200)
    booking_id = created.body["bookingid"]
    assert_schema(created.body["booking"], "booking.json")
    assert_subset(created.body["booking"], booking_payload)

    fetched = booker.get_booking(booking_id)
    assert_status(fetched, 200)
    assert fetched.body == booking_payload

    updated_payload = {**booking_payload, "totalprice": 2000}
    updated = booker.update_booking(booking_id, updated_payload, booker_token)
    assert_status(updated, 200)
    assert updated.body["totalprice"] == 2000

    assert_status(booker.delete_booking(booking_id, booker_token), 201)  # API returns 201 on delete
    assert_status(booker.get_booking(booking_id), 404)


def test_update_without_token_is_forbidden(booker, booking_payload):
    booking_id = booker.create_booking(booking_payload).body["bookingid"]
    resp = booker.update_booking(booking_id, booking_payload, token="invalid")
    assert_status(resp, 403)


def test_auth_with_bad_credentials(booker):
    resp = booker.auth(password="wrong")
    assert_status(resp, 200)  # API quirk: 200 with a reason instead of 401
    assert resp.body == {"reason": "Bad credentials"}
