import time

import numpy as np
from sentence_transformers import SentenceTransformer, sentence_transformer
from sentence_transformers.util import normalize_embeddings

from ml_assistant_rag.config import EMBEDDING_MODEL, load_books
from ml_assistant_rag.embedder import load_vectors
from ml_assistant_rag.processed_books import load_chunks

TOP_K = 5

# What each model wants in front of a question. Chunks get nothing in front.

QUERY_INSTRUCTIONS = {"BAAI/bge-small-en-v1.5": "Represent this sentence for searching relevant passages: "}

def load_index():
    """All books' chunks and vectors in one table: row n of vectors is chunks[n]."""
    chunks = []
    vectors = []
    for book in load_books():
        book_chunks = load_chunks(book)
        vectors.append(load_vectors(book, book_chunks))
        chunks.extend(book_chunks)
    return chunks, np.vstack(vectors)

def embed_question(model, question):
    """The questions's vector, with the model's instruction in front."""
    instruction = QUERY_INSTRUCTIONS.get(EMBEDDING_MODEL, "")
    return model.encode([instruction + question], normalize_embeddings=True)[0]

def search(question, model, chunks, vectors, k=TOP_K):
    """The k chunks closest to the question: a list of (score, chunk), best first."""
    scores = vectors @ embed_question(model, question) # one score per chunk
    best = np.argsort(scores)[::-1][:k] # postition of the k highest scores
    return[(float(scores[i]), chunks[i]) for i in best]

if __name__ == "__main__":
    QUESTIONS = ["What retrieval-augmented generation?",
                 "How do Chollet and Huyen describe RAG?",
                 "How does batch normalization work?",
                 "What is the bias-variance tradeoff?",
                 "What is top-k retrieval?",
                 "What is augmented prompt?"]
    model = SentenceTransformer(EMBEDDING_MODEL)
    chunks, vectors = load_index()
    print(f"{EMBEDDING_MODEL} on {model.device}: {len(chunks)} chunks, vectors {vectors.shape}")
    for question in QUESTIONS:
        start = time.perf_counter()
        results = search(question, model, chunks, vectors)
        ms = (time.perf_counter() - start) * 1000
        print(f"\n{question!r} ({ms:.0f} ms)")
        for score, chunk in results:
            book = chunk["book"].split("_")[0] # keep the first name of the book
            print(f"    {score:.3f}  {book:8} pp. {chunk['first_page']}-{chunk['last_page']:6} "
                  f"{chunk['section'] or chunk['chapter']!r:.50}  {chunk['text'][:50]!r}")