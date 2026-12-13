from ml_assistant_rag.config import load_books
from ml_assistant_rag.text_cleaner import clean_book

INDEX = 82  # a normal page in every book
MAX_LINES = 25 # only the first 25 lines, so the output stays short

for book in load_books():
    for page in clean_book(book):
        if page["index"] == INDEX:
            print(f"=== {book['file']}: index {INDEX}, label {page['label']!r} ===")
            for line in page["text"].split("\n")[:MAX_LINES]:
                print(f"{len(line):4} | {line!r}")