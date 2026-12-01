"""Data-driven: every row of test_data/valid_books.xlsx is one test case."""
import pytest

from framework.assertions import assert_schema, assert_status, assert_subset
from framework.data import load_excel, unique_isbn

pytestmark = [pytest.mark.api, pytest.mark.data_driven]

VALID_ROWS = load_excel("valid_books.xlsx", sheet="create_books")


@pytest.mark.parametrize("row", VALID_ROWS, ids=[r["case"] for r in VALID_ROWS])
def test_create_valid_boundary_books(books_api, db, cleanup, row):
    payload = {k: row[k] for k in ("title", "author", "price", "stock")}
    payload["isbn"] = unique_isbn()

    resp = books_api.create_book(payload)

    assert_status(resp, 201)
    assert_schema(resp.body, "book.json")
    cleanup.append(resp.body["id"])
    assert_subset(db.get_book(resp.body["id"]), payload)


def test_filter_by_author_and_paginate(books_api, cleanup):
    author = "Data Driven Author"
    for i in range(5):
        r = books_api.create_book(
            {"title": f"Book {i}", "author": author, "isbn": unique_isbn(), "price": 100 + i, "stock": i}
        )
        cleanup.append(r.body["id"])

    page1 = books_api.list_books(author=author, page=1, size=2)
    page3 = books_api.list_books(author=author, page=3, size=2)

    assert_status(page1, 200)
    assert_schema(page1.body, "book_list.json")
    assert page1.body["total"] == 5
    assert [b["title"] for b in page1.body["items"]] == ["Book 0", "Book 1"]
    assert len(page3.body["items"]) == 1
    assert all(b["author"] == author for b in page1.body["items"])
