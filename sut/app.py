"""
Bookstore Inventory API - the "System Under Test" (SUT) for this framework.

A small Flask + SQLite REST API bundled with the repo so that the test suite
is self-contained: it can be run anywhere (laptop, CI) and the tests can verify
API writes directly in the database with SQL.

Endpoints
---------
POST   /api/auth/token          -> get a bearer token (username/password)
GET    /api/health              -> health check
GET    /api/books               -> list books (?author=, ?page=, ?size=)
POST   /api/books               -> create book        (auth)
GET    /api/books/<id>          -> get one book
PUT    /api/books/<id>          -> full update        (auth)
PATCH  /api/books/<id>          -> partial update     (auth)
DELETE /api/books/<id>          -> delete             (auth)
"""
import os
import re
import secrets
import sqlite3
import time
from functools import wraps

from flask import Flask, g, jsonify, request

USERS = {"qa_admin": "Admin@123", "qa_viewer": "Viewer@123"}
ROLES = {"qa_admin": "admin", "qa_viewer": "viewer"}
TOKEN_TTL_SECONDS = 15 * 60
ISBN_RE = re.compile(r"^\d{13}$")

SCHEMA = """
CREATE TABLE IF NOT EXISTS books (
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    title      TEXT    NOT NULL,
    author     TEXT    NOT NULL,
    isbn       TEXT    NOT NULL UNIQUE,
    price      REAL    NOT NULL,
    stock      INTEGER NOT NULL DEFAULT 0,
    created_at TEXT    NOT NULL DEFAULT (datetime('now')),
    updated_at TEXT    NOT NULL DEFAULT (datetime('now'))
);
CREATE TABLE IF NOT EXISTS audit_log (
    id        INTEGER PRIMARY KEY AUTOINCREMENT,
    action    TEXT NOT NULL,
    book_id   INTEGER NOT NULL,
    username  TEXT NOT NULL,
    at        TEXT NOT NULL DEFAULT (datetime('now'))
);
"""


def create_app(db_path: str) -> Flask:
    app = Flask(__name__)
    app.config["DB_PATH"] = db_path
    tokens: dict[str, dict] = {}

    with sqlite3.connect(db_path) as conn:
        conn.executescript(SCHEMA)

    # ---------- helpers ----------
    def db() -> sqlite3.Connection:
        if "db" not in g:
            g.db = sqlite3.connect(app.config["DB_PATH"])
            g.db.row_factory = sqlite3.Row
        return g.db

    @app.teardown_appcontext
    def close_db(_exc):
        conn = g.pop("db", None)
        if conn is not None:
            conn.close()

    def error(status: int, message: str, details=None):
        body = {"error": message}
        if details:
            body["details"] = details
        return jsonify(body), status

    def require_auth(role: str | None = None):
        def deco(fn):
            @wraps(fn)
            def wrapper(*args, **kwargs):
                header = request.headers.get("Authorization", "")
                if not header.startswith("Bearer "):
                    return error(401, "Missing bearer token")
                info = tokens.get(header.removeprefix("Bearer ").strip())
                if not info or info["expires"] < time.time():
                    return error(401, "Invalid or expired token")
                if role and info["role"] != role:
                    return error(403, "Insufficient permissions")
                g.user = info["user"]
                return fn(*args, **kwargs)
            return wrapper
        return deco

    def validate_book(data, partial=False):
        errors = {}
        required = {"title": str, "author": str, "isbn": str, "price": (int, float), "stock": int}
        for field, ftype in required.items():
            if field not in data:
                if not partial:
                    errors[field] = "is required"
                continue
            value = data[field]
            if isinstance(value, bool) or not isinstance(value, ftype):
                errors[field] = "has wrong type"
                continue
            if field in ("title", "author") and not (1 <= len(value.strip()) <= 200):
                errors[field] = "length must be 1-200"
            if field == "isbn" and not ISBN_RE.match(value):
                errors[field] = "must be 13 digits"
            if field == "price" and not (0 < value <= 100000):
                errors[field] = "must be > 0 and <= 100000"
            if field == "stock" and not (0 <= value <= 10000):
                errors[field] = "must be between 0 and 10000"
        unknown = set(data) - set(required)
        if unknown:
            errors["unknown_fields"] = sorted(unknown)
        return errors

    def row_to_dict(row):
        return {k: row[k] for k in row.keys()}

    def audit(action, book_id):
        db().execute(
            "INSERT INTO audit_log(action, book_id, username) VALUES (?,?,?)",
            (action, book_id, g.user),
        )

    # ---------- routes ----------
    @app.get("/api/health")
    def health():
        return jsonify({"status": "UP"})

    @app.post("/api/auth/token")
    def token():
        data = request.get_json(silent=True) or {}
        user, pwd = data.get("username"), data.get("password")
        if not user or not pwd:
            return error(400, "username and password are required")
        if USERS.get(user) != pwd:
            return error(401, "Invalid credentials")
        tok = secrets.token_hex(16)
        tokens[tok] = {"user": user, "role": ROLES[user], "expires": time.time() + TOKEN_TTL_SECONDS}
        return jsonify({"token": tok, "token_type": "Bearer", "expires_in": TOKEN_TTL_SECONDS})

    @app.get("/api/books")
    def list_books():
        try:
            page = int(request.args.get("page", 1))
            size = int(request.args.get("size", 10))
        except ValueError:
            return error(400, "page and size must be integers")
        if page < 1 or not (1 <= size <= 100):
            return error(400, "page must be >= 1 and size between 1 and 100")
        where, params = "", []
        if author := request.args.get("author"):
            where, params = "WHERE author = ?", [author]
        total = db().execute(f"SELECT COUNT(*) FROM books {where}", params).fetchone()[0]
        rows = db().execute(
            f"SELECT * FROM books {where} ORDER BY id LIMIT ? OFFSET ?",
            params + [size, (page - 1) * size],
        ).fetchall()
        return jsonify({"page": page, "size": size, "total": total, "items": [row_to_dict(r) for r in rows]})

    @app.get("/api/books/<int:book_id>")
    def get_book(book_id):
        row = db().execute("SELECT * FROM books WHERE id = ?", (book_id,)).fetchone()
        if not row:
            return error(404, f"Book {book_id} not found")
        return jsonify(row_to_dict(row))

    @app.post("/api/books")
    @require_auth(role="admin")
    def create_book():
        data = request.get_json(silent=True)
        if not isinstance(data, dict):
            return error(400, "Body must be a JSON object")
        if errs := validate_book(data):
            return error(422, "Validation failed", errs)
        try:
            cur = db().execute(
                "INSERT INTO books(title, author, isbn, price, stock) VALUES (?,?,?,?,?)",
                (data["title"].strip(), data["author"].strip(), data["isbn"], data["price"], data["stock"]),
            )
        except sqlite3.IntegrityError:
            return error(409, "ISBN already exists")
        audit("CREATE", cur.lastrowid)
        db().commit()
        row = db().execute("SELECT * FROM books WHERE id = ?", (cur.lastrowid,)).fetchone()
        return jsonify(row_to_dict(row)), 201

    def _update(book_id, partial):
        data = request.get_json(silent=True)
        if not isinstance(data, dict) or not data:
            return error(400, "Body must be a non-empty JSON object")
        if not db().execute("SELECT 1 FROM books WHERE id = ?", (book_id,)).fetchone():
            return error(404, f"Book {book_id} not found")
        if errs := validate_book(data, partial=partial):
            return error(422, "Validation failed", errs)
        sets = ", ".join(f"{k} = ?" for k in data)
        try:
            db().execute(
                f"UPDATE books SET {sets}, updated_at = datetime('now') WHERE id = ?",
                list(data.values()) + [book_id],
            )
        except sqlite3.IntegrityError:
            return error(409, "ISBN already exists")
        audit("PATCH" if partial else "PUT", book_id)
        db().commit()
        return get_book(book_id)

    @app.put("/api/books/<int:book_id>")
    @require_auth(role="admin")
    def put_book(book_id):
        return _update(book_id, partial=False)

    @app.patch("/api/books/<int:book_id>")
    @require_auth(role="admin")
    def patch_book(book_id):
        return _update(book_id, partial=True)

    @app.delete("/api/books/<int:book_id>")
    @require_auth(role="admin")
    def delete_book(book_id):
        cur = db().execute("DELETE FROM books WHERE id = ?", (book_id,))
        if cur.rowcount == 0:
            return error(404, f"Book {book_id} not found")
        audit("DELETE", book_id)
        db().commit()
        return "", 204

    return app


if __name__ == "__main__":
    path = os.environ.get("SUT_DB", "bookstore.db")
    create_app(path).run(port=int(os.environ.get("SUT_PORT", 5055)))
