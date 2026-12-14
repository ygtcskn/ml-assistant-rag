import random
import statistics

from ml_assistant_rag.chunker import MAX_WORDS, chunk_book
from ml_assistant_rag.config import load_books
from ml_assistant_rag.processed_books import load_joined_book

SAMPLES = 2

random.seed(99)

for book in load_books():
    text, starts = load_joined_book(book)
    chunks = chunk_book(text, starts)

    sizes = [chunk["words"] for chunk in chunks]
    too_big = [chunk for chunk in chunks if chunk["words"] > MAX_WORDS]
    small = [chunk for chunk in chunks if chunk["words"] < 100]
    two_pages = [chunk for chunk in chunks if chunk["first_page"] != chunk["last_page"]]

    # Do the chunks cover the whole book, in order, with nothing lost?
    in_order = all(a["end"] <= b["start"] for a, b in zip(chunks, chunks[1:]))
    only_spaces_between = all(not text[a["end"]:b["start"]].strip() for a, b in zip(chunks, chunks[1:]))
    every_word_kept = sum(sizes) == len(text.split())

    print(book["file"])
    print(f"    {len(chunks)} chunks, median {statistics.median(sizes)} words, "
          f"smallest {min(sizes)}, largest {max(sizes)}")
    print(f"    over {MAX_WORDS}: {len(too_big)}, under 100: {len(small)}, over a page break: {len(two_pages)}")
    print(f"    in order: {in_order}, only spaces between chunks: {only_spaces_between}, "
          f"every word kept: {every_word_kept}")
    for chunk in random.sample(chunks, SAMPLES):
        print(f"    --- pages {chunk['first_page']}-{chunk['last_page']}, {chunk['words']} words ---")
        print(f"    {chunk['text'][:300]!r}")