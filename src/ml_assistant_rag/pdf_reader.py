import pymupdf
from ml_assistant_rag.config import BOOKS_DIR, load_books

MAX_THICKNESS = 2 # a drawn 'line' is a t most 2 points high

def text_lines(page):
    """Every line of text on the page, in the PDF's own order, as (y, text)."""
    lines = []
    for block in page.get_text("dict")["blocks"]:
        for line in block.get("lines", []):
            text = "".join(span["text"] for span in line["spans"])
            lines.append((line["bbox"][1], text))
    return lines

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

def split_page(page, footnote_line):
    """The page's text and its footnotes, as two strings."""
    lines = text_lines(page)
    area = footnote_area(page, footnote_line)
    if area is None:
        return "\n".join(text for y, text in lines), ""
    top, bottom = area
    copyright = [y for y, text in lines if top < y < bottom and text.strip().startswith("\u00a9")]
    if copyright:
        bottom = min(copyright)  # Springer's © block on chapter openings is not a footnote
    label = page.get_label()
    rest = []
    notes = []
    for y, text in lines:
        if top < y < bottom and text.strip() != label:
            notes.append((y, text))
        else:
            rest.append(text)
    notes.sort(key=lambda line: line[0])
    return "\n".join(rest), "\n".join(text for y, text in notes)


def read_pages(book):
    """Read the content of one book. Returns a list of {index, label, text, footnotes}."""
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    pages = []
    for index in range(book["start_index"], book["end_index"] + 1):
        page = doc[index]
        text, footnotes = split_page(page, book["footnote_line"])
        pages.append({"index": index, "label": page.get_label(), "text": text, "footnotes": footnotes})
    doc.close()
    return pages

if __name__ == "__main__":
    for book in load_books():
        pages = read_pages(book)
        with_notes = [page for page in pages if page["footnotes"]]
        note_lines = sum(count for page in with_notes
                         for count in [len([l for l in page["footnotes"].split("\n") if l.strip()])])
        print(book["file"])
        print(f"    {len(pages)} pages, labels {pages[0]['label']!r} to {pages[-1]['label']!r}")
        print(f"    {len(with_notes)} pages with footnotes, {note_lines} footnote lines")
        sample = with_notes[len(with_notes) // 2]
        print(f"    page {sample['label']!r} footnotes: {sample['footnotes'][:80]!r}")
        print(f"    page {sample['label']!r} text starts: {sample['text'][:80]!r}")