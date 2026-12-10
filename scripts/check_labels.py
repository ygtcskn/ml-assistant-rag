from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages

for book in load_books():
    pages = read_pages(book)
    print(book["file"])

    previous = None
    for page in pages:
        label = page["label"]

        if not label.isdigit():
            print(f"    index {page['index']}: label {label!r} is not a number")
            previous = None
            continue

        number = int(label)
        if previous is not None and number != previous + 1:
            print(f"    index {page['index']}: label {label!r} comes right after {previous}")
        previous = number