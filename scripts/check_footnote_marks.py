import random
import re

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books
from ml_assistant_rag.pdf_reader import footnote_area

FOOTNOTE_NUMBER = re.compile(r"\s*(\d{1,2})\D")
EXAMPLES = 8
STRONG = (".", ",", ";", ":", "?", "!", "”", "’", '"')


def page_spans(page):
    """Every line on the page as (y, spans), keeping only spans with text."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            spans = [span for span in line["spans"] if span["text"].strip()]
            if spans:
                lines.append((line["bbox"][1], spans))
    return lines


def strength(before):
    """'strong' after a whole word or closing punctuation, 'weak' after ) or a digit, else None."""
    if before.endswith(STRONG):
        return "strong"
    if len(before) >= 2 and before[-1].isalpha() and before[-2].isalpha():
        return "strong"
    if before.endswith(")") or (before and before[-1].isdigit()):
        return "weak"
    return None


random.seed(99)
for book in load_books():
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    footnotes = 0
    marks = []      # (page label, text before, number) that pass all four rules
    rejected = []   # matching a footnote number, but failing "raised" or "after a word"
    unmatched = []  # no footnote with that number on the page
    kept = []       # candidates we keep on purpose: several for one footnote, no clear winner
    for index in range(book["start_index"], book["end_index"] + 1):
        page = doc[index]
        area = footnote_area(page, book["footnote_line"])
        lines = page_spans(page)

        numbers = set()
        if area is not None:
            for y, spans in lines:
                if area[0] < y < area[1]:
                    text = "".join(span["text"] for span in spans)
                    found = FOOTNOTE_NUMBER.match(text)
                    if found:
                        numbers.add(found.group(1))
        footnotes += len(numbers)

        candidates = []  # (number, strength, example) on this page
        for y, spans in lines:
            if area is not None and area[0] < y < area[1]:
                continue
            biggest = max(span["size"] for span in spans)
            for i, span in enumerate(spans):
                text = span["text"].strip()
                if text.isdigit() and len(text) <= 2 and span["size"] < biggest:
                    before = spans[i - 1]["text"][-15:] if i > 0 else ""
                    example = (page.get_label(), before, text)
                    kind = strength(before)
                    if text not in numbers:
                        unmatched.append(example)
                    elif span["flags"] & 1 and kind is not None:
                        candidates.append((text, kind, example))
                    else:
                        rejected.append(example)

        for number in numbers:
            mine = [c for c in candidates if c[0] == number]
            strong = [c for c in mine if c[1] == "strong"]
            if len(mine) == 1:
                chosen = mine
            elif len(strong) == 1:
                chosen = strong
            else:
                chosen = []
            for candidate in mine:
                if candidate in chosen:
                    marks.append(candidate[2])
                else:
                    kept.append(candidate[2])

    doc.close()

    print(book["file"])
    print(f"    footnotes found: {footnotes}")
    print(f"    marks (all four rules): {len(marks)}")
    for label, before, mark in random.sample(marks, min(EXAMPLES, len(marks))):
        print(f"        page {label!r}: {before!r} + {mark!r}")
    print(f"    matching a footnote number but rejected: {len(rejected)}")
    for label, before, mark in rejected[:30]:
        print(f"        page {label!r}: {before!r} + {mark!r}")
    print(f"    not matching any footnote: {len(unmatched)}")
    print(f"    kept on purpose (several candidates, no clear winner): {len(kept)}")
    for label, before, mark in kept:
        print(f"        page {label!r}: {before!r} + {mark!r}")