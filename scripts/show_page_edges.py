from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages

BOOK = "huyen"
INDEXES = [25, 26]  # Huyen's printed pages 2 and 3
FIRST = 3           # how many lines to show from the top
LAST = 4            # how many lines to show from the bottom

for b in load_books():
    if b["file"].startswith(BOOK):
        book = b

for page in read_pages(book):
    if page["index"] in INDEXES:
        lines = [line for line in page["text"].split("\n") if line.strip()]
        print(f"=== {book['file']}: index {page['index']}, label {page['label']!r} ===")
        print("first lines:")
        for line in lines[:FIRST]:
            print(f"    {line!r}")
        print("last lines:")
        for line in lines[-LAST:]:
            print(f"    {line!r}")