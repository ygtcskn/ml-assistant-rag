import random
import re
from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages
from ml_assistant_rag.text_cleaner import normalize_unicode, remove_headers_footers

CAPTION_WORDS = ("Figure", "Table", "Fig", "Tab")
SAMPLES = 5

def caption_shape(line):
    """The first two words of a caption, with every number turned into N."""
    first_two = " ".join(line.split()[:2])
    return re.sub(r"\d+", "N", first_two)

random.seed(99)
for book in load_books():
    shapes = Counter()
    found = [] # (page label, line before, caption line, line after)
    for page in read_pages(book):
        text = normalize_unicode(page["text"])
        lines = remove_headers_footers(text, page["label"], book["publisher"]).split("\n")
        for i, line in enumerate(lines):
            if line.strip().startswith(CAPTION_WORDS):
                shapes[caption_shape(line)] += 1
                before = lines[i - 1] if i > 0 else ""
                after = lines[i + 1] if i + 1 < len(lines) else ""
                found.append((page["label"], before, line, after))

    print(book["file"])
    print(f"    {len(found)} lines start with {CAPTION_WORDS}")
    print("    most common beginnings:")
    for shape, count in shapes.most_common(10):
        print(f"    {count:5} {shape!r}")
    print("    samples (line before / caption / line after):")
    for label, before, line, after in random.sample(found, min(SAMPLES, len(found))):
        print(f"    page {label!r}")
        print(f"        before:  {before!r}")
        print(f"        caption: {line!r}")
        print(f"        after:   {after!r}")