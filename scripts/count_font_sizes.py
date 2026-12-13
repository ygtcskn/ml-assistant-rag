import random
from collections import Counter, defaultdict

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books

BOTTOM = 0.75  # "at the bottom" = in the lowest quarter of the page


def page_lines(page):
    """Every line with text on a page, as (size, font, y, text)."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [span for span in line["spans"] if span["text"].strip()]
            if not spans:
                continue
            biggest = max(spans, key=lambda span: span["size"])
            text = "".join(span["text"] for span in line["spans"])
            lines.append((round(biggest["size"], 1), biggest["font"], line["bbox"][1], text))
    return lines


MIN_LINES = 10      # ignore very rare size/font combinations
BOTTOM_SHARE = 0.5  # only show combinations that are mostly at the bottom
EXAMPLES = 3

random.seed(99)
for book in load_books():
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    counts = Counter()
    at_bottom = Counter()
    examples = defaultdict(list)
    for index in range(book["start_index"], book["end_index"] + 1):
        page = doc[index]
        height = page.rect.height
        for size, font, y, text in page_lines(page):
            key = (size, font)
            counts[key] += 1
            if y > height * BOTTOM:
                at_bottom[key] += 1
            examples[key].append((page.get_label(), text))
    doc.close()

    print(book["file"])
    print("     size  lines  bottom  font")
    for (size, font), count in counts.most_common():
        share = at_bottom[(size, font)] / count
        if count < MIN_LINES or share < BOTTOM_SHARE:
            continue
        print(f"    {size:5.1f}  {count:5}  {share:5.0%}  {font}")
        for label, text in random.sample(examples[(size, font)], min(EXAMPLES, count)):
            print(f"            page {label!r}: {text[:60]!r}")