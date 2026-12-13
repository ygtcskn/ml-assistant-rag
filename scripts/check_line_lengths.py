from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.text_cleaner import clean_book

STOPS = ".:?!"
STEP = 10  # group lengths in steps of 10 characters

for book in load_books():
    letter = Counter()      # lines that end with a letter (middle of a sentence)
    stop = Counter()        # lines that end with . : ? !
    stop_space = Counter()  # ... and had a space after it (Chollet: paragraph goes on)
    for page in clean_book(book):
        lines = [line for line in page["text"].split("\n") if line.strip()]
        for raw in lines[:-1]:
            line = raw.rstrip()
            group = len(line) // STEP * STEP
            if line[-1].isalpha():
                letter[group] += 1
            elif line[-1] in STOPS:
                stop[group] += 1
                if raw != line:
                    stop_space[group] += 1

    print(book["file"])
    print("    length    letter  . : ? !  of which + space")
    for group in sorted(set(letter) | set(stop)):
        print(f"    {group:3}-{group + STEP - 1:<3} {letter[group]:8} {stop[group]:8} {stop_space[group]:8}")