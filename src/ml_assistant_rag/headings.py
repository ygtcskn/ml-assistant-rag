import re

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR
from ml_assistant_rag.text_cleaner import PAGE_BREAK

CHAPTER_PREFIX = re.compile(r"^((Chapter|Appendix)\s*)?(\d+|[A-Z])[.:]?\s+")   # "Chapter 3. " / "3 " / "Appendix A. "
TITLE_PARAGRAPHS = 4   # a printed chapter title takes at most this many paragraphs


def clean_title(title):
    """Tidy a bookmark title: Dixon's LaTeX quotes become real quotes, and tabs,
    double spaces and trailing spaces become single spaces."""
    title = title.replace("``", "“").replace("''", "”")
    return " ".join(title.split())


def squash(text):
    """Lowercase and keep only letters and digits, so a title can be compared with the
    text however its spaces, tabs, line breaks, dashes and quotes came out."""
    return re.sub(r"\W", "", text.lower())


def heading_bookmarks(book):
    """The book's chapter and section bookmarks, in order: a list of (kind, title, index)."""
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    toc = doc.get_toc()
    doc.close()
    bookmarks = []
    chapter_level = None   # the level of the chapter we're in
    for level, title, page in toc:
        index = page - 1   # bookmark pages count from 1
        title = clean_title(title)
        if not book["start_index"] <= index <= book["end_index"]:
            continue   # front matter or the book's index
        if title.startswith("Part "):
            continue   # "Part I/II/III" dividers hold chapters, they aren't one
        if level <= book["chapter_level"] and (chapter_level is None or level <= chapter_level):
            chapter_level = level
            bookmarks.append(("chapter", title, index))
        elif chapter_level is not None and level == chapter_level + 1:
            bookmarks.append(("section", title, index))
    return bookmarks


def page_ranges(text, starts):
    """For each page index: (start, end) positions of that page in the book text."""
    ranges = {}
    ends = [position for position, index, label in starts[1:]] + [len(text)]
    for (start, index, label), end in zip(starts, ends):
        ranges[index] = (start, end)
    return ranges


def paragraphs_with_positions(text):
    """Every paragraph of the book text, with the position where it starts."""
    paragraphs = []
    position = 0
    for paragraph in text.split(PAGE_BREAK):
        paragraphs.append((position, paragraph))
        position += len(paragraph) + len(PAGE_BREAK)
    return paragraphs


def find_chapter(title, page_start, paragraphs):   # CHANGED: also finds where the printed title ends
    """A chapter starts on a new page, so its position is its page's start. Its printed
    title can take a few paragraphs ("CHAPTER 1", then the name, maybe wrapped).
    Returns (position, where its printed title ends, how it matched)."""
    name = squash(CHAPTER_PREFIX.sub("", title))
    on_page = [(position, paragraph) for position, paragraph in paragraphs if position >= page_start]
    seen = ""
    for position, paragraph in on_page[:TITLE_PARAGRAPHS]:
        seen += squash(paragraph)
        if name in seen:
            return page_start, position + len(paragraph), "at the page start"
    return None, None, "not found"


def find_section(title, page_start, page_end, after, paragraphs):
    """Find a section heading among the paragraphs that start on its page (and after the
    heading found before it). Returns (position, how it matched)."""
    wanted = squash(title)
    on_page = [(i, position, paragraph) for i, (position, paragraph) in enumerate(paragraphs)
               if max(page_start, after) <= position < page_end]
    for i, position, paragraph in on_page:   # best: the heading is a paragraph of its own
        if squash(paragraph) == wanted:
            return position, "whole paragraph"
    for i, position, paragraph in on_page:   # a long heading wrapped onto two lines
        if i + 1 < len(paragraphs) and squash(paragraph + paragraphs[i + 1][1]) == wanted:
            return position, "two paragraphs"
    for i, position, paragraph in on_page:   # the heading glued to the text after it
        if squash(paragraph).startswith(wanted):
            return position, "start of a paragraph"
    return None, "not found"


def find_headings(book, text, starts):   # NEW: the loop from the step 2 script
    """Look for every chapter and section bookmark in the book text.
    Returns a list of (kind, title, index, position, how). position is None if not found."""
    ranges = page_ranges(text, starts)
    paragraphs = paragraphs_with_positions(text)
    results = []
    after = 0   # headings come in order, so search after the last one found
    for kind, title, index in heading_bookmarks(book):
        page_start, page_end = ranges[index]
        if kind == "chapter":
            position, title_end, how = find_chapter(title, page_start, paragraphs)
            if position is not None:
                after = title_end   # a section can't be the chapter's own title
        else:
            position, how = find_section(title, page_start, page_end, after, paragraphs)
            if position is not None:
                after = position + 1
        results.append((kind, title, index, position, how))
    return results


def chunk_headings(book, text, starts):   # NEW
    """The headings the chunker needs: (position, kind, title) of every heading found."""
    return [(position, kind, title)
            for kind, title, index, position, how in find_headings(book, text, starts)
            if position is not None]