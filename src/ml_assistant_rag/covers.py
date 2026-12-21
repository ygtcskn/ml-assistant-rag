"""The first page of a book or paper as a picture: drawn from its PDF on this PC, or read from a saved cover online."""
import pymupdf

from ml_assistant_rag.config import BOOKS_DIR, COVERS_DIR, PAPERS_DIR, load_books, load_papers

COVER_HEIGHT = 380                                                                # pixels, an open source's cover in the Sources panel


def first_page(path, height=COVER_HEIGHT):
    """(PNG picture, width / height) of a PDF's first page, or None if neither the PDF nor its saved cover is there."""
    cover = COVERS_DIR / f"{path.stem}.png"
    if path.is_file():
        with pymupdf.open(path) as pdf:
            page = pdf[0]
            zoom = 2 * height / page.rect.height                                  # draw it 2x the shown size, sharp on any screen
            pixmap = page.get_pixmap(matrix=pymupdf.Matrix(zoom, zoom))
    elif cover.is_file():                                                         # online: the picture saved by save_covers
        pixmap = pymupdf.Pixmap(cover)
    else:
        return None
    return pixmap.tobytes("png"), pixmap.width / pixmap.height                    # + the page's shape, to size it by height


def save_covers():
    """Save every book's and paper's first page in COVERS_DIR, so the site needs no PDFs."""
    COVERS_DIR.mkdir(parents=True, exist_ok=True)
    saved = 0
    for folder, sources in ((BOOKS_DIR, load_books()), (PAPERS_DIR, load_papers())):
        for source in sources:
            path = folder / source["file"]
            if not path.is_file():
                print(f"missing PDF: {path}")
                continue
            png, _ = first_page(path)
            (COVERS_DIR / f"{path.stem}.png").write_bytes(png)
            saved += 1
    print(f"saved {saved} covers in {COVERS_DIR}")


if __name__ == "__main__":
    save_covers()
