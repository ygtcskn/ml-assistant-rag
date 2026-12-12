from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages
from ml_assistant_rag.text_cleaner import normalize_unicode

HYPHENS = ("-", "\u2010", "\xad") # the normal hyphen, and the special one Huyen uses. And, Chollets soft hyphen

for book in load_books():
    breaks = {kind: Counter() for kind in HYPHENS}

    for page in read_pages(book):
        lines = normalize_unicode(page["text"]).split("\n")

        for line, next_line in zip(lines, lines[1:]):
            line = line.rstrip()
            if line.endswith(HYPHENS) and next_line.strip():
                kind = line[-1]
                last_word = line.split()[-1]
                first_word = next_line.split()[0]
                breaks[kind][f"{last_word} | {first_word}"] += 1

    print(book["file"])
    for kind, pairs in breaks.items():
        if pairs:
            print(f"    {kind!r}: {sum(pairs.values())} line-end hyphens")
            for pair, count in pairs.most_common(15):
                print(f"        {count:4} {pair}")
