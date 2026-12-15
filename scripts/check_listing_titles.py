from collections import Counter

from ml_assistant_rag.chunker import MAX_TOKENS, is_code, token_count
from ml_assistant_rag.config import load_books
from ml_assistant_rag.headings import paragraphs_with_positions
from ml_assistant_rag.processed_books import load_chunks, load_joined_book
from ml_assistant_rag.text_cleaner import PAGE_BREAK
from ml_assistant_rag.chunker import LISTING_TITLE, MAX_TOKENS, is_code, token_count   # CHANGED: LISTING_TITLE

SHOW = 3   # examples to print for each problem

for book in load_books():
    text, starts = load_joined_book(book)
    paragraphs = paragraphs_with_positions(text)
    chunk_ends = {chunk["end"] for chunk in load_chunks(book)}   # where the saved chunks end

    followed_by = Counter()
    not_code = []   # titles not followed by code
    split = []      # titles whose code starts the next chunk
    too_big = []    # title + code over the limit
    for (position, paragraph), (next_position, next_paragraph) in zip(paragraphs, paragraphs[1:]):
        if not LISTING_TITLE.match(paragraph):
            continue
        if not is_code(next_paragraph):
            followed_by["something else"] += 1
            not_code.append(paragraph)
            continue
        followed_by["code"] += 1
        if position + len(paragraph) in chunk_ends:   # a chunk ends right after the title
            split.append(paragraph)
        if token_count(paragraph + PAGE_BREAK + next_paragraph) > MAX_TOKENS:
            too_big.append(paragraph)

    print(book["file"])
    print(f"    listing titles: {sum(followed_by.values())} "
          f"({', '.join(f'followed by {what}: {n}' for what, n in followed_by.most_common())})")
    print(f"    title and code in different chunks now: {len(split)}, "
          f"title + code over {MAX_TOKENS} tokens: {len(too_big)}")
    for paragraph in not_code[:SHOW]:
        print(f"        followed by something else: {paragraph[:70]!r}")
    for paragraph in split[:SHOW]:
        print(f"        split: {paragraph[:70]!r}")
    for paragraph in too_big[:SHOW]:
        print(f"        too big: {paragraph[:70]!r}")