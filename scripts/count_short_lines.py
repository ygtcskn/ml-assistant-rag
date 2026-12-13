from collections import Counter, defaultdict

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books

MAX_THICKNESS = 2  # a "line" is at most 2 points high
MIN_LENGTH = 20    # and at least 20 points long
BOTTOM = 0.75      # "at the bottom" = in the lowest quarter of the page
TOP_LENGTHS = 10


def flat_lines(page):
    """Every flat, horizontal drawn line on a page, as (length, y)."""
    lines = []
    for drawing in page.get_drawings():
        box = drawing["rect"]
        if box.height <= MAX_THICKNESS and box.width >= MIN_LENGTH:
            lines.append((round(box.width), box.y0))
    return lines


def first_text_below(page, y):
    """The first line of text below height y on the page."""
    best = None
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"])
            top = line["bbox"][1]
            if text.strip() and top > y and (best is None or top < best[0]):
                best = (top, text)
    return best[1] if best else ""


for book in load_books():
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    counts = Counter()
    at_bottom = Counter()
    pages_with = defaultdict(set)
    odd = []  # (page label, y, page height, first text below the line)
    for index in range(book["start_index"], book["end_index"] + 1):
        page = doc[index]
        height = page.rect.height
        lines = flat_lines(page)
        for length, y in lines:
            counts[length] += 1
            if y > height * BOTTOM:
                at_bottom[length] += 1
            pages_with[length].add(page.get_label())

        rules = [y for length, y in lines if length == book["footnote_line"]]
        if len(rules) >= 2 or any(y <= height * BOTTOM for y in rules):
            for y in rules:
                odd.append((page.get_label(), y, height, first_text_below(page, y)))
    doc.close()

    print(book["file"])
    print("    length  lines  pages  bottom  example pages")
    for length, count in counts.most_common(TOP_LENGTHS):
        share = at_bottom[length] / count
        example_pages = sorted(pages_with[length], key=int)[:5]
        print(f"    {length:6}  {count:5}  {len(pages_with[length]):5}  {share:5.0%}  {example_pages}")
    print(f"    odd footnote lines (length {book['footnote_line']}):")
    for label, y, height, text in odd:
        print(f"        page {label!r}, y={y:6.1f} of {height:.0f}: below it {text[:60]!r}")

    print(book["file"])
    print("    length  lines  pages  bottom  example pages")
    for length, count in counts.most_common(TOP_LENGTHS):
        share = at_bottom[length] / count
        example_pages = sorted(pages_with[length], key=int)[:5]
        print(f"    {length:6}  {count:5}  {len(pages_with[length]):5}  {share:5.0%}  {example_pages}")