"""Test data: Faker-based builders + CSV / Excel loaders for data-driven tests."""
import csv
import json
import random
from pathlib import Path

from faker import Faker
from openpyxl import load_workbook

DATA_DIR = Path(__file__).resolve().parent.parent / "test_data"
fake = Faker("en_IN")


def unique_isbn() -> str:
    return "978" + "".join(random.choices("0123456789", k=10))


def book_payload(**overrides) -> dict:
    """Valid random book; override any field: book_payload(price=0)."""
    payload = {
        "title": fake.sentence(nb_words=4).rstrip("."),
        "author": fake.name(),
        "isbn": unique_isbn(),
        "price": round(random.uniform(99, 1999), 2),
        "stock": random.randint(1, 500),
    }
    payload.update(overrides)
    return payload


def _cast(value: str):
    """CSV/Excel cells arrive as text; turn them into the JSON type they describe."""
    if value is None:
        return None
    if isinstance(value, (int, float)):
        return value
    v = str(value).strip()
    if v.startswith("json:"):  # json:"123" -> the string "123", json:true -> True
        return json.loads(v[5:])
    if v.startswith("repeat:"):  # repeat:A:201 -> "AAA...A" (201 chars)
        _, char, count = v.split(":")
        return char * int(count)
    for caster in (int, float):
        try:
            return caster(v)
        except ValueError:
            pass
    return v


def load_csv(name: str) -> list[dict]:
    with open(DATA_DIR / name, newline="", encoding="utf-8") as f:
        return [{k: _cast(v) for k, v in row.items()} for row in csv.DictReader(f)]


def load_excel(name: str, sheet: str | None = None) -> list[dict]:
    wb = load_workbook(DATA_DIR / name, read_only=True, data_only=True)
    ws = wb[sheet] if sheet else wb.active
    rows = list(ws.iter_rows(values_only=True))
    header = [str(h) for h in rows[0]]
    return [{h: _cast(v) for h, v in zip(header, r)} for r in rows[1:] if any(c is not None for c in r)]
