import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, load_books

def read_pages(book):
    """Read the content pages of one book. Returns a list of {index, label, text}."""
    doc = pymupdf.open(BOOKS_DIR / book["file"])

    pages = []
    for index in range(book["start_index"], book["end_index"] + 1):
        page = doc[index]
        pages.append({
            "index": index,
            "label": page.get_label(),
            "text": page.get_text(),
        })

    doc.close()
    return pages

if __name__ == "__main__":
    for book in load_books():
        pages = read_pages(book)
        print(book["file"])
        print(f"    {len(pages)} pages, labels {pages[0]['label']!r} to {pages[-1]['label']!r}")