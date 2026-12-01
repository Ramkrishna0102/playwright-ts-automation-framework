"""Lightweight performance checks inside the functional suite.

Real load testing lives in perf/books_load_test.jmx (JMeter); these tests only
guard against obvious regressions on every CI run.
"""
import statistics
from concurrent.futures import ThreadPoolExecutor

import pytest

from framework.assertions import assert_response_time, assert_status
from framework.data import book_payload

pytestmark = [pytest.mark.api, pytest.mark.performance]


def test_list_response_time_p95(anon_books_api, config):
    times = []
    for _ in range(20):
        resp = anon_books_api.list_books(size=50)
        assert_status(resp, 200)
        times.append(resp.elapsed_ms)
    p95 = statistics.quantiles(times, n=20)[18]
    assert p95 <= config.max_response_ms, f"p95 {p95:.0f} ms > SLA {config.max_response_ms} ms"


def test_concurrent_creates_have_unique_ids(books_api, db, cleanup, config):
    """10 parallel POSTs: all succeed, no duplicate ids, DB count matches."""
    with ThreadPoolExecutor(max_workers=10) as pool:
        responses = list(pool.map(lambda _: books_api.create_book(book_payload()), range(10)))

    for r in responses:
        assert_status(r, 201)
        assert_response_time(r, config.max_response_ms * 3)
    ids = [r.body["id"] for r in responses]
    cleanup.extend(ids)
    assert len(set(ids)) == 10
    placeholders = ",".join("?" * len(ids))
    assert db.scalar(f"SELECT COUNT(*) FROM books WHERE id IN ({placeholders})", tuple(ids)) == 10
