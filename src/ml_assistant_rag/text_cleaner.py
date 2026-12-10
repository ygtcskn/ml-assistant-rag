import unicodedata
from collections import Counter

from ml_assistant_rag.config import load_books
from ml_assistant_rag.pdf_reader import read_pages

def normalize_unicode(text):
    """Turn special characters like the 'fi' ligature into normal letters."""
    return unicodedata.normalize("NFKC", text)

if __name__ == "__main__":
    for book in load_books():
        changed = Counter()
        for page in read_pages(book):
            for char in page["text"]:
                if normalize_unicode(char) != char:
                    changed[char] += 1

        print(book["file"])
        for char, count in changed.most_common(10):
            print(f"    {char!r} -> {normalize_unicode(char)!r}  {count} times")
