import random
import re

from ml_assistant_rag.config import load_books
from ml_assistant_rag.text_cleaner import clean_book

CAPTION = re.compile(r"(Figure|Fig\.|Table)\s+[A-Z]?\d+[.\-]\d+")
LONG = 300   # words: about one chunk
SAMPLES = 3

random.seed(7)
for book in load_books():
    paragraphs = []  # (page label, paragraph text)
    for page in clean_book(book):
        for paragraph in page["text"].split("\n\n"):
            if paragraph.strip():
                paragraphs.append((page["label"], paragraph))

    sizes = sorted(len(paragraph.split()) for label, paragraph in paragraphs)
    caption_first = []   # caption-looking line that starts a paragraph
    caption_inside = []  # caption-looking line inside a paragraph
    for label, paragraph in paragraphs:
        lines = paragraph.split("\n")
        for i, line in enumerate(lines):
            if CAPTION.match(line):
                if i == 0:
                    caption_first.append((label, line[:50]))
                else:
                    caption_inside.append((label, lines[i - 1][-30:], line[:40]))

    print(book["file"])
    print(f"    {len(paragraphs)} paragraphs, words: middle {sizes[len(sizes) // 2]}, "
          f"longest {sizes[-1]}, over {LONG}: {sum(size > LONG for size in sizes)}")
    print(f"    caption-looking lines: {len(caption_first)} start a paragraph, "
          f"{len(caption_inside)} inside one")
    for label, before, line in random.sample(caption_inside, min(SAMPLES, len(caption_inside))):
        print(f"        p.{label:>4}  {before!r} | {line!r}")
    print("    random paragraphs:")
    for label, paragraph in random.sample(paragraphs, SAMPLES):
        print(f"      --- p.{label}")
        for line in paragraph.split("\n")[:5]:
            print(f"        {line[:80]!r}")