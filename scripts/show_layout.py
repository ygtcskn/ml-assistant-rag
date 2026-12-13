import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books
from ml_assistant_rag.pdf_reader import text_lines, line_text

INDEX = 82
MAX_LINES = 30

for book in load_books():
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    page = doc[INDEX]
    print(f"=== {book['file']}: index {INDEX} ===")
    print("       y    gap   left  right  height  text")
    previous_y = None
    for y, spans in text_lines(page)[:MAX_LINES]:
        left = spans[0]["bbox"][0]
        right = spans[-1]["bbox"][2]
        height = max(span["bbox"][3] for span in spans) - y
        gap = y - previous_y if previous_y is not None else 0
        print(f"  {y:6.1f} {gap:6.1f} {left:6.1f} {right:6.1f} {height:6.1f}  {line_text(spans)[:50]!r}")
        previous_y = y
    doc.close()