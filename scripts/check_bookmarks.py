from pathlib import Path
import pymupdf

BOOKS_DIR = Path("data/books")
MAX_LEVEL = 3

def show_bookmarks(pdf_path):
    """Print a list of bookmarks in a PDF."""
    doc = pymupdf.open(pdf_path)
    toc = doc.get_toc()

    print(f"=== {pdf_path.name} ({len(toc)} bookmarks) ===")
    for level, title, page in toc:
        if level <= MAX_LEVEL:
            indent = "  " * (level - 1)
            print(f"{indent}index {page - 1:>4} {title}")

    print()

    doc.close()

for pdf_path in sorted(BOOKS_DIR.glob("*.pdf")):
    show_bookmarks(pdf_path)