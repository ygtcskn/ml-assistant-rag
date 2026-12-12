from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages


def oreilly_footer_size(lines, label):
    """How many of the last lines are the footer? 3, 1, or 0 (no footer)."""
    if len(lines) >= 3:
        first, middle, last = [line.strip() for line in lines[-3:]]
        if middle == "|" and (first == label or last == label):
            return 3
    if lines and lines[-1].strip() == label:
        return 1
    return 0


for book in load_books():
    if book["publisher"] != "oreilly":
        continue

    sizes = Counter()
    misses = []
    for page in read_pages(book):
        lines = [line for line in page["text"].split("\n") if line.strip()]
        size = oreilly_footer_size(lines, page["label"])
        sizes[size] += 1
        if size == 0:
            misses.append((page["index"], page["label"], lines[-3:]))

    print(book["file"])
    print(f"    3-line footer: {sizes[3]} pages, 1-line footer: {sizes[1]}, no footer: {sizes[0]}")
    for index, label, last_lines in misses:
        print(f"        index {index}, label {label!r}: {last_lines!r}")