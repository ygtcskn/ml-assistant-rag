import unicodedata
from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages

SOFT_HYPHENS = ("\xad", "\u2010")
ALL_HYPHENS = ("-",) + SOFT_HYPHENS

PUNCTUATION = ".,;:!?()[]{}\"'“”‘’"

def normalize_unicode(text):
    """Turn special characters like the 'fi' ligature into normal letters."""
    return unicodedata.normalize("NFKC", text)

def count_words(texts):
    """Count every word in a book, skipping the second halves of broken words."""
    words = Counter()
    for text in texts:
        previous_line = ""
        for line in text.split("\n"):
            line_words = line.split()
            if previous_line.rstrip().endswith(ALL_HYPHENS):
                line_words = line_words[1:]
            for word in line_words:
                words[word.strip(PUNCTUATION).lower()] += 1
            previous_line = line
    return words

def is_broken(line):
    """Does this line end with a hyphen right after a letter?"""
    return len(line) >= 2 and line[-1] in ALL_HYPHENS and line[-2].isalpha()

def should_join(left, right, words):
    """For a normal '-': join only if the book writes the whole word more often."""
    left_word = left.split()[-1].strip(PUNCTUATION)
    right_word = right.split()[0].strip(PUNCTUATION)
    joined = (left_word + right_word).lower()
    hyphenated = (left_word + "-" + right_word).lower()
    return words[joined] > words[hyphenated]

def join_broken_words(text, words):
    """Join words that the layout broke at a line end. Returns the next text."""
    result = []
    for line in text.split("\n"):
        previous = result[-1].rstrip() if result else ""
        if is_broken(previous) and line.strip():
            hyphen = previous[-1]
            left = previous[:-1]
            right = line.lstrip()
            if hyphen == "-" and not should_join(left, right, words):
                left = previous
            result[-1] = left + right
        else:
            result.append(line)
    return "\n".join(result)

def find_broken_lines(texts):
    """List every line that still ends with a broken word (Test)"""
    broken = []
    for text in texts:
        for line in text.split("\n"):
            if is_broken(line.rstrip()):
                broken.append(line)
    return broken

if __name__ == "__main__":
    for book in load_books():
        texts = [normalize_unicode(page["text"]) for page in read_pages(book)]
        words = count_words(texts)
        cleaned = [join_broken_words(text, words) for text in texts]
        before = find_broken_lines(texts)
        after = find_broken_lines(cleaned)
        print(book["file"])
        print(f"    line-end hyphens: {len(before)} before, {len(after)} after")
        for line in after[:3]:
            print(f"    still broken: {line[-40:]!r}")



