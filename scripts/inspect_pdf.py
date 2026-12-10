from pathlib import Path

import pymupdf

BOOKS_DIR = Path("data/books")
PAGE_NUMBER = 830
NEARLY_EMPTY = 50  # pages with fewer words than this count as "nearly empty"


def inspect_page(pdf_path, page_number):
    """Print the text of one page of a PDF."""
    doc = pymupdf.open(pdf_path)

    if page_number >= doc.page_count:
        print(f"--- {pdf_path.name}: only {doc.page_count} pages, skipping ---")
        doc.close()
        return

    page = doc[page_number]
    text = page.get_text()

    print()
    print(f"--- {pdf_path.name}: index {page_number}, printed page label {page.get_label()!r} ---")
    print(f"    PDF metadata: title={doc.metadata.get('title')!r}, author={doc.metadata.get('author')!r}")
    print(text)
    print(f"--- {len(text.split())} words, {len(text)} characters ---")

    doc.close()


def inspect_book(pdf_path):
    """Print a word-count overview of a whole book."""
    doc = pymupdf.open(pdf_path)

    word_counts = []
    for page in doc:
        word_counts.append(len(page.get_text().split()))

    nearly_empty = [i for i, count in enumerate(word_counts) if count < NEARLY_EMPTY]

    print(f"=== {pdf_path.name} ===")
    print(f"Pages:                  {doc.page_count}")
    print(f"Average words per page: {sum(word_counts) / len(word_counts):.0f}")
    print(f"Most words on a page:   {max(word_counts)}")
    print(f"Nearly empty pages:     {len(nearly_empty)} ({len(nearly_empty) / doc.page_count:.0%})")
    print()

    doc.close()


# Choose what to run: remove the # in front of the one you want.
for pdf_path in sorted(BOOKS_DIR.glob("*.pdf")):
    inspect_page(pdf_path, PAGE_NUMBER)
    #inspect_book(pdf_path)
