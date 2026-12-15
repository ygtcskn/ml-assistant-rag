import hashlib
import json
import time

import numpy as np
from sentence_transformers import SentenceTransformer

from ml_assistant_rag.config import EMBEDDING_MODEL, EMBEDDINGS_DIR, load_books
from ml_assistant_rag.processed_books import book_name, load_chunks

BATCH_SIZE = 32

def model_folder(model_name=EMBEDDING_MODEL):
    """The fodler for one model's vectors, e.g. data/embeddings/bge-small-en-v1.5."""
    return EMBEDDINGS_DIR / model_name.split("/")[-1]


def fingerprint(chunks):
    """A short code made from every chunk's id and text. It changes if any chunk changes."""
    digest = hashlib.sha256()
    for chunk in chunks:
        digest.update((chunk["id"] + "\n" + chunk["text"] + "\n").encode("utf-8"))
    return digest.hexdigest()[:16]


def embed_chunks(model, chunks):
    """One normalized vector per chunk, in the same order as the chunks."""
    texts = [chunk["text"] for chunk in chunks]
    return model.encode(texts, batch_size=BATCH_SIZE, normalize_embeddings=True)


def save_vectors(book, chunks, vectors, model_name=EMBEDDING_MODEL):
    """Save a book's vectors (.npy) and what they were made from (.mete.json)."""
    folder = model_folder(model_name)
    folder.mkdir(parents=True, exist_ok=True)
    name = book_name(book)
    np.save(folder / f"{name}.npy", vectors)
    meta = {"model": model_name, "chunks": len(chunks), "dimension": int(vectors.shape[1]),
            "fingerprint": fingerprint(chunks)}
    with open(folder / f"{name}.meta.json", "w", encoding="utf-8") as f:
        json.dump(meta, f, indent=1)


def load_vectors(book, chunks, model_name=EMBEDDING_MODEL):
    """Read a book's vectors back. Stops with an error if they were made from other chunks."""
    folder = model_folder(model_name)
    name = book_name(book)
    with open(folder / f"{name}.meta.json", encoding="utf-8") as f:
        meta = json.load(f)
    if meta["fingerprint"] != fingerprint(chunks):
        raise ValueError(f"{name}: the saved vectors were made from other chunks. Embed again.")
    return np.load(folder / f"{name}.npy")


if __name__ == "__main__":
    model = SentenceTransformer(EMBEDDING_MODEL)
    print(f"model: {EMBEDDING_MODEL}, on {model.device}, saving to {model_folder()}")
    total = 0
    for book in load_books():
        chunks = load_chunks(book)
        start = time.perf_counter()
        vectors = embed_chunks(model, chunks)
        seconds = time.perf_counter() - start
        save_vectors(book, chunks, vectors)
        loaded = load_vectors(book, chunks)
        size = (model_folder() / f"{book_name(book)}.npy").stat().st_size
        total += len(chunks)
        print(book["file"])
        print(f"    {len(chunks)} chunks embeded in {seconds:.1f} s, vectors {vectors.shape}," 
              f"{size / 1024**2:.1f} MB)")
        print(f"    read back exactyl the same: {np.array_equal(loaded,  vectors)}")
    print(f"{total} chunks in all")