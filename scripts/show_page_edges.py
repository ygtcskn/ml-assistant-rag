from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages

BOOK = "dixon"
INDEXES = [103]
FIRST = 6
LAST = 6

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
        print("page number and © lines:")
        for i, line in enumerate(lines):
            if line.strip() == page["label"] or line.strip().startswith("\u00a9"):
                print(f"    line {i + 1} of {len(lines)}: {line!r}")
        print(f"footnotes: {page['footnotes']!r}")