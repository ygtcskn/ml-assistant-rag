import random
from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.text_cleaner import clean_book, is_broken

SAMPLES = 3                    # how many examples to print per kind of page end
STOPS = (".", "?", "!", ":")   # a line ending with one of these ends a sentence

def filled_lines(text):
    """The lines of a page that have text on them, without spaces around them."""
    return [line.strip() for line in text.split("\n") if line.strip()]


def end_kind(last):
    """How does a page end? broken / code / stop / goes on."""
    if is_broken(last):
        return "broken"
    if last == "```":
        return "code"
    if last.endswith(STOPS):
        return "stop"
    return "goes on"


def start_kind(first):
    """How does a page start? code / small letter / other."""
    if first == "```":
        return "code"
    if first[:1].islower():
        return "small letter"
    return "other"

random.seed(99)

for book in load_books():
    pages = clean_book(book)

    seams = Counter()   # (end kind, start kind) -> how many times
    examples = {}       # end kind -> list of example strings
    empty = 0           # seams next to a page with no text

    for page, next_page in zip(pages, pages[1:]):
        lines = filled_lines(page["text"])
        next_lines = filled_lines(next_page["text"])
        if not lines or not next_lines:
            empty += 1
            continue

        last = lines[-1]
        first = next_lines[0]
        end = end_kind(last)
        seams[(end, start_kind(first))] += 1
        examples.setdefault(end, []).append(
            f"{page['label']}: {last[-60:]!r} | {first[:60]!r}"
        )

    print(book["file"])
    print(f"    {len(pages)} pages, {empty} seams next to an empty page")
    for (end, start), count in seams.most_common():
        print(f"    ends {end:8} -> starts {start:13} {count}")
    for end, found in examples.items():
        print(f"    samples for '{end}' ({len(found)} seams):")
        for line in random.sample(found, min(SAMPLES, len(found))):
            print(f"        {line}")