import re
import time
from collections import defaultdict
from typing import Literal

import numpy as np
from sentence_transformers import CrossEncoder, SentenceTransformer
from rank_bm25 import BM25Okapi

from ml_assistant_rag.config import EMBEDDING_MODEL, RERANK_MODEL, SEARCH_METHOD, load_books, load_papers
from ml_assistant_rag.embedder import load_vectors
from ml_assistant_rag.processed_books import book_name, load_chunks

Scope = Literal["books", "papers", "all"]
TOP_K = 5
CANDIDATES = 50   # how many chunks each method hands to the hybrid merge
RRF_K = 60        # the 60 in 1 / (60 + rank)
RERANK_CANDIDATES = 20   # how many chunks the reranker re-scores

# what a model wants in front of a question, if it doesn't bring its own
# Qwen3 models bring their own, bge-small needs this one, chunks get nothing
QUERY_INSTRUCTIONS = {"BAAI/bge-small-en-v1.5": "Represent this sentence for searching relevant passages: "}


def load_model(model_name=EMBEDDING_MODEL):
    """The embedding model, with its instruction for questions as the 'query' prompt."""
    model = SentenceTransformer(model_name)
    if model_name in QUERY_INSTRUCTIONS:
        model.prompts["query"] = QUERY_INSTRUCTIONS[model_name]
    return model


def combine_indexes(books, papers):
    """Put the book and paper chunks together, with their vectors in the same order."""
    book_chunks, book_vectors = books
    paper_chunks, paper_vectors = papers
    return book_chunks + paper_chunks, np.vstack((book_vectors, paper_vectors))


def load_index(model_name=EMBEDDING_MODEL, scope: Scope = "books"):
    """The chunks and vectors for 'books', 'papers' or 'all'. Picked before the search, so BM25 only counts words in that scope."""
    if scope == "all":
        return combine_indexes(load_index(model_name), load_index(model_name, "papers"))
    if scope not in ("books", "papers"):
        raise ValueError(f"Unknown search scope {scope!r}")
    documents = load_books() if scope == "books" else load_papers()
    if not documents:
        raise ValueError(f"No {scope} configured")
    chunks = []
    vectors = []
    for document in documents:
        passages = load_chunks(document)
        if scope == "papers" and any(
            c.get("source_type") != "paper" or c.get("book") != book_name(document)
            or c.get("arxiv_id") != document["arxiv_id"] for c in passages
        ):
            raise ValueError(f"{document['file']}: paper chunks do not match the catalog")
        rows = load_vectors(document, passages, model_name)
        if not passages or rows.ndim != 2 or rows.shape[0] != len(passages):
            raise ValueError(f"Invalid vectors or chunks for {document['file']}")
        vectors.append(rows)
        chunks.extend(passages)
    return chunks, np.vstack(vectors)


def embed_question(model, question):
    """The question's vector, with the model's 'query' prompt in front."""
    return model.encode([question], prompt_name="query", normalize_embeddings=True)[0]

def top_k(scores, chunks, k=TOP_K):
    """The k chunks with the highest scores: a list of (score, chunk), best first."""
    best = np.argsort(scores)[::-1][:k]   # positions of the k highest scores
    return [(float(scores[i]), chunks[i]) for i in best]


def dense_search(question, model, chunks, vectors, k=TOP_K):
    """Search by meaning: the chunks whose vectors are closest to the question's vector."""
    scores = vectors @ embed_question(model, question)   # one score per chunk
    return top_k(scores, chunks, k)


def tokenize(text):
    """Lowercase words and numbers: 'Call predict() on 16-bit data' -> ['call', 'predict', 'on', '16', 'bit', 'data']."""
    return re.findall(r"\w+", text.lower())


def build_bm25(chunks):
    """A BM25 index of every chunk's words: position n is chunks[n]."""
    return BM25Okapi([tokenize(chunk["text"]) for chunk in chunks])


def bm25_search(question, bm25, chunks, k=TOP_K):
    """Search by words: the chunks that share the most (and the rarest) words with the question."""
    scores = bm25.get_scores(tokenize(question))   # one score per chunk
    return top_k(scores, chunks, k)


def hybrid_search(question, model, bm25, chunks, vectors, k=TOP_K):
    """Run dense and BM25, merge their rankings with reciprocal rank fusion (RRF)."""
    fused = defaultdict(float)   # chunk id -> RRF score
    by_id = {}                   # chunk id -> chunk
    for results in (dense_search(question, model, chunks, vectors, CANDIDATES),
                    bm25_search(question, bm25, chunks, CANDIDATES)):
        for rank, (score, chunk) in enumerate(results, start=1):
            fused[chunk["id"]] += 1 / (RRF_K + rank)
            by_id[chunk["id"]] = chunk
    best = sorted(fused, key=fused.__getitem__, reverse=True)[:k]
    return [(fused[chunk_id], by_id[chunk_id]) for chunk_id in best]


def rerank(question, results, reranker, k=TOP_K):
    """Re-score the candidates with a cross-encoder (question + chunk read together), keep the k best."""
    pairs = [(question, chunk["text"]) for score, chunk in results]
    scores = reranker.predict(pairs)   # one score per candidate
    best = np.argsort(scores)[::-1][:k]
    return [(float(scores[i]), results[i][1]) for i in best]


def search(method, question, model, bm25, reranker, chunks, vectors, k=TOP_K):
    """Run one search method by name. 'dense+rerank' = dense's top 20, re-scored by the reranker."""
    if method.endswith("+rerank"):
        first = method.removesuffix("+rerank")
        candidates = search(first, question, model, bm25, reranker, chunks, vectors, RERANK_CANDIDATES)
        return rerank(question, candidates, reranker, k)
    if method == "dense":
        return dense_search(question, model, chunks, vectors, k)
    if method == "bm25":
        return bm25_search(question, bm25, chunks, k)
    if method == "hybrid":
        return hybrid_search(question, model, bm25, chunks, vectors, k)
    raise ValueError(f"unknown search method: {method!r}")


if __name__ == "__main__":
    QUESTIONS = ["What retrieval-augmented generation?",
                 "How do Chollet and Huyen describe RAG?",
                 "How does batch normalization work?",
                 "What is the bias-variance tradeoff?",
                 "What is top-k retrieval?",
                 "What is augmented prompt?"]
    model = load_model()
    chunks, vectors = load_index()
    bm25 = build_bm25(chunks)
    reranker = CrossEncoder(RERANK_MODEL) if "rerank" in SEARCH_METHOD else None
    print(f"{SEARCH_METHOD} with {EMBEDDING_MODEL} on {model.device}: {len(chunks)} chunks")
    for question in QUESTIONS:
        start = time.perf_counter()
        results = search(SEARCH_METHOD, question, model, bm25, reranker, chunks, vectors)
        ms = (time.perf_counter() - start) * 1000
        print(f"\n{question!r} ({ms:.0f} ms)")
        for score, chunk in results:
            book = chunk["book"].split("_")[0] # keep the first name of the book
            print(f"    {score:.3f}  {book:8} pp. {chunk['first_page']}-{chunk['last_page']:6} "
                  f"{chunk['section'] or chunk['chapter']!r:.50}  {chunk['text'][:50]!r}")
