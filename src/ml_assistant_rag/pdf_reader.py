import pymupdf
from ml_assistant_rag.config import BOOKS_DIR, load_books
import re

MAX_THICKNESS = 2 # a drawn 'line' is a t most 2 points high
FOOTNOTE_NUMBER = re.compile(r"\s*(\d{1,2})\D")  # the number at the start of a footnote
STRONG = (".", ",", ";", ":", "?", "!", "”", "’", '"')  # a mark right after these, is "strong"
PARAGRAPH_GAP = 15  # more space than between normal lines (12.5-13.6)
INDENT = (63, 68)   # Springer: the first line is pushed in from 54 to about 66

def text_lines(page):
    """Every line of text on the page, in the PDF's own order, as (y, spans)."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            lines.append((line["bbox"][1], line["spans"]))
    return lines


def line_text(spans, marks=()):
    """Glue a line's spans back into text, leaving out footnote marks."""
    return "".join(span["text"] for span in spans if span not in marks)


def flat_lines(page):
    """Every flat, horizontal drawn line on the page, as (y, length)."""
    found = []
    for drawing in page.get_drawings():
        box = drawing["rect"]
        if box.height <= MAX_THICKNESS:
            found.append((box.y0, round(box.width)))
    return found

def footnote_area(page, footnote_line):
    """Where the footnotes are, as (top, bottom), or none if the page has none."""
    drawn = flat_lines(page)
    rules = [y for y, length in drawn if length == footnote_line]
    if len(rules) != 1 or rules[0] < page.rect.height / 2:
        return None
    top = rules[0]
    longer_below = [y for y, length in drawn if y > top and length > footnote_line]
    bottom = min(longer_below) if longer_below else page.rect.height
    return top, bottom

def strength(before):
    """'strong' after a whole word or closing punctuation, 'weak' after ) or a digit, else None."""
    if before.endswith(STRONG):
        return "strong"
    if len(before) >= 2 and before[-1].isalpha() and before[-2].isalpha():
        return "strong"
    if before.endswith(")") or (before and before[-1].isdigit()):
        return "weak"
    return None


def find_marks(lines, top, bottom):
    """The spans in the main text that are footnote marks (rule tested in check_footnote_marks.py)."""
    numbers = set()
    for y, spans in lines:
        if top < y < bottom:
            found = FOOTNOTE_NUMBER.match(line_text(spans))
            if found:
                numbers.add(found.group(1))

    candidates = []  # (number, strength, span)
    for y, spans in lines:
        if top < y < bottom:
            continue
        spans = [span for span in spans if span["text"].strip()]
        if not spans:
            continue
        biggest = max(span["size"] for span in spans)
        for i, span in enumerate(spans):
            number = span["text"].strip()
            if number in numbers and span["size"] < biggest and span["flags"] & 1:
                kind = strength(spans[i - 1]["text"] if i > 0 else "")
                if kind is not None:
                    candidates.append((number, kind, span))

    marks = []
    for number in numbers:
        mine = [c for c in candidates if c[0] == number]
        strong = [c for c in mine if c[1] == "strong"]
        if len(mine) == 1:
            marks.append(mine[0][2])
        elif len(strong) == 1:
            marks.append(strong[0][2])
    return marks

def join_lines(lines, publisher, code_font, marks=()):
    """Glue the page's main lines into paragraphs, split by an empty line. Code paragraphs get ``` fences."""
    paragraphs = []  # (is_code, [lines of this paragraph])
    previous_y = None
    before = ""  # the line before, as the PDF gives it (space at the end included)
    for y, spans in lines:
        raw = line_text(spans, marks)
        text = raw.rstrip()
        if not text:
            continue
        code = is_code_line(spans, code_font)
        if publisher == "packt" and code:
            # Listings are 9 pt. Inline names and URLs use the same font at ~10 pt.
            code = all(abs(span["size"] - 9) < 0.2 for span in spans if span["text"].strip())
            if code and paragraphs and paragraphs[-1][0]:
                gap = y - previous_y
                # A line wrapped by the typesetter can break an identifier or import.
                if 9 < gap < 10 and before.rstrip().endswith(("_", ".", "-", " import")):
                    separator = " " if before.rstrip().endswith(" import") else ""
                    paragraphs[-1][1][-1] += separator + text.lstrip()
                    previous_y, before = y, raw
                    continue
                # Keep the listing together across up to two printed blank lines.
                if 0 < gap < 38:
                    paragraphs[-1][1].append(text)
                    previous_y, before = y, raw
                    continue
        left = spans[0]["bbox"][0]
        if (previous_y is None
                or code != paragraphs[-1][0]
                or is_paragraph_start(y - previous_y, left, text, before, publisher)):
            paragraphs.append((code, []))
        paragraphs[-1][1].append(text)
        previous_y = y
        before = raw

    blocks = []
    for code, block in paragraphs:
        if code:
            block = ["```"] + block + ["```"]
        blocks.append("\n".join(block))
    return "\n\n".join(blocks)

def split_page(page, footnote_line, publisher, code_font):
    """The page's text (paragraphs split by an empty line), its footnotes, and how many footnote marks were left out."""
    lines = text_lines(page)
    area = footnote_area(page, footnote_line)
    if area is None:
        return join_lines(lines, publisher, code_font), "", 0
    top, bottom = area
    copyright = [y for y, spans in lines
                 if top < y < bottom and line_text(spans).strip().startswith("\u00a9")]
    if copyright:
        bottom = min(copyright)  # Springer's © block on chapter openings is not a footnote
    marks = find_marks(lines, top, bottom)
    label = page.get_label()
    rest = []
    notes = []
    for y, spans in lines:
        text = line_text(spans)
        if top < y < bottom and text.strip() != label:
            notes.append((y, text))
        else:
            rest.append((y, spans))
    notes.sort(key=lambda line: line[0])
    return join_lines(rest, publisher, code_font, marks), "\n".join(text for y, text in notes), len(marks)



def read_pages(book):
    """Read the content of one book. Returns a list of {index, label, text, footnotes}."""
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    pages = []
    for index in range(book["start_index"], book["end_index"] + 1):
        page = doc[index]
        text, footnotes, marks = split_page(page, book["footnote_line"], book["publisher"], book["code_font"])
        pages.append({"index": index, "label": page.get_label(), "text": text,
                      "footnotes": footnotes, "marks": marks})
    doc.close()
    return pages

def is_paragraph_start(gap, left, text, before, publisher):
    """Does this line start a new paragraph? (rule tested in check_paragraph_starts.py)"""
    if publisher == "springer":
        pushed_in = INDENT[0] <= left <= INDENT[1]
        return (gap >= PARAGRAPH_GAP or pushed_in) and not text[:1].islower()
    if publisher == "manning":
        return gap >= PARAGRAPH_GAP or before.endswith((".", "?", "!"))
    return gap >= PARAGRAPH_GAP

def is_code_line(spans, code_font):
    """Is every piece of text on this line in the book's code font (any style)? (rule tested in check_code_lines.py)"""
    if not code_font:
        return False  # this book has no code (and every font name "starts with" "")
    fonts = {span["font"] for span in spans if span["text"].strip()}
    return bool(fonts) and all(font.startswith(code_font) for font in fonts)


if __name__ == "__main__":
    for book in load_books():
        pages = read_pages(book)
        with_notes = [page for page in pages if page["footnotes"]]
        note_lines = sum(count for page in with_notes
                         for count in [len([l for l in page["footnotes"].split("\n") if l.strip()])])
        print(book["file"])
        print(f"    footnote marks removed: {sum(page['marks'] for page in pages)}")
        print(f"    {len(pages)} pages, labels {pages[0]['label']!r} to {pages[-1]['label']!r}")
        print(f"    {len(with_notes)} pages with footnotes, {note_lines} footnote lines")
        sample = with_notes[len(with_notes) // 2] if with_notes else pages[0]
        print(f"    page {sample['label']!r} footnotes: {sample['footnotes'][:80]!r}")
        print(f"    page {sample['label']!r} text starts: {sample['text'][:80]!r}")