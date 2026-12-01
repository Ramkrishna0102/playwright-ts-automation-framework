"""Reusable assertions with readable failure messages."""
import json
from pathlib import Path

from jsonschema import Draft7Validator

from framework.api_client import ApiResponse

SCHEMA_DIR = Path(__file__).resolve().parent.parent / "schemas"
_cache: dict[str, dict] = {}


def assert_status(resp: ApiResponse, expected: int):
    assert resp.status_code == expected, (
        f"Expected HTTP {expected}, got {resp.status_code}. Body: {resp.body}"
    )


def assert_response_time(resp: ApiResponse, max_ms: int):
    assert resp.elapsed_ms <= max_ms, f"Response took {resp.elapsed_ms:.0f} ms (SLA {max_ms} ms)"


def load_schema(name: str) -> dict:
    if name not in _cache:
        _cache[name] = json.loads((SCHEMA_DIR / name).read_text())
    return _cache[name]


def assert_schema(body, schema_name: str):
    """Validate a JSON body against schemas/<schema_name>; list every violation."""
    validator = Draft7Validator(load_schema(schema_name))
    errors = sorted(validator.iter_errors(body), key=lambda e: list(e.path))
    if errors:
        lines = [f"  - {'/'.join(map(str, e.path)) or '<root>'}: {e.message}" for e in errors]
        raise AssertionError(f"Schema '{schema_name}' violations:\n" + "\n".join(lines))


def assert_subset(actual: dict, expected: dict):
    """Every key in `expected` must be present in `actual` with the same value."""
    diff = {k: (expected[k], actual.get(k)) for k in expected if actual.get(k) != expected[k]}
    assert not diff, f"Field mismatch (expected, actual): {diff}"
