import json
from pathlib import Path

from ml_assistant_rag.config import PROCESSED_DIR, load_books
from ml_assistant_rag.headings import chunk_headings   # NEW
from ml_assistant_rag.text_cleaner import clean_book, join_pages

def book_name(book):
    """The book's file name without .pdf, e.g. 'huyen_ai-engineering_1e'."""
    return Path(book["file"]).stem

def save_joined_book(book, text, starts):
    """Save a book's joined text (.txt) and its page starts (.pages.json)."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    name = book_name(book)
    with open(PROCESSED_DIR / f"{name}.txt", "w", encoding="utf-8", newline="") as f:
        f.write(text)
    pages = [{"position": position, "index": index, "label": label} for position, index, label in starts]
    with open(PROCESSED_DIR / f"{name}.pages.json", "w", encoding="utf-8") as f:
        json.dump(pages, f, ensure_ascii=False, indent=1)

def load_joined_book(book):
    """Read a saved book back. Returns (text, starts), just like join_pages."""
    name = book_name(book)
    with open(PROCESSED_DIR / f"{name}.txt", encoding="utf-8", newline="") as f:
        text = f.read()
    with open(PROCESSED_DIR / f"{name}.pages.json", encoding="utf-8") as f:
        pages = json.load(f)
    starts = [(p["position"], p["index"], p["label"]) for p in pages]  # NEW: back to tuples
    return text, starts


def save_chunks(book, chunks):
    """Save a book's chunks to .chunks.jsonl, one chunk per line."""
    PROCESSED_DIR.mkdir(parents=True, exist_ok=True)
    name = book_name(book)
    with open(PROCESSED_DIR / f"{name}.chunks.jsonl", "w", encoding="utf-8", newline="") as f:
        for number, chunk in enumerate(chunks, start=1):
            record = {"id": f"{name}-{number:04d}", "book": name, **chunk}
            f.write(json.dumps(record, ensure_ascii=False) + "\n")


def load_chunks(book):
    """Read a book's chunks back. Returns a list of dictionaries."""
    name = book_name(book)
    with open(PROCESSED_DIR / f"{name}.chunks.jsonl", encoding="utf-8") as f:
        return [json.loads(line) for line in f]

if __name__ == "__main__":
    from ml_assistant_rag.chunker import chunk_book

    for book in load_books():
        text, starts = join_pages(clean_book(book))
        save_joined_book(book, text, starts)
        loaded_text, loaded_starts = load_joined_book(book)

        headings = chunk_headings(book, text, starts)  # NEW
        chunks = chunk_book(text, starts, headings)  # CHANGED
        save_chunks(book, chunks)
        loaded_chunks = load_chunks(book)
        same_chunks = len(loaded_chunks) == len(chunks) and all(
            {key: value for key, value in saved.items() if key not in ("id", "book")} == chunk
            for saved, chunk in zip(loaded_chunks, chunks)
        )

        print(book["file"])
        print(f"    saved {len(text):,} characters and {len(starts)} page starts")
        print(f"    read back exactly the same: {loaded_text == text and loaded_starts == starts}")
        print(f"    saved {len(chunks)} chunks, read back exactly the same: {same_chunks}")
        print(f"    first chunk: {loaded_chunks[0]['id']}, pages "                         
              f"{loaded_chunks[0]['first_page']}-{loaded_chunks[0]['last_page']}")
        print(f"    {len(headings)} chapter and section headings found")   # NEW
