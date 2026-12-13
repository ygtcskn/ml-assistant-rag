import random
import re
from collections import Counter
from ml_assistant_rag.config import load_books
from ml_assistant_rag.text_cleaner import clean_book

FOOTNOTE_START = re.compile(r"(\d{1,2})(\s+)(\S)")
EDGE = 5 # "top" = the first 5 lines of a page, "bottom" = the last 5
SAMPLES = 8


def position(i, lines):
    """Where on the page is line i: top, bottom or middle?"""
    if i < EDGE:
        return "top"
    if i >= len(lines) - EDGE:
        return "bottom"
    return "middle"

random.seed(99)
for book in load_books():
    kinds = Counter()
    found =[] # (page label, positiopn, line)
    for page in clean_book(book):
        lines = page["text"].split("\n")
        for i, line in enumerate(lines):
            match = FOOTNOTE_START.match(line)
            if match:
                seperator = match.group(2)
                capital = match.group(3)
                kinds[(position(i, lines), seperator, capital)] += 1
                found.append((page["label"], position(i, lines), line))

    print(book["file"])
    print(f"    {len(found)} lines start with a number")
    print("    most common kinds (position, separator, capital letter after it?):")
    for kind, count in kinds.most_common(10):
        print(f"    {count:5} {kind!r}")
    print("    samples:")
    for label, where, line in random.sample(found, min(SAMPLES, len(found))):
        print(f"    page {label!r} ({where}): {line[:80]!r}")