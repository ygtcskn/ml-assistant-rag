import random
from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.text_cleaner import clean_book

SAMPLES = 3

def line_ending(line):
    """How a line ends: 'space', '.', ':', '?', '!', 'letter', 'digit' or 'other'."""
    last = line[-1]
    if last.isspace():
        return "space"
    if last in ".:?!":
        return last
    if last.isalpha():
        return "letter"
    if last.isdigit():
        return "digit"
    return "other"

random.seed(42)
for book in load_books():
    endings = Counter()
    examples = {}  # ending -> the lines that end that way
    for page in clean_book(book):
        lines = [line for line in page["text"].split("\n") if line]
        for line in lines[:-1]:  # skip the last line: its paragraph may go on on the next page
            kind = line_ending(line)
            endings[kind] += 1
            examples.setdefault(kind, []).append(line)

    print(book["file"])
    for kind, count in endings.most_common():
        print(f"    {count:6} {kind!r}")
        for line in random.sample(examples[kind], min(SAMPLES, len(examples[kind]))):
            print(f"               {line[-50:]!r}")