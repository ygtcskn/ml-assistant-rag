from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages

def manning_header_size(lines, label):
    """How many of the first lines are the header? 2, or 0(no header)."""
    if len(lines) >= 2 and lines[0].strip() == label:
        return 2
    return 0

for book in load_books():
    if book["publisher"] != "manning":
        continue

    print("    second lines seen only once:")
    for line, count in second_lines.items():
        if count == 1:
            print(f"        {line!r}")

    sizes = Counter()
    second_lines = Counter()
    misses = []
    for page in read_pages(book):
        lines = [line for line in page["text"].split("\n") if line.strip()]
        size = manning_header_size(lines, page["label"])
        sizes[size] += 1
        if size == 2:
            second_lines[lines[1].strip()] += 1
        else:
            misses.append((page["index"], page["label"], lines[:3]))

    print(book["file"])
    print(f"    2-line header: {sizes[2]} pages, no header: {sizes[0]}")
    print(f"    {len(second_lines)} different second lines, the most common:")
    for line, count in second_lines.most_common(10):
        print(f"    {count:4} {line!r}")
    print("    pages without header:")
    for index, label, first_lines in misses:
        print(f"    index {index}, label {label!r}: {first_lines!r}")