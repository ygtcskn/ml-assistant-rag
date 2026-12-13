import random

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books
from ml_assistant_rag.pdf_reader import text_lines, line_text

PARAGRAPH_GAP = 15  # Chollet, O'Reilly: more space than between normal lines (12.5-13.6)
INDENT = (63, 68)   # Springer: the first line is pushed in from 54 to about 66
SAMPLES = 8

def is_paragraph_start(gap, left, text, before, publisher):
    """Does this line start a new paragraph? (rule to test)"""
    if publisher == "springer":
        pushed_in = INDENT[0] <= left <= INDENT[1]
        return (gap >= PARAGRAPH_GAP or pushed_in) and not text[:1].islower()
    if publisher == "manning":
        return gap >= PARAGRAPH_GAP or before.endswith((".", "?", "!"))
    return gap >= PARAGRAPH_GAP


def show(title, found):
    """Print how many starts were found, and a few random ones."""
    print(f"    {title}: {len(found)}")
    for label, before, text, gap, left in random.sample(found, min(SAMPLES, len(found))):
        print(f"        p.{label:>4}  gap {gap:5.1f}  left {left:5.1f}  {before!r} | {text!r}")


random.seed(42)
for book in load_books():
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    starts = []      # (label, end of the line before, start of this line, gap, left)
    lines_seen = 0
    after_space = []  # starts right after a line that ended with a space
    lowercase = []  # starts that begin with a small letter
    small_gap = []    # starts with a normal gap: Chollet's new rule, Dixon's indent
    for index in range(book["start_index"], book["end_index"] + 1):
        page = doc[index]
        previous = None  # (y, text) of the line before
        for y, spans in text_lines(page):
            text = line_text(spans)
            left = spans[0]["bbox"][0]
            lines_seen += 1
            if previous is not None:
                gap = y - previous[0]
                if is_paragraph_start(gap, left, text, previous[1], book["publisher"]):
                    start = (page.get_label(), previous[1][-30:], text[:40], gap, left)
                    starts.append(start)
                    if previous[1].endswith(" "):
                        after_space.append(start)
                    if text[:1].islower():
                        lowercase.append(start)
                    if gap < PARAGRAPH_GAP:
                        small_gap.append(start)
            previous = (y, text)
    doc.close()

    print(book["file"])
    print(f"    {lines_seen} lines")
    show("paragraph starts", starts)
    show("right after a line ending with a space", after_space)
    show("starting with a small letter", lowercase)
    show("starts with a small gap", small_gap)