# Search

| Passages searched | Results per question | Method |
|---:|---:|---|
| 4,223 | 5 | Dense search |

For every question, search picks the 5 passages that match it best. The answer model only reads
these 5, so when search misses the right passage, the answer can't be good either.

## How it works

### Dense search: by meaning

The question is turned into a vector with the same model as the passages. Its score with each
passage is a dot product, and the 5 highest scores are the results. Because it compares meaning, it
works even when the book uses other words than the question.

<details open>
<summary>Code: <code>top_k</code>, <code>dense_search</code> in <code>search.py</code></summary>

```python
def top_k(scores, chunks, k=TOP_K):                                  # NEW
    """The k chunks with the highest scores: a list of (score, chunk), best first."""
    best = np.argsort(scores)[::-1][:k]   # positions of the k highest scores
    return [(float(scores[i]), chunks[i]) for i in best]


def dense_search(question, model, chunks, vectors, k=TOP_K):         # CHANGED: was search
    """Search by meaning: the chunks whose vectors are closest to the question's vector."""
    scores = vectors @ embed_question(model, question)   # one score per chunk
    return top_k(scores, chunks, k)
```

From [`search.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/search.py)

</details>

### Keyword search: BM25

BM25 is classic keyword search. It scores a passage by the words it shares with the question, and
rare words like `predict` count for much more than common ones like `model`. It is good when the
question has an exact name, a function or a number in it.

<details>
<summary>Code: <code>tokenize</code>, <code>build_bm25</code>, <code>bm25_search</code> in <code>search.py</code></summary>

```python
def tokenize(text):                                                  # NEW
    """Lowercase words and numbers: 'Call predict() on 16-bit data' -> ['call', 'predict', 'on', '16', 'bit', 'data']."""
    return re.findall(r"\w+", text.lower())


def build_bm25(chunks):                                              # NEW
    """A BM25 index of every chunk's words: position n is chunks[n]."""
    return BM25Okapi([tokenize(chunk["text"]) for chunk in chunks])


def bm25_search(question, bm25, chunks, k=TOP_K):                    # NEW
    """Search by words: the chunks that share the most (and the rarest) words with the question."""
    scores = bm25.get_scores(tokenize(question))   # one score per chunk
    return top_k(scores, chunks, k)
```

From [`search.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/search.py)

</details>

### Hybrid search

Hybrid search runs both and merges their top-50 lists with reciprocal rank fusion. A passage gets
1 / (60 + rank) from each list it appears in, and these are added up. Since it only uses the ranks,
it doesn't matter that the two methods give scores on completely different scales.

<details>
<summary>Code: <code>hybrid_search</code> in <code>search.py</code></summary>

```python
def hybrid_search(question, model, bm25, chunks, vectors, k=TOP_K):      # NEW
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
```

From [`search.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/search.py)

</details>

### Reranking

A reranker (`BAAI/bge-reranker-base`) reads the question and one passage together and gives the pair
a score. I used it as a second step: take the top 20 from a first search, score them again and keep
the best 5.

<details>
<summary>Code: <code>rerank</code> in <code>search.py</code></summary>

```python
def rerank(question, results, reranker, k=TOP_K):                       # NEW
    """Re-score the candidates with a cross-encoder (question + chunk read together), keep the k best."""
    pairs = [(question, chunk["text"]) for score, chunk in results]
    scores = reranker.predict(pairs)   # one score per candidate
    best = np.argsort(scores)[::-1][:k]
    return [(float(scores[i]), results[i][1]) for i in best]
```

From [`search.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/search.py)

</details>

## Papers

By default the app searches books and papers together. Their vectors are stacked into one table, so
one search goes over all 4,223 passages. You can also choose to search only the books or only the
papers.

## Why dense search

I tested every method with Qwen3-Embedding-4B on 71 questions about the first four books, where I
knew the answers:

| Method | Found in top 5 | Ranking (MRR@5) |
|---|---:|---:|
| **Dense** | **99%** | **0.88** |
| BM25 | 90% | 0.76 |
| Hybrid | 94% | 0.85 |
| Dense + reranking | 96% | 0.82 |
| BM25 + reranking | 92% | 0.77 |
| Hybrid + reranking | 94% | 0.79 |

I expected hybrid search to win, because that's what most guides recommend, and with the weaker
bge-small model hybrid plus reranking was actually my default for a while. With Qwen3, plain dense
search came out on top. I think the reason is my questions: most of them ask about concepts in my own
words, and all the books use the same ML vocabulary, so BM25 finds many passages that share words
with the question but don't answer it. Dense is also the fastest. I kept the other methods in the
code, so I can still run them by name.

## The final output

These are the 5 results for "What is retrieval-augmented generation?" when searching books and
papers together:

<details open>
<summary>Output: <code>dense_search</code> top 5</summary>

```text
score  passage                                         pages    section
0.751  huyen_ai-engineering_1e-0247                    253–255  RAG
0.699  chollet_deep-learning-with-python_3e-0580       501–502  16.4 Going further with LLMs
0.696  lewis_retrieval-augmented-generation_2020-0002  1–2      Introduction
0.680  lewis_retrieval-augmented-generation_2020-0004  2–3      Methods
0.673  lewis_retrieval-augmented-generation_2020-0038  19       Retrieval Collapse
```

</details>

Huyen's RAG section comes first, and three of the five are from the original RAG paper by Lewis et
al. These 5 passages, with their pages and sections, go to the answer model.
