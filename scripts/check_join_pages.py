from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.text_cleaner import (
    PAGE_BREAK, clean_book, count_lines, find_broken_lines, is_broken, join_pages, page_seam,  # CHANGED
)

for book in load_books():
    pages = clean_book(book)
    text, starts = join_pages(pages)
    by_index = {page["index"]: page for page in pages}

    # Does every page begin at its position? (its first paragraph, maybe without its fence or leading spaces)
    wrong = []
    for position, index, label in starts:
        head = by_index[index]["text"].partition(PAGE_BREAK)[0]
        candidates = (head, head.removeprefix("```\n"), head.lstrip())   # CHANGED
        if not any(text.startswith(c, position) for c in candidates):    # CHANGED
            wrong.append(label)

    # Do the positions only go up?
    positions = [position for position, index, label in starts]
    in_order = positions == sorted(positions)

    # How was each page break joined?
    seams = Counter(page_seam(a["text"], b["text"]) for a, b in zip(pages, pages[1:]))

    # NEW: page breaks inside a word (same paragraph, and the page ends with a broken word)
    broken_seams = 0
    for a, b in zip(pages, pages[1:]):
        if page_seam(a["text"], b["text"]) == "same paragraph" and is_broken(a["text"].rsplit("\n", 1)[-1]):
            broken_seams += 1

    # Did any lines get lost? The fences of joined listings go, and each joined word merges 2 lines.
    lines_before = sum(count_lines(p["text"]) + count_lines(p["footnotes"]) for p in pages)
    expected = lines_before - 2 * seams["same listing"] - broken_seams   # CHANGED

    # NEW: pages that now start in the middle of a line (= inside a joined word)
    mid_line = [(position, label) for position, index, label in starts
                if position > 0 and text[position - 1] != "\n"]

    # Show the join at a page in the middle of the book
    middle_position, middle_index, middle_label = starts[len(starts) // 2]

    print(book["file"])
    print(f"    {len(pages)} pages, {len(starts)} with a start, {len(text):,} characters")
    print(f"    page breaks: {dict(seams)}, inside a word: {broken_seams}")   # CHANGED
    print(f"    lines with text: {expected} expected, {count_lines(text)} in the joined text")
    print(f"    positions in order: {in_order}, pages not found at their position: {wrong}")
    print(f"    broken words left: {find_broken_lines([text])}")                # NEW
    print(f"    pages that start inside a word: {len(mid_line)}")               # NEW
    for position, label in mid_line:                                          # NEW
        print(f"        {label}: {text[position - 30:position]!r} | {text[position:position + 30]!r}")  # NEW
    print(f"    around the start of page {middle_label!r}:")
    print(f"        {text[middle_position - 80:middle_position]!r}")
    print(f"        ^ page {middle_label} starts here")
    print(f"        {text[middle_position:middle_position + 80]!r}")