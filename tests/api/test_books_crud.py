"""Happy-path CRUD + end-to-end lifecycle, verified at API and DB level."""
import pytest

from framework.assertions import (
    assert_response_time,
    assert_schema,
    assert_status,
    assert_subset,
)
from framework.data import book_payload

pytestmark = [pytest.mark.api, pytest.mark.crud]


@pytest.mark.smoke
def test_health(anon_books_api):
    resp = anon_books_api.get("/api/health")
    assert_status(resp, 200)
    assert resp.body == {"status": "UP"}


@pytest.mark.smoke
def test_create_book(books_api, db, cleanup, config):
    payload = book_payload()
    resp = books_api.create_book(payload)

    assert_status(resp, 201)
    assert_schema(resp.body, "book.json")
    assert_subset(resp.body, payload)
    assert_response_time(resp, config.max_response_ms)
    cleanup.append(resp.body["id"])

    # DB check: the row really exists with the same values
    row = db.get_book(resp.body["id"])
    assert row is not None, "API returned 201 but row is not in DB"
    assert_subset(row, payload)
    assert db.audit_actions(resp.body["id"]) == ["CREATE"]


def test_get_book(books_api, created_book):
    resp = books_api.get_book(created_book["id"])
    assert_status(resp, 200)
    assert_schema(resp.body, "book.json")
    assert resp.body == created_book


def test_put_replaces_all_fields(books_api, created_book, db):
    new_data = book_payload()
    resp = books_api.update_book(created_book["id"], new_data)
    assert_status(resp, 200)
    assert_subset(resp.body, new_data)
    assert resp.body["created_at"] == created_book["created_at"], "created_at must not change"
    assert_subset(db.get_book(created_book["id"]), new_data)


def test_patch_updates_only_given_field(books_api, created_book, db):
    resp = books_api.patch_book(created_book["id"], {"stock": 999})
    assert_status(resp, 200)
    assert resp.body["stock"] == 999
    unchanged = {k: created_book[k] for k in ("title", "author", "isbn", "price")}
    assert_subset(resp.body, unchanged)
    assert db.get_book(created_book["id"])["stock"] == 999
    assert db.audit_actions(created_book["id"]) == ["CREATE", "PATCH"]


def test_delete_book(books_api, created_book, db):
    resp = books_api.delete_book(created_book["id"])
    assert_status(resp, 204)
    assert resp.body is None
    assert_status(books_api.get_book(created_book["id"]), 404)
    assert db.get_book(created_book["id"]) is None
    assert db.audit_actions(created_book["id"])[-1] == "DELETE"


@pytest.mark.e2e
def test_book_full_lifecycle(books_api, db):
    """Create -> read -> update -> patch -> delete, checking DB after every step."""
    created = books_api.create_book(book_payload(stock=10))
    assert_status(created, 201)
    book_id = created.body["id"]

    assert books_api.get_book(book_id).body["stock"] == 10

    assert_status(books_api.update_book(book_id, book_payload(stock=20)), 200)
    assert db.get_book(book_id)["stock"] == 20

    assert_status(books_api.patch_book(book_id, {"price": 555.5}), 200)
    assert db.get_book(book_id)["price"] == 555.5

    assert_status(books_api.delete_book(book_id), 204)
    assert db.get_book(book_id) is None
    assert db.audit_actions(book_id) == ["CREATE", "PUT", "PATCH", "DELETE"]
