import random
from collections import Counter

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books
from ml_assistant_rag.pdf_reader import text_lines, line_text

BOOK = "chollet"
BIG_GAP = 15  # gaps of 15 or more already start a paragraph
STOPS = (".", ":", "?", "!")
TOP = 6
SAMPLES = 3

for b in load_books():
    if b["file"].startswith(BOOK):
        book = b

doc = pymupdf.open(BOOKS_DIR / book["file"])
counts = Counter()  # (kind, shift) -> how many lines
examples = {}       # (kind, shift) -> (label, end of line before, start of line)
for index in range(book["start_index"], book["end_index"] + 1):
    page = doc[index]
    lines = text_lines(page)
    lefts = Counter(round(spans[0]["bbox"][0]) for y, spans in lines)
    if not lefts:
        continue
    normal = lefts.most_common(1)[0][0]  # the left edge most lines on this page have
    for (y_before, spans_before), (y, spans) in zip(lines, lines[1:]):
        if not 0 < y - y_before < BIG_GAP:
            continue
        before = line_text(spans_before)
        if before.endswith(" "):
            kind = "goes on"
        elif before.rstrip()[-1:] in STOPS:
            kind = "ends"
        else:
            continue
        shift = round(spans[0]["bbox"][0]) - normal
        counts[(kind, shift)] += 1
        examples.setdefault((kind, shift), []).append(
            (page.get_label(), before[-30:], line_text(spans)[:40]))
doc.close()

random.seed(42)
for kind in ("ends", "goes on"):
    print(f"line before {kind}:")
    mine = [(shift, count) for (k, shift), count in counts.items() if k == kind]
    for shift, count in sorted(mine, key=lambda pair: -pair[1])[:TOP]:
        print(f"    shift {shift:+4}: {count:6}")
        for label, before, text in random.sample(examples[(kind, shift)],
                                                 min(SAMPLES, len(examples[(kind, shift)]))):
            print(f"        p.{label:>4}  {before!r} | {text!r}")