import random
from collections import Counter

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books
from ml_assistant_rag.pdf_reader import text_lines, line_text

TOP = 10
SAMPLES = 2

random.seed(99)
for book in load_books():
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    whole = Counter()   # font -> lines written fully in this font
    mixed = Counter()   # font -> lines where this font is one of several
    examples = {}       # font -> lines written fully in this font
    for index in range(book["start_index"], book["end_index"] + 1):
        for y, spans in text_lines(doc[index]):
            fonts = {span["font"] for span in spans if span["text"].strip()}
            if len(fonts) == 1:
                font = fonts.pop()
                whole[font] += 1
                examples.setdefault(font, []).append(line_text(spans)[:60])
            else:
                for font in fonts:
                    mixed[font] += 1
    doc.close()

    print(book["file"])
    for font, count in whole.most_common(TOP):
        print(f"    {count:6} whole lines, {mixed[font]:5} mixed  {font}")
        for line in random.sample(examples[font], min(SAMPLES, len(examples[font]))):
            print(f"               {line!r}")