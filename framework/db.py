"""DB helper used to confirm that API writes really reached the database.

The bundled SUT uses SQLite; the same interface works for SQL Server / MySQL
by swapping the connection (e.g. pyodbc / pymysql) - tests do not change.
"""
import sqlite3


class DBHelper:
    def __init__(self, db_path: str):
        self.db_path = db_path

    def _conn(self):
        conn = sqlite3.connect(self.db_path)
        conn.row_factory = sqlite3.Row
        return conn

    def query(self, sql: str, params: tuple = ()) -> list[dict]:
        with self._conn() as conn:
            return [dict(r) for r in conn.execute(sql, params).fetchall()]

    def query_one(self, sql: str, params: tuple = ()) -> dict | None:
        rows = self.query(sql, params)
        return rows[0] if rows else None

    def scalar(self, sql: str, params: tuple = ()):
        with self._conn() as conn:
            row = conn.execute(sql, params).fetchone()
            return row[0] if row else None

    # domain helpers
    def get_book(self, book_id: int) -> dict | None:
        return self.query_one("SELECT * FROM books WHERE id = ?", (book_id,))

    def audit_actions(self, book_id: int) -> list[str]:
        rows = self.query("SELECT action FROM audit_log WHERE book_id = ? ORDER BY id", (book_id,))
        return [r["action"] for r in rows]
