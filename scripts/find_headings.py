from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.headings import find_headings
from ml_assistant_rag.processed_books import load_joined_book

SHOW = 5   # examples to print for each kind of match

for book in load_books():
    text, starts = load_joined_book(book)
    results = find_headings(book, text, starts)

    print(book["file"])
    for kind in ("chapter", "section"):
        counts = Counter(how for k, title, index, position, how in results if k == kind)
        print(f"    {kind}s: {sum(counts.values())} "
              f"({', '.join(f'{how}: {n}' for how, n in counts.most_common())})")
    for how in ("not found", "two paragraphs", "start of a paragraph"):
        examples = [r for r in results if r[4] == how]
        for kind, title, index, position, _ in examples[:SHOW]:
            print(f"        {how}: {kind} {title!r} (index {index})")