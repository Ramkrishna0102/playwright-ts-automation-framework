"""Negative + boundary tests. Validation rules come from test_data/invalid_books.csv."""
import pytest

from framework.assertions import assert_schema, assert_status
from framework.data import book_payload, load_csv

pytestmark = [pytest.mark.api, pytest.mark.negative]

INVALID = load_csv("invalid_books.csv")


@pytest.mark.parametrize("row", INVALID, ids=[r["case"] for r in INVALID])
def test_create_rejects_invalid_field(books_api, db, row):
    payload = book_payload(**{row["field"]: row["value"]})
    before = db.scalar("SELECT COUNT(*) FROM books")

    resp = books_api.create_book(payload)

    assert_status(resp, row["expected_status"])
    assert_schema(resp.body, "error.json")
    assert row["expected_error_field"] in resp.body["details"], resp.body
    assert db.scalar("SELECT COUNT(*) FROM books") == before, "Rejected request wrote to DB"


@pytest.mark.parametrize("missing", ["title", "author", "isbn", "price", "stock"])
def test_create_rejects_missing_required_field(books_api, missing):
    payload = book_payload()
    payload.pop(missing)
    resp = books_api.create_book(payload)
    assert_status(resp, 422)
    assert resp.body["details"][missing] == "is required"


@pytest.mark.parametrize("body", [None, [], "plain text", 123], ids=["no_body", "array", "text", "number"])
def test_create_rejects_non_object_body(books_api, body):
    resp = books_api.post("/api/books", json=body) if body is not None else books_api.post("/api/books")
    assert_status(resp, 400)


def test_duplicate_isbn_is_409(books_api, created_book, db):
    resp = books_api.create_book(book_payload(isbn=created_book["isbn"]))
    assert_status(resp, 409)
    count = db.scalar("SELECT COUNT(*) FROM books WHERE isbn = ?", (created_book["isbn"],))
    assert count == 1


def test_update_to_existing_isbn_is_409(books_api, created_book, cleanup):
    other = books_api.create_book(book_payload()).body
    cleanup.append(other["id"])
    resp = books_api.patch_book(other["id"], {"isbn": created_book["isbn"]})
    assert_status(resp, 409)


@pytest.mark.parametrize("book_id", [0, 999999, -1])
def test_get_unknown_book(books_api, book_id):
    resp = books_api.get_book(book_id)
    assert_status(resp, 404)


def test_delete_twice_is_404(books_api, created_book):
    assert_status(books_api.delete_book(created_book["id"]), 204)
    assert_status(books_api.delete_book(created_book["id"]), 404)


def test_patch_empty_body_is_400(books_api, created_book):
    assert_status(books_api.patch_book(created_book["id"], {}), 400)


def test_put_requires_all_fields(books_api, created_book):
    resp = books_api.update_book(created_book["id"], {"title": "Only title"})
    assert_status(resp, 422)
    assert set(resp.body["details"]) == {"author", "isbn", "price", "stock"}


@pytest.mark.security
@pytest.mark.parametrize(
    "value",
    ["'; DROP TABLE books; --", "<script>alert(1)</script>", "Robert'); DELETE FROM books;--"],
    ids=["sql_drop", "xss", "sql_delete"],
)
def test_injection_payload_is_stored_as_plain_text(books_api, db, cleanup, value):
    resp = books_api.create_book(book_payload(title=value))
    assert_status(resp, 201)
    cleanup.append(resp.body["id"])
    assert db.get_book(resp.body["id"])["title"] == value
    assert db.scalar("SELECT COUNT(*) FROM sqlite_master WHERE name = 'books'") == 1


class TestPaginationBoundaries:
    @pytest.mark.parametrize(
        "params, status",
        [
            ({"page": 1, "size": 1}, 200),
            ({"page": 1, "size": 100}, 200),
            ({"page": 0}, 400),
            ({"size": 0}, 400),
            ({"size": 101}, 400),
            ({"page": "abc"}, 400),
        ],
        ids=["size_min", "size_max", "page_zero", "size_zero", "size_over_max", "page_not_int"],
    )
    def test_pagination_params(self, anon_books_api, params, status):
        assert_status(anon_books_api.list_books(**params), status)
