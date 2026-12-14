from collections import Counter   # NEW

from ml_assistant_rag.config import load_books
from ml_assistant_rag.text_cleaner import (   # CHANGED
    PAGE_BREAK, clean_book, count_lines, join_pages, page_seam,
)

for book in load_books():
    pages = clean_book(book)
    text, starts = join_pages(pages)
    by_index = {page["index"]: page for page in pages}

    # Does every page begin at its position? (its first paragraph, with or without its fence)
    wrong = []
    for position, index, label in starts:
        head = by_index[index]["text"].partition(PAGE_BREAK)[0]   # CHANGED
        without_fence = head.removeprefix("```\n")                # NEW
        if not (text.startswith(head, position) or text.startswith(without_fence, position)):  # CHANGED
            wrong.append(label)

    # Do the positions only go up?
    positions = [position for position, index, label in starts]
    in_order = positions == sorted(positions)

    # How was each page break joined?
    seams = Counter(page_seam(a["text"], b["text"]) for a, b in zip(pages, pages[1:]))  # NEW

    # Did any lines get lost? Only the two fences of each joined listing should go.
    lines_before = sum(count_lines(p["text"]) + count_lines(p["footnotes"]) for p in pages)
    expected = lines_before - 2 * seams["same listing"]   # NEW

    # Show the join at a page in the middle of the book
    middle_position, middle_index, middle_label = starts[len(starts) // 2]

    print(book["file"])
    print(f"    {len(pages)} pages, {len(starts)} with a start, {len(text):,} characters")
    print(f"    page breaks: {dict(seams)}")   # NEW
    print(f"    lines with text: {expected} expected, {count_lines(text)} in the joined text")  # CHANGED
    print(f"    positions in order: {in_order}, pages not found at their position: {wrong}")
    print(f"    around the start of page {middle_label!r}:")
    print(f"        {text[middle_position - 80:middle_position]!r}")
    print(f"        ^ page {middle_label} starts here")
    print(f"        {text[middle_position:middle_position + 80]!r}")