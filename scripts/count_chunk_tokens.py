import statistics

from transformers import AutoTokenizer

from ml_assistant_rag.config import load_books
from ml_assistant_rag.processed_books import load_chunks

MODEL = "BAAI/bge-small-en-v1.5"
MAX_TOKENS = 512 # bge-small reads at most this mnay tokens
SHOW_LONG = 10 # how many too long chunks to list per book
SHOW_TOKENS = 40 # how many tokens of one example chunk to print

tokenizer = AutoTokenizer.from_pretrained(MODEL)

for book in load_books():
    chunks = load_chunks(book)
    texts = [chunk["text"] for chunk in chunks]
    token_ids = tokenizer(texts)["input_ids"]
    counts = [len(ids) for ids in token_ids]

    too_long = [(chunk, count) for chunk, count in zip(chunks, counts) if count > MAX_TOKENS]
    per_word = sum(counts) / sum(chunk["words"] for chunk in chunks)

    print(book["file"])
    print(f"    {len(chunks)} chunks, tokens: median {statistics.median(counts)}, largest {max(counts)}")
    print(f"    tokens per word: {per_word:.2f}")
    print(f"    over {MAX_TOKENS} tokens: {len(too_long)}")
    for chunk, count in too_long[:SHOW_LONG]:
        print(f"    {chunk['id']} (pages {chunk['first_page']}-{chunk['last_page']}):" 
              f"{chunk['words']} words, {count} tokens: {chunk['text'][:50]!r}")

    middle = len(chunks) // 2
    print(f"    first {SHOW_TOKENS} tokens of {chunks[middle]['id']}:")
    print(f"    {tokenizer.convert_ids_to_tokens(token_ids[middle][:SHOW_TOKENS])}")