import random
from collections import Counter
import re

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books
from ml_assistant_rag.pdf_reader import footnote_area

EXAMPLES = 8
BOTTOM = 0.75  # a footnote's first line is in the lowest quarter of the page
FOOTNOTE_START = re.compile(r"\d{1,2}\s*[A-Za-z“\"(]")
MISSED_EXAMPLES = 40

def styled_lines(page):
    """Every line with text on the page, as (y, size, font, text)."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [span for span in line["spans"] if span["text"].strip()]
            if not spans:
                continue
            biggest = max(spans, key=lambda span: span["size"])
            text = "".join(span["text"] for span in line["spans"])
            lines.append((line["bbox"][1], round(biggest["size"], 1), biggest["font"], text))
    return lines


random.seed(99)
for book in load_books():
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    inside = []  # (label, y, size, font, text) for lines in a footnote area
    outside_low = []  # the same, for lines outside the areas in the lowest quarter
    for index in range(book["start_index"], book["end_index"] + 1):
        page = doc[index]
        height = page.rect.height
        area = footnote_area(page, book["footnote_line"])
        for y, size, font, text in styled_lines(page):
            line = (page.get_label(), y, size, font, text)
            if area is not None and area[0] < y < area[1]:
                inside.append(line)
            elif y > height * BOTTOM:
                outside_low.append(line)
    doc.close()


    styles = Counter((size, font) for label, y, size, font, text in inside)
    footnote_style = styles.most_common(1)[0][0]
    missed = [line for line in outside_low
              if (line[2], line[3]) == footnote_style and FOOTNOTE_START.match(line[4].strip())]
    strange = [line for line in inside if (line[2], line[3]) != footnote_style]

    print(book["file"])
    print(f"    {len(inside)} lines inside footnote areas, most common styles:")
    for (size, font), count in styles.most_common(3):
        print(f"        {count:5}  {size:4.1f}  {font}")
    print(f"    footnote style outside the areas (missed?): {len(missed)} lines")
    for label, y, size, font, text in random.sample(missed, min(EXAMPLES, len(missed))):
        print(f"        page {label!r}, y={y:5.0f}: {text[:60]!r}")
    print(f"    other styles inside the areas (wrong?): {len(strange)} lines")
    for label, y, size, font, text in random.sample(strange, min(EXAMPLES, len(strange))):
        print(f"        page {label!r}, {size:4.1f} {font}: {text[:60]!r}")
    print(f"    possible missed footnotes (footnote style, low on the page, starts with a number): {len(missed)}")
    for label, y, size, font, text in random.sample(missed, min(MISSED_EXAMPLES, len(missed))):
        print(f"        page {label!r}, y={y:5.0f}: {text[:70]!r}")