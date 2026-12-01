"""Creates test_data/valid_books.xlsx (data-driven create tests read it).

Run:  python tools/generate_excel_data.py
"""
from pathlib import Path

from openpyxl import Workbook

ROWS = [
    ("case", "title", "author", "price", "stock"),
    ("min_price", "Clean Code", "Robert C. Martin", 0.01, 10),
    ("max_price", "The Pragmatic Programmer", "Andrew Hunt", 100000, 5),
    ("zero_stock", "Refactoring", "Martin Fowler", 499.0, 0),
    ("max_stock", "Lessons Learned in Software Testing", "Cem Kaner", 650.5, 10000),
    ("unicode_title", "Hindi Kahaniyan - हिंदी", "Premchand", 199, 25),
    ("single_char", "A", "B", 1, 1),
    ("title_200_chars", "T" * 200, "Long Title Author", 299, 3),
]

out = Path(__file__).resolve().parent.parent / "test_data" / "valid_books.xlsx"
wb = Workbook()
ws = wb.active
ws.title = "create_books"
for row in ROWS:
    ws.append(row)
wb.save(out)
print(f"wrote {out} ({len(ROWS) - 1} rows)")
