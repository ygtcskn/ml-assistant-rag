import random
import statistics

from ml_assistant_rag.chunker import MAX_TOKENS, chunk_book
from ml_assistant_rag.config import load_books
from ml_assistant_rag.processed_books import load_joined_book

SAMPLES = 2

random.seed(99)

for book in load_books():
    text, starts = load_joined_book(book)
    chunks = chunk_book(text, starts)

    tokens = [chunk["tokens"] for chunk in chunks]
    words = [chunk["words"] for chunk in chunks]
    too_big = [chunk for chunk in chunks if chunk["tokens"] > MAX_TOKENS]
    small = [chunk for chunk in chunks if chunk["words"] < 100]
    two_pages = [chunk for chunk in chunks if chunk["first_page"] != chunk["last_page"]]
    fences_added = [chunk for chunk in chunks if chunk["text"] != text[chunk["start"]:chunk["end"]]]
    odd_fences = [chunk for chunk in chunks
                  if sum(line.strip() == "```" for line in chunk["text"].split("\n")) % 2]

    # Do the chunks cover the whole book, in order, with nothing lost?
    in_order = all(a["end"] <= b["start"] for a, b in zip(chunks, chunks[1:]))
    only_spaces_between = all(not text[a["end"]:b["start"]].strip() for a, b in zip(chunks, chunks[1:]))
    every_word_kept = sum(words) == len(text.split())

    print(book["file"])
    print(f"    {len(chunks)} chunks, tokens: median {statistics.median(tokens)}, largest {max(tokens)}; "
          f"words: median {statistics.median(words)}, smallest {min(words)}")
    print(f"    over {MAX_TOKENS} tokens: {len(too_big)}, under 100 words: {len(small)}, "
          f"over a page break: {len(two_pages)}")
    print(f"    chunks with added fences: {len(fences_added)}, chunks with an odd number of fences: {len(odd_fences)}")
    print(f"    in order: {in_order}, only spaces between chunks: {only_spaces_between}, "
          f"every word kept: {every_word_kept}")
    for chunk in too_big:
        print(f"        too big: pages {chunk['first_page']}-{chunk['last_page']}, "
              f"{chunk['tokens']} tokens: {chunk['text'][:60]!r}")
    for chunk in random.sample(chunks, SAMPLES):
        print(f"    --- pages {chunk['first_page']}-{chunk['last_page']}, "
              f"{chunk['words']} words, {chunk['tokens']} tokens ---")
        print(f"    {chunk['text'][:300]!r}")