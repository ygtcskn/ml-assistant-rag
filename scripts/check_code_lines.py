import random

import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books
from ml_assistant_rag.pdf_reader import text_lines, line_text

CODE_FONTS = {"chollet": "JetBrainsMono", "huyen": "UbuntuMono", "geron": "UbuntuMono"}
SAMPLES = 4


def line_fonts(spans):
    """The fonts used by the text on this line (pieces that are only spaces left out)."""
    return {span["font"] for span in spans if span["text"].strip()}


def is_code_line(spans, code_font):
    """Is every piece of text on this line in the code font (any style)?"""
    fonts = line_fonts(spans)
    return bool(fonts) and all(font.startswith(code_font) for font in fonts)


random.seed(42)
for book in load_books():
    name = book["file"].split("_")[0]
    if name not in CODE_FONTS:
        print(f"{book['file']}: no code font")
        continue
    code_font = CODE_FONTS[name]
    doc = pymupdf.open(BOOKS_DIR / book["file"])
    code_lines = 0
    styles = []   # code lines that mix 2+ styles of the code font
    inline = []   # normal lines with some code words in them
    for index in range(book["start_index"], book["end_index"] + 1):
        for y, spans in text_lines(doc[index]):
            if is_code_line(spans, code_font):
                code_lines += 1
                if len(line_fonts(spans)) > 1:
                    styles.append(line_text(spans)[:60])
            elif any(font.startswith(code_font) for font in line_fonts(spans)):
                inline.append(line_text(spans)[:60])
    doc.close()

    print(book["file"])
    print(f"    code lines: {code_lines}")
    print(f"    code lines mixing styles of {code_font}: {len(styles)}")
    for line in random.sample(styles, min(SAMPLES, len(styles))):
        print(f"        {line!r}")
    print(f"    normal lines with code words in them: {len(inline)}")
    for line in random.sample(inline, min(SAMPLES, len(inline))):
        print(f"        {line!r}")