from collections import Counter

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books
from ml_assistant_rag.pdf_reader import text_lines, line_text

TOP = 10

for book in load_books():
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    gaps = Counter()
    lefts = Counter()
    examples = {}  # gap -> the first line we saw after that gap
    for index in range(book["start_index"], book["end_index"] + 1):
        previous_y = None
        for y, spans in text_lines(doc[index]):
            lefts[round(spans[0]["bbox"][0])] += 1
            if previous_y is not None:
                gap = round(y - previous_y, 1)
                if 0 < gap < 40:
                    gaps[gap] += 1
                    examples.setdefault(gap, line_text(spans)[:50])
            previous_y = y
    doc.close()

    print(book["file"])
    print("    most common gaps:")
    for gap, count in gaps.most_common(TOP):
        print(f"    {gap:6.1f} {count:7}  {examples[gap]!r}")
    print("    most common left edges:")
    for left, count in lefts.most_common(TOP):
        print(f"    {left:6} {count:7}")