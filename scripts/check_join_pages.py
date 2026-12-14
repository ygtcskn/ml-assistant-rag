from ml_assistant_rag.config import load_books
from ml_assistant_rag.text_cleaner import clean_book, count_lines, join_pages

for book in load_books():
    pages = clean_book(book)
    text, starts = join_pages(pages)
    by_index = {page["index"]: page for page in pages}

    # Does every page's text really begin at its position?
    wrong = []
    for position, index, label in starts:
        if not text.startswith(by_index[index]["text"], position):
            wrong.append(label)

    # Do the positions only go up?
    positions = [position for position, index, label in starts]
    in_order = positions == sorted(positions)

    # Did any lines get lost or added?
    lines_before = sum(count_lines(p["text"]) + count_lines(p["footnotes"]) for p in pages)

    # Show the join at a page in the middle of the book
    middle_position, middle_index, middle_label = starts[len(starts) // 2]

    print(book["file"])
    print(f"    {len(pages)} pages, {len(starts)} with a start, {len(text):,} characters")
    print(f"    lines with text: {lines_before} in the pages, {count_lines(text)} in the joined text")
    print(f"    positions in order: {in_order}, pages not found at their position: {wrong}")
    print(f"    around the start of page {middle_label!r}:")
    print(f"        {text[middle_position - 80:middle_position]!r}")
    print(f"        ^ page {middle_label} starts here")
    print(f"        {text[middle_position:middle_position + 80]!r}")