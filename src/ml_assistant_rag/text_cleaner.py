import unicodedata
from collections import Counter
import random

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

def oreilly_footer_size(lines, label):
    """How many of the last lines are the OReilly footer? 3, 1, or 0."""
    if len(lines) >=3:
        first, middle, last = [line.strip() for line in lines[-3:]]
        if middle == "|" and (first == label or last == label):
            return 3
    if lines and lines[-1].strip() == label:
        return 1
    return 0

def manning_header_size(lines, label):
    """How many of the first lins are the Manning header? 2, or 0."""
    if len(lines) >= 2 and lines[0].strip() == label:
        return 2
    return 0

def springer_header_size(lines, label):
    """How many of the first lines are the Springer header? 3, 2, or 0."""
    first_lines = [line.strip() for line in lines[:3]]
    if label not in first_lines:
        return 0
    if first_lines[0] == label:
        return 3
    return first_lines.index(label) + 1

def springer_footer_size(lines, label):
    """Is there a 4-line copyright footer at the end? 4, or 0."""
    if len(lines) >= 4 and lines[-1].strip() == label and lines[-4].strip().startswith("\u00a9"):
        return 4
    return 0

def count_lines(text):
    """How many lines with text does this page have? (Test)"""
    return len([line for line in text.split("\n") if line.strip()])

def remove_headers_footers(text, label, publisher):
    """Remove the page's header and footer, using the rule for its publisher."""
    lines = [line for line in text.split("\n") if line.strip()]
    if publisher == "oreilly":
        header, footer = 0, oreilly_footer_size(lines, label)
    elif publisher == "manning":
        header, footer = manning_header_size(lines, label), 0
    elif publisher == "springer":
        header, footer = springer_header_size(lines, label), springer_footer_size(lines, label)
    else:
        raise ValueError(f"No header/footer rule for publisher {publisher!r}")
    return "\n".join(lines[header:len(lines) - footer])

def clean_book(book):
    """Read and clean all content pages of one book. Returns a list of {index, label, text}."""
    pages = read_pages(book)

    texts = []
    for page in pages:
        text = normalize_unicode(page["text"])
        text = remove_headers_footers(text, page["label"], book["publisher"])
        texts.append(text)

    words = count_words(texts)

    cleaned = []
    for page, text in zip(pages, texts):
        cleaned.append({
            "index": page["index"],
            "label": page["label"],
            "text": join_broken_words(text, words),
        })
    return cleaned


if __name__ == "__main__":
    for book in load_books():
        pages = clean_book(book)
        texts = [page["text"] for page in pages]

        label_left = []
        for n, page in enumerate(pages):
            lines = page["text"].split("\n")
            for i, line in enumerate(lines):
                if is_broken(line.rstrip()):
                    where = "LAST line" if i == len(lines) - 1 else f"line {i + 1} of {len(lines)}"
                    next_page = pages[n + 1]["text"].split("\n")[0] if n + 1 < len(pages) else ""
                    print(f"    broken on page {page['label']!r} ({where}): {line[-40:]!r}")
                    print(f"        next page starts: {next_page[:40]!r}")

        for page in pages:
            lines = page["text"].split("\n")
            if lines[0].strip() == page["label"] or lines[-1].strip() == page["label"]:
                label_left.append(page["label"])

        middle = pages[len(pages) // 2]
        print(book["file"])
        print(f"    {len(pages)} pages, {sum(count_lines(text) for text in texts)} lines")
        print(f"    lines still ending in a broken word: {len(find_broken_lines(texts))}")
        print(f"    pages that still start or end with their page number: {label_left}")
        print(f"    page {middle['label']!r} starts: {middle['text'].split(chr(10))[:3]!r}")