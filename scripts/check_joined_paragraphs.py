import bisect
import statistics

from ml_assistant_rag.config import load_books
from ml_assistant_rag.processed_books import load_joined_book
from ml_assistant_rag.text_cleaner import PAGE_BREAK

MAX_WORDS = 300   # chunk size: a paragraph longer than this can't fit in one chunk


for book in load_books():
    text, starts = load_joined_book(book)   # read the saved files from data/processed
    start_positions = [position for position, index, label in starts]

    paragraphs = []   # (page label, word count, paragraph text)
    position = 0      # where the current paragraph starts in the text
    for paragraph in text.split(PAGE_BREAK):
        if paragraph.strip():
            page = bisect.bisect_right(start_positions, position) - 1
            label = starts[page][2]
            paragraphs.append((label, len(paragraph.split()), paragraph))
        position += len(paragraph) + len(PAGE_BREAK)

    sizes = [words for label, words, paragraph in paragraphs]
    too_long = [p for p in paragraphs if p[1] > MAX_WORDS]

    print(book["file"])
    print(f"    {len(paragraphs)} paragraphs, median {statistics.median(sizes)} words, longest {max(sizes)}")
    print(f"    over {MAX_WORDS} words: {len(too_long)}")
    for label, words, paragraph in too_long:
        kind = "code" if paragraph.lstrip().startswith("```") else "text"
        print(f"        page {label}: {words} words, {kind}: {paragraph[:60]!r}")