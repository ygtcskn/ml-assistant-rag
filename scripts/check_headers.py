from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages

def manning_header_size(lines, label):
    """How many of the first lines are the header? 2, or 0(no header)."""
    if len(lines) >= 2 and lines[0].strip() == label:
        return 2
    return 0


def springer_header_size(lines, label):
    """How many of the first lines are the header? 3, 2, or 0 (no header)."""
    first_lines = [line.strip() for line in lines[:3]]
    if label not in first_lines:
        return 0
    if first_lines[0] == label:
        return 3  # even page: label, chapter number, chapter title
    return first_lines.index(label) + 1  # odd page: everything up to the label


def springer_footer_size(lines, label):
    """Is there a 4-line copyright footer at the end? 4, or 0."""
    if len(lines) >= 4 and lines[-1].strip() == label and lines[-4].strip().startswith("\u00a9"):
        return 4
    return 0


# for book in load_books():
#     if book["publisher"] != "manning":
#         continue
#
#     print("    second lines seen only once:")
#     for line, count in second_lines.items():
#         if count == 1:
#             print(f"        {line!r}")
#
#     sizes = Counter()
#     second_lines = Counter()
#     misses = []
#     for page in read_pages(book):
#         lines = [line for line in page["text"].split("\n") if line.strip()]
#         size = manning_header_size(lines, page["label"])
#         sizes[size] += 1
#         if size == 2:
#             second_lines[lines[1].strip()] += 1
#         else:
#             misses.append((page["index"], page["label"], lines[:3]))
#
#     print(book["file"])
#     print(f"    2-line header: {sizes[2]} pages, no header: {sizes[0]}")
#     print(f"    {len(second_lines)} different second lines, the most common:")
#     for line, count in second_lines.most_common(10):
#         print(f"    {count:4} {line!r}")
#     print("    pages without header:")
#     for index, label, first_lines in misses:
#         print(f"    index {index}, label {label!r}: {first_lines!r}")
#

for book in load_books():
    if book["publisher"] != "springer":
        continue

header_sizes = Counter()
footer_sizes = Counter()
header_texts = Counter()
misses = []

    for page in read_pages(book):
        lines =  [line for line in page["text"].split("\n") if line.strip()]
        label = page["label"]
        header = springer_header_size(lines, label)
        footer = springer_footer_size(lines, label)
        header_sizes[header] += 1
        footer_sizes[footer] += 1
        if header > 0:
            parts = [line.strip() for line in lines[:header] if line.strip() != label]
            header_texts[" / ".join(parts)] += 1
        if header == 0 and footer == 0:
            misses.append((page["index"], label, lines[:3], lines[-2:]))

    print(book["file"])
    print(f"    header sizes: {dict(header_sizes)}")
    print(f"    footer sizes: {dict(footer_sizes)}")
    print("    pages with neither a header nor a footer:")
    for index, label, first_lines, last_lines in misses:
        print(f"    index {index}, label {label!r}: {first_lines!r} ... {last_lines!r}")
    print("    header texts seen only once:")
    for text, count in header_texts.items():
            if count == 1:
                print(f"    {text!r}")