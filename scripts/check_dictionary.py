from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages
from ml_assistant_rag.text_cleaner import normalize_unicode

BOOK = "dixon"
PUNCTUATION = ".,;:!?()[]{}\"'"

for b in load_books():
    if b["file"].startswith(BOOK):
        book = b

texts = [normalize_unicode(page["text"]) for page in read_pages(book)]

# The dictionary, every word in the book:

words = Counter()
for text in texts:
    previous_line = ""
    for line in text.split("\n"):
        line_words = line.split()
        if previous_line.rstrip().endswith("-"):
            line_words = line_words[1:]  # ① skip the second half of a broken word
        for word in line_words:
            words[word.strip(PUNCTUATION).lower()] += 1
        previous_line = line

# Sort every line end break into a group

groups = {
    "join": Counter(),
    "keep": Counter(),
    "both": Counter(),
    "neither, halves are words -> keep": Counter(),
    "neither, halves are not words -> join": Counter(),
}

for text in texts:
    lines = text.split("\n")
    for line, next_line in zip(lines, lines[1:]):
        line = line.rstrip()
        if not line.endswith("-") or not next_line.strip():
            continue

        left = line.split()[-1].strip(PUNCTUATION)[:-1]
        right = next_line.split()[0].strip(PUNCTUATION)
        if not left or not right:
            continue

        joined = (left + right).lower()
        hyphenated = (left + "-" + right).lower()
        pair = f"{left}- | {right}"

        if words[joined] > 0 and words[hyphenated] > 0:
            group = "both"
            pair = f"{pair}   (joined {words[joined]}x, hyphenated {words[hyphenated]}x)"  # ②
        elif words[joined] > 0:
            group = "join"
        elif words[hyphenated] > 0:
            group = "keep"
        elif words[left.lower()] > 0 and words[right.lower()] > 0:  # ③
            group = "neither, halves are words -> keep"
        else:
            group = "neither, halves are not words -> join"

        groups[group][pair] += 1

# 3. Show the result
for group, pairs in groups.items():
    limit = 10 if group in ("join", "keep") else 30
    print(f"{group}: {sum(pairs.values())} breaks")
    for pair, count in pairs.most_common(limit):
        print(f"    {count:4}  {pair}")