import bisect
import re

from ml_assistant_rag.text_cleaner import PAGE_BREAK, SENTENCE_ENDS

MAX_WORDS = 300 # most words in one chunk

SENTENCE_END = re.compile(r"(?<=[.?!])\s+")   # the spaces right after . ? or !


def word_count(text):
    """How many words are in this text?"""
    return len(text.split())


def sentence_spans(paragraph, position):
    """Cut a long paragraph at sentence ends.

    Returns (start, end) positions in the book text.
    """
    spans = []
    start = 0
    for match in SENTENCE_END.finditer(paragraph):
        spans.append((position + start, position + match.start()))
        start = match.end()
    spans.append((position + start, position + len(paragraph)))
    return spans

def pieces_of(text):
    """"Cut the book text into pieces to pack: paragraphs, or sentences for a paragraph over MAX_WORDS.

    Returns a list of (start,end) positions."""
    pieces = []
    position = 0
    for paragraph in text.split(PAGE_BREAK):
        end = position + len(paragraph)
        if paragraph.strip():
            if word_count(paragraph) <= MAX_WORDS:
                pieces.append((position, end))
            else:
                pieces.extend(sentence_spans(paragraph, position))
        position = end + len(PAGE_BREAK)
    return pieces


def page_at(position, starts, start_position):
    """The label of the page that this position is on."""
    return starts[bisect.bisect_right(start_position, position) - 1][2]


def make_chunk(text, pieces, starts, start_position):
    """One chunk: from the start of its first piece to the end of its last piece."""
    start = pieces[0][0]
    end = pieces[-1][1]
    chunk_text = text[start:end]
    return {
        "text": chunk_text,
        "start": start,
        "end": end,
        "words": word_count(chunk_text),
        "first_page": page_at(start, starts, start_position),
        "last_page": page_at(end - 1, starts, start_position),
    }


def chunk_book(text, starts):
    """Pack the book's paragraphs into chunks of at most MAX_WORDS words.

    Returns a list of {text, start, end, words, first_page, last_page}.
    """
    start_positions = [position for position, index, label in starts]
    chunks = []
    current = []
    words = 0
    for start, end in pieces_of(text):
        piece_words = word_count(text[start:end])
        if current and words + piece_words > MAX_WORDS:
            chunks.append(make_chunk(text, current, starts, start_positions))
            current, words = [], 0
        current.append((start, end))
        words += piece_words
    if current:
        chunks.append(make_chunk(text, current, starts, start_positions))
    return chunks

