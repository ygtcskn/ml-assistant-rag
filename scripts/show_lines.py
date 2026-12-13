import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books

PAGES = [("geron", 222), ("chollet", 341), ("dixon", 136)]  # labels 193, 318, 115 (the screenshots)
MAX_THICKNESS = 2  # a "line" is at most 2 points high
MIN_LENGTH = 20    # and at least 20 points long

books = {book["file"].split("_")[0]: book for book in load_books()}

for name, index in PAGES:
    book = books[name]
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    page = doc[index]
    print(f"=== {book['file']}: index {index}, label {page.get_label()!r}, "
          f"page {page.rect.width:.0f} wide, {page.rect.height:.0f} high ===")
    for drawing in page.get_drawings():
        box = drawing["rect"]
        if box.height <= MAX_THICKNESS and box.width >= MIN_LENGTH:
            print(f"    y={box.y0:6.1f}  from x={box.x0:6.1f} to x={box.x1:6.1f}  (length {box.width:5.1f})")
    doc.close()