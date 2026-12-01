import pytest

from framework.assertions import assert_schema, assert_status
from framework.data import book_payload

pytestmark = [pytest.mark.api, pytest.mark.auth]


@pytest.mark.smoke
def test_admin_gets_token(auth_client, config):
    resp = auth_client.get_token(config.admin_user, config.admin_password)
    assert_status(resp, 200)
    assert resp.body["token_type"] == "Bearer"
    assert len(resp.body["token"]) == 32
    assert resp.body["expires_in"] > 0


@pytest.mark.parametrize(
    "username, password, expected",
    [
        ("qa_admin", "wrong", 401),
        ("unknown", "Admin@123", 401),
        ("QA_ADMIN", "Admin@123", 401),   # username is case-sensitive
        ("", "Admin@123", 400),
        ("qa_admin", "", 400),
    ],
    ids=["wrong_password", "unknown_user", "case_sensitive_user", "empty_user", "empty_password"],
)
def test_login_negative(auth_client, username, password, expected):
    resp = auth_client.get_token(username, password)
    assert_status(resp, expected)
    assert_schema(resp.body, "error.json")
    assert "token" not in resp.body


def test_create_without_token_is_401(anon_books_api):
    resp = anon_books_api.create_book(book_payload())
    assert_status(resp, 401)


def test_create_with_invalid_token_is_401(anon_books_api):
    anon_books_api.set_token("not-a-real-token")
    assert_status(anon_books_api.create_book(book_payload()), 401)


def test_wrong_auth_scheme_is_401(anon_books_api, admin_token):
    anon_books_api.set_token(admin_token, scheme="Basic")
    assert_status(anon_books_api.create_book(book_payload()), 401)


def test_viewer_cannot_create_403(anon_books_api, viewer_token, db):
    before = db.scalar("SELECT COUNT(*) FROM books")
    anon_books_api.set_token(viewer_token)
    resp = anon_books_api.create_book(book_payload())
    assert_status(resp, 403)
    assert db.scalar("SELECT COUNT(*) FROM books") == before, "403 request must not write to DB"


def test_read_endpoints_are_public(anon_books_api, created_book):
    assert_status(anon_books_api.get_book(created_book["id"]), 200)
    assert_status(anon_books_api.list_books(), 200)
