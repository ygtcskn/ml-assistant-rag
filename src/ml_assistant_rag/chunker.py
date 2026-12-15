import bisect
import re

from transformers import AutoTokenizer

from ml_assistant_rag.text_cleaner import FENCE, PAGE_BREAK

#MAX_WORDS = 300 # most words in one chunk

TOKENIZER = "BAAI/bge-small-en-v1.5"
MAX_TOKENS = 512 # instead of MAX_WORDS, I used most tokens isn one chunk to keep 512 limit of smallest model

SENTENCE_END = re.compile(r"(?<=[.?!])\s+")   # the spaces right after . ? or !
LISTING_TITLE = re.compile(r"(Listing|Example)\s+\d+[.\-]\d+")   # NEW: "Listing 2.1", "Example 1-1"

tokenizer = AutoTokenizer.from_pretrained(TOKENIZER)


def token_count(text):
    """How many bge-small tokens is this text, [CLS] and [SEP] included"""
    return len(tokenizer(text, verbose=False)["input_ids"])


def word_count(text):
    """How many words are in this text?"""
    return len(text.split())


def is_code(paragraph):
    """Is this paragraph code? (fenced)"""
    return paragraph.startswith(FENCE)


def sentence_spans(paragraph, position):
    """Cut a long paragraph at sentence ends.

    Returns(start, end) positions in the book text.
    """
    spans = []
    start = 0
    for match in SENTENCE_END.finditer(paragraph):
        spans.append((position + start, position + match.start()))
        start = match.end()
    spans.append((position + start, position + len(paragraph)))
    return spans


def line_spans(paragraph, position):
    """Cut a long code block at its line breaks. The first piece keeps the opening fence, the last piece
    keeps the closing fence.

    Return(start, end) positions in the book text.
    """
    spans = []
    start = position
    for line in paragraph.split("\n"):
        spans.append((start, start + len(line)))
        start += len(line) + 1
    inner = spans[1:-1]  # the code lines, without the two fence lines
    inner[0] = (spans[0][0], inner[0][1])  # the first code line keeps the opening fence
    inner[-1] = (inner[-1][0], spans[-1][1])  # the last code line keeps the closing fence
    return inner


def pieces_of(text):
    """Cut the book text into pieces to pack: whole paragraphs, or sentences / code lines
    for a paragraph over MAX_TOKENS. Returns a list of (start, end, in_code)."""
    pieces = []
    position = 0
    for paragraph in text.split(PAGE_BREAK):
        end = position + len(paragraph)
        if paragraph.strip():
            code = is_code(paragraph)
            if token_count(paragraph) <= MAX_TOKENS:
                pieces.append((position, end, code))
            elif code:
                pieces.extend((s, e, True) for s, e in line_spans(paragraph, position))
            else:
                pieces.extend((s, e, False) for s, e in sentence_spans(paragraph, position))
        position = end + len(PAGE_BREAK)
    return pieces


def glue_listing_titles(text, pieces):   # NEW
    """Glue each listing title to the code block right after it, so they become one piece.
    Only when the code block is whole and the two together fit in MAX_TOKENS."""
    glued = []
    for piece in pieces:
        if glued:
            title_start, title_end, title_in_code = glued[-1]   # the piece before this one
            code = text[piece[0]:piece[1]]
            if (not title_in_code
                    and LISTING_TITLE.match(text[title_start:title_end])
                    and code.startswith(FENCE) and code.endswith(FENCE)
                    and token_count(text[title_start:piece[1]]) <= MAX_TOKENS):
                glued[-1] = (title_start, piece[1], False)   # one piece: title + code
                continue
        glued.append(piece)
    return glued


def chunk_text(text, pieces):
    """The text of a chunk made of these pieces. If it starts or ends in the middle of a
    code block, a fence is added there, so its code is still a proper code block."""
    chunk = text[pieces[0][0]:pieces[-1][1]]
    if pieces[0][2] and not chunk.startswith(FENCE):
        chunk = FENCE + "\n" + chunk
    if pieces[-1][2] and not chunk.endswith(FENCE):
        chunk = chunk + "\n" + FENCE
    return chunk


def page_at(position, starts, start_position):
    """The label of the page that this position is on."""
    return starts[bisect.bisect_right(start_position, position) - 1][2]


def heading_at(position, headings):   # NEW
    """The chapter and section that this position is in."""
    chapter = section = None
    for heading_position, kind, title in headings:
        if heading_position > position:
            break
        if kind == "chapter":
            chapter, section = title, None   # a new chapter has no section yet
        else:
            section = title
    return chapter, section


def make_chunk(text, pieces, starts, start_positions, headings):   # CHANGED: takes headings
    """One chunk: from the start of its first piece to the end of its last piece."""
    start = pieces[0][0]
    end = pieces[-1][1]
    chunk = chunk_text(text, pieces)
    chapter, section = heading_at(start, headings)   # NEW
    return {
        "text": chunk,
        "start": start,
        "end": end,
        "words": word_count(text[start:end]),
        "tokens": token_count(chunk),
        "first_page": page_at(start, starts, start_positions),
        "last_page": page_at(end - 1, starts, start_positions),
        "chapter": chapter,   # NEW
        "section": section,   # NEW
    }


def chunk_book(text, starts, headings):   # CHANGED: takes headings
    """Pack the book's paragraphs into chunks of at most MAX_TOKENS tokens.
    A chapter or section heading always starts a new chunk.

    headings: a list of (position, kind, title), from chunk_headings in headings.py.
    Returns a list of {text, start, end, words, tokens, first_page, last_page, chapter, section}.
    """
    start_positions = [position for position, index, label in starts]
    heading_starts = {position for position, kind, title in headings}   # NEW
    chunks = []
    current = []   # the pieces of the chunk we're filling
    for piece in glue_listing_titles(text, pieces_of(text)):  # CHANGED: was pieces_of(text)
        new_heading = piece[0] in heading_starts   # NEW: does this piece start with a heading?
        if current and (new_heading or token_count(chunk_text(text, current + [piece])) > MAX_TOKENS):   # CHANGED
            chunks.append(make_chunk(text, current, starts, start_positions, headings))   # CHANGED
            current = []
        current.append(piece)
    if current:   # the last chunk of the book
        chunks.append(make_chunk(text, current, starts, start_positions, headings))   # CHANGED
    return chunks