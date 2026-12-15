import time

import torch
from sentence_transformers import SentenceTransformer

from ml_assistant_rag.config import load_books
from ml_assistant_rag.processed_books import load_chunks

MODEL = "BAAI/bge-small-en-v1.5"
QUERY_INSTRUCTIONS = "Represent this sentence for searching relevant passages: "
QUESTION = "What is retrieval-augmented generation?"
BOOK = 1
BATCH_SIZE = 32
TOP = 3

model = SentenceTransformer(MODEL, device="cuda")
print(f"model: {MODEL}, on {model.device}, reads at most {model.max_seq_length} tokens, "
      f"vectors of{model.get_embedding_dimension()} numbers")

book = load_books()[BOOK]
chunks = load_chunks(book)
texts = [chunk["text"] for chunk in chunks]

start = time.perf_counter()
vectors = model.encode(texts, batch_size=BATCH_SIZE, normalize_embeddings=True)
seconds = time.perf_counter() - start

print(f"{book['file']}: {len(texts)} chunks embedded in {seconds:.1f} s")
print(f"    vectors: shape {vectors.shape}, type {vectors.dtype}")
print(f"    length of the first vector: {(vectors[0] ** 2).sum() ** 0.5:.4f}")
print(f"    first 5 numbers of the first vector: {vectors[0][:5]}")
print(f"    most GPU memory used: {torch.cuda.max_memory_allocated() / 1024 ** 2:.1f} MiB")

question_vector = model.encode([QUERY_INSTRUCTIONS + QUESTION], normalize_embeddings=True)[0]
scores = vectors @ question_vector
print(f"question: {QUESTION!r}")
for i in scores.argsort()[::-1][:TOP]:
    chunk = chunks[i]
    print(f"    {scores[i]:.3f}  {chunk['id']}, pages {chunk['first_page']}-{chunk['last_page']}, "
          f"section {chunk['section']!r}: {chunk['text'][:60]!r}")