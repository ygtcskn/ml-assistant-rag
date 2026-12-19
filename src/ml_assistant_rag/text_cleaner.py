import unicodedata
from collections import Counter
import random

from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages

SOFT_HYPHENS = ("\xad", "\u2010")
ALL_HYPHENS = ("-",) + SOFT_HYPHENS

PUNCTUATION = ".,;:!?()[]{}\"'“”‘’"

PAGE_BREAK = "\n\n" # two space between pages.
SENTENCE_ENDS = (".", "!", "?", ":")
FENCE = "```"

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
        if is_broken(previous) and not line.strip():
            continue  # a paragraph break can't fall inside a word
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
    """Remove the page's header and footer, using the rule for its publisher. Keeps paragraph breaks."""
    lines = text.split("\n")
    positions = [i for i, line in enumerate(lines) if line.strip()]  # where the lines with text are
    filled_lines = [lines[i] for i in positions]
    if publisher == "oreilly":
        header, footer = 0, oreilly_footer_size(filled_lines, label)
    elif publisher == "manning":
        header, footer = manning_header_size(filled_lines, label), 0
    elif publisher == "packt":
        # Reading order in this PDF is running title, then printed page number.
        header = 2 if len(filled_lines) >= 2 and filled_lines[1].strip() == label else 0
        footer = 0
    elif publisher == "springer":
        header, footer = springer_header_size(filled_lines, label), springer_footer_size(filled_lines, label)
    else:
        raise ValueError(f"No header/footer rule for publisher {publisher!r}")
    kept = positions[header:len(positions) - footer]
    if not kept:
        return ""
    return "\n".join(lines[kept[0]:kept[-1] + 1])

def clean_pages(pages, publisher):
    """Clean pages from read_pages. Returns a list of {index, label, text, footnotes}."""
    texts = []
    notes = []
    for page in pages:
        text = normalize_unicode(page["text"])
        texts.append(remove_headers_footers(text, page["label"], publisher))
        notes.append(normalize_unicode(page["footnotes"]))

    words = count_words(texts + notes)

    cleaned = []
    for page, text, note in zip(pages, texts, notes):
        cleaned.append({
            "index": page["index"],
            "label": page["label"],
            "text": join_broken_words(text, words),
            "footnotes": join_broken_words(note, words),
        })
    return cleaned


def clean_book(book):
    """Read and clean all content pages of one book. Returns a list of {index, label, text, footnotes}."""
    return clean_pages(read_pages(book), book["publisher"])

def join_pages(pages):
    """Join a book's cleaned pages into one text.

    Paragraphs and code listings that run over a page break are joined. A page's
    footnotes go after its last paragraph has ended (on the next page, if it runs on).
    Returns (text, starts). starts has one (position, index, label) per page.
    """
    words = count_words([p["text"] for p in pages] + [p["footnotes"] for p in pages])
    text = ""
    starts = []
    waiting = []    # footnotes that wait for their paragraph to end
    previous = ""   # the text of the page before
    for page in pages:
        if not page["text"].strip() and not page["footnotes"].strip():
            previous = ""
            continue  # nothing on this page, so it gets no start

        seam = page_seam(previous, page["text"])
        head, _, rest = page["text"].partition(PAGE_BREAK)  # first paragraph, and the rest

        if seam == "same listing":
            text = text.removesuffix("\n" + FENCE) + "\n"   # drop the closing fence
            head = head.removeprefix(FENCE + "\n")          # drop the opening fence
        elif seam == "same paragraph":
            last_line = text.rsplit("\n", 1)[-1]
            if is_broken(last_line):
                if text[-1] in SOFT_HYPHENS or should_join(last_line[:-1], head, words):
                    text = text[:-1]
                head = head.lstrip()
            else:
                text += "\n"
        else:
            text = add_notes(text, waiting)
            waiting = []
            if text:
                text += PAGE_BREAK

        starts.append((len(text), page["index"], page["label"]))
        text += head
        if rest:  # the first paragraph ended on this page
            text = add_notes(text, waiting)
            waiting = []
            text += PAGE_BREAK + rest
        if page["footnotes"].strip():
            waiting.append(page["footnotes"])
        previous = page["text"]

    return add_notes(text, waiting), starts

def page_seam(before, after):
    """How does a page go on from the page before it?
    'same listing', 'same paragraph', or 'new paragraph'."""
    before_lines = [line.strip() for line in before.split("\n") if line.strip()]
    after_lines = [line.strip() for line in after.split("\n") if line.strip()]
    if not before_lines or not after_lines:
        return "new paragraph"
    last, first = before_lines[-1], after_lines[0]
    if last == FENCE and first == FENCE:
        return "same listing"
    if last != FENCE and not last.endswith(SENTENCE_ENDS) and first[:1].islower():
        return "same paragraph"
    return "new paragraph"


def add_notes(text, notes):
    """Put footnotes after the text, each with and empty line before it."""
    for note in notes:
        text += PAGE_BREAK + note
    return text


if __name__ == "__main__":
    for book in load_books():
        pages = read_pages(book)

        removed = 0
        for page in pages:
            text = normalize_unicode(page["text"])
            cleaned_text = remove_headers_footers(text, page["label"], book["publisher"])
            removed += count_lines(text) - count_lines(cleaned_text)

        cleaned = clean_pages(pages, book["publisher"])
        texts = [page["text"] for page in cleaned]
        notes = [page["footnotes"] for page in cleaned]

        label_left = []
        for page in cleaned:
            lines = page["text"].split("\n")
            if lines[0].strip() == page["label"] or lines[-1].strip() == page["label"]:
                label_left.append(page["label"])

        with_notes = [page for page in cleaned if page["footnotes"]]
        sample = with_notes[len(with_notes) // 2] if with_notes else pages[0]

        print(book["file"])
        print(f"    header/footer lines removed: {removed}")
        print(f"    {len(cleaned)} pages, {sum(count_lines(t) for t in texts)} text lines, "
              f"{sum(count_lines(n) for n in notes)} footnote lines on {len(with_notes)} pages")
        print(f"    broken words left: {len(find_broken_lines(texts))} in text, "
              f"{len(find_broken_lines(notes))} in footnotes")
        print(f"    pages that still start or end with their page number: {label_left}")
        print(f"    page {sample['label']!r} text ends:  {sample['text'].split(chr(10))[-2:]!r}")
        print(f"    page {sample['label']!r} footnotes: {sample['footnotes'].split(chr(10))[:2]!r}")