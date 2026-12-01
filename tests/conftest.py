"""Shared fixtures.

Scope strategy
- session : config, SUT server, admin token (created once, fast suite)
- function: a fresh book per test + automatic cleanup (tests stay independent,
            so they can run in parallel with pytest-xdist)
"""
import tempfile
import threading
from pathlib import Path

import pytest
from werkzeug.serving import make_server

from framework.clients import AuthClient, BooksClient
from framework.config import load_config
from framework.data import book_payload
from framework.db import DBHelper
from sut.app import create_app


def pytest_addoption(parser):
    parser.addoption("--env", action="store", default=None, help="config/<env>.yaml to use")


@pytest.fixture(scope="session")
def config(request):
    return load_config(request.config.getoption("--env"))


# ---------- System under test ----------
@pytest.fixture(scope="session")
def sut(config):
    """Start the bundled Bookstore API in a background thread on a free port.

    Each xdist worker gets its own server + SQLite file, so parallel runs never
    share state.
    """
    db_file = Path(tempfile.mkdtemp()) / "bookstore.db"
    app = create_app(str(db_file))
    server = make_server("127.0.0.1", 0, app, threaded=True)  # port 0 = pick a free port
    thread = threading.Thread(target=server.serve_forever, daemon=True)
    thread.start()
    base_url = f"http://127.0.0.1:{server.server_port}"
    yield {"base_url": base_url, "db_path": str(db_file)}
    server.shutdown()


@pytest.fixture(scope="session")
def db(sut) -> DBHelper:
    return DBHelper(sut["db_path"])


# ---------- Clients ----------
@pytest.fixture(scope="session")
def auth_client(config, sut) -> AuthClient:
    return AuthClient(sut["base_url"], config.timeout, config.retries)


@pytest.fixture(scope="session")
def admin_token(auth_client, config) -> str:
    resp = auth_client.get_token(config.admin_user, config.admin_password)
    assert resp.status_code == 200, f"Could not log in as admin: {resp.body}"
    return resp.body["token"]


@pytest.fixture(scope="session")
def viewer_token(auth_client, config) -> str:
    return auth_client.get_token(config.viewer_user, config.viewer_password).body["token"]


@pytest.fixture
def books_api(config, sut, admin_token) -> BooksClient:
    """Authenticated (admin) client - a new one per test so headers never leak."""
    client = BooksClient(sut["base_url"], config.timeout, config.retries)
    client.set_token(admin_token)
    return client


@pytest.fixture
def anon_books_api(config, sut) -> BooksClient:
    return BooksClient(sut["base_url"], config.timeout, config.retries)


# ---------- Test data ----------
@pytest.fixture
def created_book(books_api):
    """Create a book for the test and delete it afterwards (teardown)."""
    payload = book_payload()
    resp = books_api.create_book(payload)
    assert resp.status_code == 201, resp.body
    book = resp.body
    yield book
    books_api.delete_book(book["id"])  # 404 is fine if the test already deleted it


@pytest.fixture
def cleanup(books_api):
    """Register ids created inside a test; they are deleted at teardown."""
    ids: list[int] = []
    yield ids
    for book_id in ids:
        books_api.delete_book(book_id)
