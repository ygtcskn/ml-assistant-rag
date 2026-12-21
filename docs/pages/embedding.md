# Embedding

| Passages embedded | Numbers per vector | Model |
|---:|---:|---|
| 4,223 | 2,560 | Qwen3-Embedding-4B |

An embedding is a list of numbers (a vector) that a model makes from a piece of text. Texts with a
similar meaning get similar vectors. That way a question can find the right passage even if the book
uses different words than I do.

![Map of all 4,223 passages, embedded with Qwen3-Embedding-4B](../images/embedding_space.png)

Each dot is one passage. I squashed its 2,560 numbers down to 2 with t-SNE, so dots that are close
together have a similar meaning. Each colour is one book or paper (books are circles, papers are
diamonds).

## How it works

### Choosing a model

I wanted the embedding to run locally, so the books' text doesn't get sent to another company. It
all runs on my own PC, which has an NVIDIA RTX 4070 Super with 12 GB of GPU memory. I built the whole
pipeline with a small model first and then compared three models on the same 2,835 passages (the
times are on this GPU):

| Model | Numbers per vector | Build time | Saved vectors |
|---|---:|---:|---:|
| `BAAI/bge-small-en-v1.5` | 384 | about 8 s | 4 MB |
| `Qwen/Qwen3-Embedding-0.6B` | 1,024 | 63 s | 11 MB |
| `Qwen/Qwen3-Embedding-4B` | 2,560 | 308 s | 28 MB |

To decide between them I used search tests, which are further down this page.

### Turning passages into vectors

The passages are embedded in batches of 32 on the GPU. I normalize every vector to length 1, which
means the similarity between two texts is just their dot product.

<details open>
<summary>Code: <code>embed_chunks</code> in <code>embedder.py</code></summary>

```python
def embed_chunks(model, chunks, batch_size=BATCH_SIZE):
    """One normalized vector per chunk, in the same order as the chunks."""
    texts = [chunk["text"] for chunk in chunks]
    return model.encode(texts, batch_size=batch_size, normalize_embeddings=True)
```

From [`embedder.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/embedder.py)

</details>

### Questions get a prompt

A question has to be embedded with the same model as the passages, but it gets a short instruction
in front of it. The Qwen models have their own instruction built in, and for bge-small I add it
myself. The passages go in without any instruction.

<details>
<summary>Code: <code>QUERY_INSTRUCTIONS</code>, <code>load_model</code> in <code>search.py</code></summary>

```python
QUERY_INSTRUCTIONS = {"BAAI/bge-small-en-v1.5": "Represent this sentence for searching relevant passages: "}


def load_model(model_name=EMBEDDING_MODEL):                                      # NEW
    """The embedding model, with its instruction for questions as the 'query' prompt."""
    model = SentenceTransformer(model_name)
    if model_name in QUERY_INSTRUCTIONS:
        model.prompts["query"] = QUERY_INSTRUCTIONS[model_name]
    return model
```

From [`search.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/search.py)

</details>

### Saving and checking the vectors

Every model gets its own folder, so I can keep several indexes next to each other. Together with the
vectors I save a fingerprint made from all passage ids and texts. This protects me from my own
mistakes: if I change the chunking and forget to embed again, loading the old vectors stops with an
error. Without it, they would quietly point to the wrong passages.

<details>
<summary>Code: <code>fingerprint</code> in <code>embedder.py</code></summary>

```python
def fingerprint(chunks):
    """A short code made from every chunk's id and text. It changes if any chunk changes."""
    digest = hashlib.sha256()
    for chunk in chunks:
        digest.update((chunk["id"] + "\n" + chunk["text"] + "\n").encode("utf-8"))
    return digest.hexdigest()[:16]
```

From [`embedder.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/embedder.py)

</details>

## Papers

The papers are embedded with the same model and saved the same way, which is what lets me search
books and papers together.

## Why Qwen3-Embedding-4B

To compare the models I used questions where I already knew the answer (the book and the pages) and
checked if a right page came back in the top 5. With four books, the two Qwen models found the same
number (70 of 71). I went with 0.6B at first, because it needs a lot less GPU memory. When I added the
fifth book, I ran the test again:

| Model | Found in top 5 | Ranking (MRR@5) |
|---|---:|---:|
| `Qwen/Qwen3-Embedding-0.6B` | 70 of 72 | 0.837 |
| `Qwen/Qwen3-Embedding-4B` | **71 of 72** | **0.871** |

Both found almost everything. The difference was in the ranking: 4B put the right passage closer to
the top more often, and the passages at the top are the ones the answer model reads. That was enough
for me to switch to 4B, even though it takes about 8 GB of GPU memory instead of 1–2 GB.

## The final output

For every book and paper there are two files in `data/embeddings/Qwen3-Embedding-4B/`. The `.npy`
file holds the vectors. For Huyen's book that is 477 rows (one per passage) of 2,560 numbers each.
The `.meta.json` file records what the vectors were made from:

<details open>
<summary>Output: <code>huyen_ai-engineering_1e.meta.json</code></summary>

```json
{
 "model": "Qwen/Qwen3-Embedding-4B",
 "chunks": 477,
 "dimension": 2560,
 "fingerprint": "7779301d2ef15d78"
}
```

</details>
