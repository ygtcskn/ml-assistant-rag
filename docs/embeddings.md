# Embedding notes

How I turn my chunks (and later the questions) into vectors for search. The chunks
themselves are described in `chunking.md`.

## Some basics I want to remember

- **The model reads tokens, not words.** Every model has its own tokenizer that cuts text into
  pieces from its own vocabulary. Rare words, code and math become several pieces. The token
  limit (e.g. 512) counts these pieces, so "300 words" is only a guess at the real size.
- **I don't tokenize the text myself and save it.** The model's `encode()` tokenizes each text
  itself. I only use the tokenizer to **measure** (how many tokens is each chunk?). Old NLP steps
  like lowercasing, removing stop words or stemming are for keyword search (BM25), not for
  embeddings.
- **Questions and chunks must be embedded with the same model.** Each model has its own "map of
  meaning", and vectors from two models can't be compared, even if they have the same length.
- **But I'm not stuck with one model.** Switching means embedding all chunks again (minutes for
  ~3,000 chunks). The chunks don't change. So the model name should be a setting, and the vectors
  should be saved in a folder per model, so I can keep several indexes side by side.
- Only the embedding model has to match. A reranker (later) and the LLM that writes the answer
  read the plain text, so they can be anything.

## My machine

My PC has an **RTX 4070 Super (12 GB of video memory)**, so even bigger local models are fast.
On Windows a normal PyTorch install is CPU-only, so I need the **CUDA build** from PyTorch's own
package index, and `torch.cuda.is_available()` must say `True` before anything else.

**Setup done:**
- `nvidia-smi`: driver 621.24, `CUDA UMD Version: 13.5` (the newest CUDA my driver can run),
  12,282 MiB, about 1.5 GB already used by Windows and open apps. No separate CUDA Toolkit
  needed, the PyTorch package brings its own CUDA parts.
- `pyproject.toml` points `torch` to PyTorch's `cu134` package index (`[tool.uv.sources]` +
  `[[tool.uv.index]]` with `explicit = true`, so only `torch` comes from there), then `uv add torch`.
- Check: `2.15.0+cu134 True NVIDIA GeForce RTX 4070 SUPER`. The CUDA build is installed and
  Python can use the GPU.
- Why not JAX: `sentence-transformers` and the models I picked are PyTorch-only, and JAX's GPU
  builds need Linux (WSL2 on Windows). PyTorch is only the engine under `sentence-transformers`
  here, so I'll hardly write PyTorch code myself.

## Real token counts of my chunks (`count_chunk_tokens.py`)

`uv add sentence-transformers` (brings `transformers`). `scripts/count_chunk_tokens.py` loads
only bge-small's tokenizer (`AutoTokenizer`), tokenizes every saved chunk and counts the tokens,
including `[CLS]` and `[SEP]`, which bge adds to every text and which count toward the 512.

| Book | Chunks | Median tokens | Largest | Tokens per word | Over 512 |
|---|---|---|---|---|---|
| Chollet | 698 | 409 | 961 | 1.64 | **190 (27%)** |
| Huyen | 587 | 367 | 598 | 1.35 | 8 (1%) |
| Géron | 956 | 387 | 1,197 | 1.57 | **147 (15%)** |
| Dixon | 747 | 392 | 718 | 1.52 | 59 (8%) |

- **My guess of 1.3 tokens per word was too low.** Only Huyen is close (1.35). So 300 words is
  often more than 512 tokens: **404 of 2,988 chunks (14%)** are too long. bge-small would cut
  off their end without a warning, and that part could never be found by search.
- **What's too long:** code (Chollet's listings, Géron's `>>>` sessions, up to 845 tokens for 240
  words), math (Dixon `'E[f∗|X, Y, X∗] = …'`), Dixon's reference lists (names, years, page
  numbers), Huyen tables. Plus some prose chunks that have code or numbers inside.
- **What the tokens look like:** everything is lowercased, the first token is `[CLS]`, and rare
  words become pieces with `##`: `numpy` → `nu ##mp ##y`, `1024` → `102 ##4`, `stochastic` →
  `st ##och ##astic`, `divulge` → `di ##vu ##lge`. Punctuation is its own token. That's why
  code and math use so many tokens per word.
- Messages on the first run: a note that I'm not logged in to Hugging Face (fine for public
  models), a Windows symlink warning (the cache just uses a bit more disk), and the tokenizer
  warning `538 > 512`, which is exactly what this script measures.

## First try with bge-small (`try_embedding.py`)

`scripts/try_embedding.py` loads bge-small with `SentenceTransformer(..., device="cuda")`, embeds
Huyen's 477 chunks (version 2) in batches of 32 and saves nothing. Then it embeds one question and
prints the 3 chunks with the highest scores.

- **Vectors are normalized** (`normalize_embeddings=True`, length 1), so the dot product of two
  vectors is their cosine similarity. One `vectors @ question_vector` gives a score for every chunk.
- **Questions get bge's instruction in front:** `"Represent this sentence for searching relevant
  passages: "`. Chunks go in as they are. The model's built-in prompts are empty in
  sentence-transformers 6.3, so I add it by hand.

Result:
- On `cuda:0`, reads at most **512 tokens**, vectors of **384 numbers**.
- **477 chunks in 1.5 s**, shape (477, 384), `float32`, first vector length 1.0000.
- At most **424 MiB of GPU memory**, so this model is tiny for my 12 GB card.
- **"What is retrieval-augmented generation?"** found three chunks from Huyen's "RAG" section:
  0.792 for 0247 (pp. 253–255, the one that starts with the heading `RAG` and "RAG is a technique
  that…"), then 0266 (0.754) and 0264 (0.744). The best one is exactly the section's opening chunk.
- The model name has to be exact: a typo (`bge_small` with an underscore) gave "Repository Not
  Found" and a confusing message about logging in. No login needed for public models.

## Embedding and saving all chunks (`embedder.py`)

- `config.py` has two new settings: `EMBEDDINGS_DIR` (`data/embeddings`) and `EMBEDDING_MODEL`
  (`BAAI/bge-small-en-v1.5`). Switching models is a one-line change.
- `src/ml_assistant_rag/embedder.py`: `embed_chunks` (normalized, batches of 32), `save_vectors`
  and `load_vectors`. Each model gets its own folder (`data/embeddings/bge-small-en-v1.5/`), and
  each book two files there:
  - `<book>.npy`: the vectors, row *n* = chunk *n* of `<book>.chunks.jsonl`.
  - `<book>.meta.json`: model, number of chunks, dimension and a **fingerprint** (SHA-256 of every
    chunk's id and text, first 16 characters). `load_vectors` stops with an error if the
    fingerprint doesn't match the current chunks, so after re-chunking I can't search with old
    vectors by mistake. Ids alone wouldn't catch that, because `…-0001` exists after re-chunking too.
- No `device="cuda"`: `SentenceTransformer` takes the GPU when there is one, the CPU otherwise.
- `data/embeddings` is git-ignored by the `data/**/*` rule.

`uv run python -m ml_assistant_rag.embedder`:

| Book | Chunks | Seconds | Vectors | Size |
|---|---|---|---|---|
| Chollet | 714 | 2.2 | (714, 384) | 1.0 MB |
| Huyen | 477 | 1.6 | (477, 384) | 0.7 MB |
| Géron | 946 | 2.6 | (946, 384) | 1.4 MB |
| Dixon | 698 | 1.9 | (698, 384) | 1.0 MB |

- **All 2,835 chunks in about 8 seconds** on the GPU, **about 4 MB** of vectors (`float32`:
  384 × 4 bytes = 1.5 KB per chunk).
- Saved and read back exactly the same in all four books.

## A map of the embedding space (`plot_embeddings.py`)

384 numbers can't be drawn, so `scripts/plot_embeddings.py` squashes all 2,835 vectors to 2 with
**t-SNE** (scikit-learn, `metric="cosine"`, `init="pca"`, `perplexity=30`, `random_state=42`)
and saves an interactive plotly map to `data/plots/<model>_tsne.html`: one dot per chunk,
coloured by book, with chapter, section, pages and the chunk's start on hover. The map is in
`data/` because it holds the books' text.

- PCA keeps the 2 directions where vectors differ most (clusters overlap), t-SNE keeps
  neighbours (good for seeing groups), UMAP is similar to t-SNE but needs another package.
- **t-SNE keeps neighbours, not distances:** dots close together are similar, but the distance
  between clusters and their sizes mean little.
- `plotly.express` needs pandas. Added numpy, plotly, pandas and scikit-learn as dependencies.

## First search over all books (`search.py`)

`src/ml_assistant_rag/search.py`:
- `load_index()` loads every book's chunks and vectors (with the fingerprint check) into one
  table: 2,835 rows, row *n* = `chunks[n]`.
- `QUERY_INSTRUCTIONS`: what each model wants in front of a question (bge's "Represent this
  sentence for searching relevant passages: "), so the Qwen models can get their own later.
- `search(question, model, chunks, vectors, k=5)`: `vectors @ question_vector`, then the 5
  highest scores (`np.argsort(...)[::-1][:5]`). Returns `(score, chunk)` pairs, best first.
  **Top-k**, not a score threshold (bge's scores are squeezed together, a threshold would need
  tuning per model).

First try with 6 questions:

| Question | Top 5 | Scores |
|---|---|---|
| What (is) retrieval-augmented generation? | Chollet 16.4 "Going further with LLMs" (pp. 501–502), then 4 chunks from Huyen's "RAG" section, incl. its opening chunk | 0.795 – 0.743 |
| How do Chollet and Huyen describe RAG? | **All 5 from Huyen**, one off topic ("When to Finetune") | 0.607 – 0.556 |
| How does batch normalization work? | Chollet 9.3 "Batch normalization" ×2, a Chollet code chunk, Géron's Batch Norm chunks ×2 | 0.885 – 0.814 |
| What is the bias-variance tradeoff? | Dixon "5 The Bias–Variance Tradeoff" (heading chunk), Dixon 4, Géron "Learning Curves", 2 weaker Dixon time-series chunks | 0.847 – 0.688 |
| What is top-k retrieval? | Huyen "RAG" ×3, Chollet mini-GPT (a code/sample chunk), Géron attention (keys matrix) | 0.702 – 0.687 |
| What is augmented prompt? | Huyen prompting chunks ×3, Chollet "limitations of deep learning" ×2 | 0.724 – 0.686 |

- **Fast:** 253 ms for the first question (warming up), then **6–9 ms** per question.
- **Clear questions work well and find both books:** RAG (Chollet + Huyen), batch normalization
  (Chollet + Géron), bias–variance (Dixon + Géron). Clear hits score about **0.79–0.89**.
- **Chunks that start with their section heading often win** (Chollet 9.3, Dixon's
  bias–variance section, Huyen's RAG opening). Keeping headings with their text (chunking v2,
  step 3) pays off.
- **Author names don't work.** "How do Chollet and Huyen describe RAG?" returned only Huyen, with
  low scores (~0.56–0.61), and an off-topic chunk. The chunk texts don't say who wrote them, so
  the names in the question are just noise. Asking about a book should use the `book` field
  (a filter), not the embedding.
- **Unsure results have flat, lower scores** (~0.69–0.72 for "top-k retrieval" and "augmented
  prompt", #1 and #5 almost equal). "top-k" pulled in unrelated things that share words (keys in
  attention, a text-generation sample). Exact terms like this are where keyword search (BM25)
  could help: hybrid search later.
- A typo ("What retrieval-augmented generation?", no "is") made no difference.

## The test questions (`eval/questions.jsonl`)

72 questions, one JSON object per line: `id`, `source`, `type`, `question`, `answers` (a list of
`{book, pages: [first, last]}`, printed page numbers). 16 hand-picked (`h01`–`h16`: the first
drafts, 3 exact-term questions, 1 cross-book question that names authors and 1 the books don't
answer, with empty `answers`) and 56 generated (`g01`–`g56`): 14 random chunks per book, spread
over the book, skipping References, Exercises, Summary, Appendix A and chunks that are mostly
code or math; a question written for each chunk, its answer = that chunk's pages (`from_chunk`).
Generated questions are probably a bit easier, because they were written while reading the chunk.
No book text in the file, so it's in git. I still have to check them all in the PDFs.

## Baseline: bge-small, top 5 (`evaluate.py`)

`src/ml_assistant_rag/evaluate.py` runs every question through `search`, finds the rank of the
first right chunk (`is_right`: same book and the chunk's pages overlap the answer's pages) and
prints Hit@5 and MRR overall, per source, per book and per type, then the misses with the top 3
chunks that came back instead, and the best score for the unanswerable question.

| Group | Questions | Hit@5 | MRR |
|---|---:|---:|---:|
| **All** | **71** | **92%** | **0.79** |
| Hand / generated | 15 / 56 | 93% / 91% | 0.90 / 0.76 |
| Chollet / Huyen / Géron / Dixon | 15 / 20 / 16 / 16 | 93% / 90% / 88% / 94% | 0.75 / 0.85 / 0.66 / 0.85 |
| Code | 6 | **67%** | **0.50** |
| How-to | 7 | 86% | 0.64 |
| Concept | 21 | 90% | 0.73 |
| Fact | 6 | 83% | 0.72 |
| Definition, comparison, exact-term, cross-book | 11, 4, 3, 2 | 100% | 1.00 |

- **First right chunk at rank 1, 2, 3, 4, 5: 51, 7, 2, 3, 2**, missed 6. When search finds the
  answer, it's usually at the top (51 of 65 at rank 1).
- **Weakest: code (67%, MRR 0.50) and how-to.** Géron has the lowest MRR (0.66).
- Surprises: the 3 exact-term questions and "How do Chollet and Huyen describe RAG?" all hit at
  rank 1 (the author names didn't hurt this time, because the question is clear enough).

**The 6 misses:**

| Miss | What came back | Search failure or label problem? |
|---|---|---|
| h07: memory of a 10B model in 16-bit | the right section (Memory Bottlenecks) but pp. 323–325, not 328–329 | **Search:** the exact numbers ("10-billion", "16-bit") didn't count for much |
| g03: why `predict()` instead of calling the model | unrelated chunks | **Search:** a code name (`predict()`); keyword search should catch it |
| g37: why not fully connected layers for large images | Géron's chapter 14 **Exercises** (p. 496) and its **answer in Appendix A** (p. 739) | **Search:** the Exercises trap from `data_notes.md`, exactly as predicted |
| g21: chain-of-thought prompting | Chollet pp. 502–504 (16.4), then Huyen pp. 230–231 | **Label:** Chollet 502–503 also explains chain-of-thought; the answer list is missing it |
| g38: LSTM instead of SimpleRNN in Keras | Chollet 13.3 pp. 368–370 (LSTM in Keras) | **Label:** Chollet answers it too |
| g55: how IRL is used in finance | Dixon chapter 11's introduction (pp. 419–423) and summary (pp. 512–513) | **Label:** the question is broad; those pages are about IRL in finance too |

- So **3 real search failures** (numbers, a code name, Exercises), and **3 label problems** to fix
  in the questions file (add the other answers, or make g55 narrower).
- **Labels fixed after this run:** g21 + Chollet pp. 502–504, g38 + Chollet pp. 368–370, g55 +
  Dixon pp. 422–423 and 512–513. The numbers above are from before the fix; the next run is the
  corrected baseline.
- **The unanswerable question scored 0.733** (best: Chollet's RNN chunk). Real answers that were
  found weakly scored about the same (0.68–0.77), so **a score threshold can't tell "nothing
  relevant" from "weak match"** with bge-small. Top-k it stays.

## Options I looked at

- **Local models** (free, private, run with `sentence-transformers`): the bge family (small,
  base, large), e5, Snowflake arctic-embed, nomic-embed, gte, bge-m3, Qwen3-Embedding,
  all-MiniLM-L6-v2 (only 256 tokens, too short for my chunks), jina v3 (non-commercial license).
- **API models** (pay per use): OpenAI text-embedding-3, Voyage AI, Cohere, Google Gemini.
  Very good and cheap at my size, but I'd be sending the books' text to another company, and
  every question would need the internet and a key.

## Decision: three local models, small first

| Size | Model | Why |
|---|---|---|
| **Small** | `BAAI/bge-small-en-v1.5` | Tiny (33M), 512 tokens fits my ~300-word chunks, MIT license, runs fine without a GPU (good for a hosted demo). |
| **Medium** | `Qwen/Qwen3-Embedding-0.6B` | Much stronger for its size, Apache 2.0, reads long texts, still very fast on my GPU. Wants a short instruction in front of questions. |
| **Big** | `Qwen/Qwen3-Embedding-4B` | The best quality that fits my 12 GB card (about 8 GB). Shows how much better it can get, but too heavy for a cheap hosted demo. |

(Sizes and limits are from the model pages, not checked by my own code yet.)

**I start with the small one** and build the whole pipeline with it (embedding, search). The
medium and big ones come later, when I compare all three.

## Plan: how I'll compare the three

**A test set of questions** where I know where the answer is:
- About **50 questions written by me**, maybe more later (an LLM could write extra ones, but
  those tend to copy the chunk's words and need checking).
- Mixed types: definitions, how-to/code, facts and numbers, formula questions (my math test),
  every book, and some questions answered in two books.
- A question can have **more than one right answer** (e.g. batch normalization is in Géron and
  Chollet).
- Store each answer as **book + a short quote**, not as a chunk id, so the test set still works
  when I change the chunking (overlap, other sizes).
  **Changed (2026-12-16): book + printed page range instead of a quote.** A retrieved chunk is a
  hit if it's from the right book and its pages overlap the answer's pages. Easier to look up in
  the PDF, survives re-chunking too, and with no book text in the file it can be in git
  (`eval/questions.jsonl`). A bit loose when a page has more than one topic.

**Metrics** (top 5 chunks per question):
- **Hit@5:** was a right chunk in the top 5? (e.g. 41 of 50 = 82%)
- **MRR:** how high the right chunk was (rank 1 = 1, rank 2 = ½, rank 5 = ⅕, miss = 0), averaged.
- Also per question type and per book, not only the overall average.

**Fair comparison:** same chunks, same questions, same top 5. Only the model changes.

**Practical numbers too:** time to embed all chunks, time per question (GPU and CPU), GPU
memory, size of the stored vectors.

**How I'll decide:** a big win (e.g. 75% → 90%) is worth the bigger model. A difference of a
question or two out of 50 is probably chance, so then I keep the cheaper model or add more
questions.

**Later:** a second eval for the final answers (correct? sticks to the chunks? right page
citations?), probably graded by an LLM.

## Comparing the three models

`embedder.py` and `evaluate.py` now take the model name from the command line
(`embedder Qwen/Qwen3-Embedding-0.6B`, `evaluate dense Qwen/Qwen3-Embedding-0.6B`), and each model's
vectors go to their own folder. `search.py` gives every model its question instruction as the
`query` prompt: Qwen3 brings its own, bge-small gets its instruction added (`load_model`).
Check: bge-small `dense` still 96% / 0.84 after that change, so nothing broke.

**Embedding all 2,835 chunks** (GPU, Qwen loads in bfloat16 by itself):

| Model | Vector size | Time | Disk |
|---|---:|---:|---:|
| bge-small | 384 | ~8 s | ~4 MB |
| Qwen3-0.6B | 1024 | 63 s (16 / 11 / 19 / 17) | 11 MB |
| Qwen3-4B | 2560 | 308 s, ~5 min (105 / 47 / 83 / 73) | 28 MB |

The 4B model fit on my 12 GB card with batch size 32, no memory errors.

**Search quality, 71 questions, top 5:**

| Model | `dense` Hit@5 / MRR | Rank 1..5, missed | `hybrid+rerank` Hit@5 / MRR | ms per question (dense / hybrid+rerank) |
|---|---|---|---|---|
| bge-small | 96% / 0.84 | 54, 7, 2, 3, 2 – 3 | 97% / 0.79 | 8 / ~160 |
| Qwen3-0.6B | **99%** / 0.85 | 53, 10, 4, 3, 0 – 1 | 96% / 0.80 | 30 / 183 |
| Qwen3-4B | **99% / 0.88** | **56**, 10, 3, 0, 1 – 1 | 94% / 0.79 | 40 / 192 |

- **Both Qwen models alone find 70 of 71.** Qwen3-0.6B misses only h07 (numbers), Qwen3-4B
  misses only g09 (sequence models). bge-small's misses g03 (`predict()`) and g37 (the
  Exercises trap) are both found by Qwen.
- **Qwen3-4B puts the answer highest:** MRR 0.88, 56 of 71 at rank 1, how-to MRR 1.00, Géron
  0.92 (bge 0.70). Qwen3-0.6B is close (0.85).
- **The big surprise: with Qwen, hybrid + rerank is worse than dense alone** (96% / 94% vs 99%).
  The reranker and BM25 bring back the same misses for every model: g12, g30, g09, and g17 for
  4B. The reranker scored the right chunk low for g30 and g17 (all candidates ≤ 0.11), and for
  g12 it prefers Géron's ensemble chapter (probably a label problem). So with a good embedding
  model, **the reranker becomes the weak link** (on my questions and labels).
- **Weak spots of Qwen:** the question that names authors ("How do Chollet and Huyen describe
  RAG?") drops to rank 3 (bge: rank 1); facts are a bit lower with 0.6B (MRR 0.67).
- **Unanswerable question:** best score 0.47 (0.6B) / 0.43 (4B), real misses' top scores around
  0.63–0.67. Lower than bge's 0.733, but still no clear gap for a threshold.
- **Cost:** 4B vs 0.6B = same Hit@5, +0.03 MRR (about 2 questions moved up), for 5× the
  embedding time, 2.5× the disk, ~8 GB instead of ~1–2 GB of GPU memory, and slower questions.
- With 71 questions one question is 1.4 points, so 96% vs 99% is 68 vs 70 questions: real, but
  small. The gap between the methods is clearer than the gap between the two Qwen models.

### Every model with every method

To see whether BM25 or the reranker is the problem, I also ran `hybrid` and `dense+rerank` with
both Qwen models. Hit@5 / MRR (missed), 71 questions:

| Method | bge-small | Qwen3-0.6B | Qwen3-4B | Doesn't change with the model |
|---|---|---|---|---|
| `dense` | 96% / 0.84 (3) | **99% / 0.85 (1)** | **99% / 0.88 (1)** | |
| `hybrid` | 93% / 0.83 (5) | 94% / 0.86 (4) | 94% / 0.85 (4) | |
| `dense+rerank` | 94% / 0.78 (4) | 97% / 0.82 (2) | 96% / 0.82 (3) | |
| `hybrid+rerank` | 97% / 0.79 (2) | 96% / 0.80 (3) | 94% / 0.79 (4) | |
| `bm25` | | | | 90% / 0.76 (7) |
| `bm25+rerank` | | | | 92% / 0.77 (6) |

ms per question: dense 8 / 30 / 40, hybrid ~20 / 35 / 45, anything with rerank ~155–192.

**What each part costs with Qwen** (compared to dense alone):
- **BM25 (equal weight in hybrid) costs g09, g12, g17 and g35, with every model.** These are
  exactly the 4 questions BM25 alone misses: its wrong chunks push the right ones out of the top 5.
  Hybrid does put the most answers at rank 1 (57 with 0.6B, the highest of all runs), so its MRR
  stays high (0.86), but it finds fewer.
- **The reranker costs g12 and g30, with every model** (+ g09 with 4B). For g30 it scores every
  candidate ≤ 0.11, whatever search found; for g12 it prefers other chunks (Géron's GPU page at
  0.90, the ensemble chapter at 0.87). It also lowers MRR every time (0.85 → 0.82, 0.88 → 0.82).
- **With the reranker on top, 0.6B and 4B give almost the same result** (0.82 MRR both): the
  reranker decides the order, so the better embedding model barely matters any more.
- **The reranker is great at one thing:** "nothing relevant". The unanswerable question gets
  0.006 with rerank, real answers mostly 0.8–0.9.

**So: with Qwen embeddings, adding BM25 or the reranker makes search worse on my questions.**
Dense alone is the best and the simplest. (Some of the reranker's "misses" may be label gaps, like
g12; checking the labels could narrow the gap, but not turn it around.)

**Original four-book default** was Qwen3-Embedding-0.6B with plain dense search (`EMBEDDING_MODEL` and
`SEARCH_METHOD = "dense"` in `config.py`). Best Hit@5 (99%, tied with 4B), MRR 0.85 (4B: 0.88,
about 2 questions), 30 ms per question, ~2 GB of GPU memory, which leaves room for a local LLM
later. Qwen3-4B stays the "best quality" option; bge-small the CPU-only option for a hosted demo.

**Check after the original switch:** `evaluate` with no arguments ran `dense (Qwen/Qwen3-Embedding-0.6B)`:
99% / 0.85, 32 ms per question, same as before. The 6 test questions in `search.py` (~30 ms each,
the first ~240 ms while the GPU warms up), compared to bge-small's first search:
- "What retrieval-augmented generation?": Huyen's RAG section (pp. 253–255) **and** Chollet's
  (pp. 501–502) in the top 2.
- Batch normalization: Chollet 9.3 and Géron, mixed. Bias–variance: Géron and Dixon.
- "What is top-k retrieval?": Huyen p. 267 (retrieval) first, top-k sampling (pp. 94–95) at rank 4.
- Still weak: "How do Chollet and Huyen describe RAG?" gives only Huyen (the author names don't
  help, a book filter would), and "What is augmented prompt?" finds prompt engineering, not RAG.
- Scores are lower than bge's (0.42–0.75 instead of ~0.7–0.85). Each model has its own scale;
  only the order matters.

## Five-book default after v0.2.0

The app and `evaluate` now use **Qwen3-Embedding-4B with dense search**. With the same 3,087
chunks, 4B retrieved a labeled page in the top five for 71 of 72 questions (MRR@5 0.871).
The 0.6B model retrieved one for 70 of 72 (MRR@5 0.837). The switch gained h07 and g35
and lost g09. Both models found all 18 additional cookbook examples.

## Still to do

- [x] Install PyTorch with CUDA and check `torch.cuda.is_available()` (2.15.0+cu134, True)
- [x] Install `sentence-transformers` and count the tokens of every chunk with bge-small's tokenizer (how many over 512?) (404 of 2,988: 190 / 8 / 147 / 59; 1.35–1.64 tokens per word)
- [x] Decide what to do about the chunks over 512 tokens (pack by tokens: chunking version 2 in `chunking.md`; now 2,835 chunks after all of version 2, 0 over 512)
- [x] Embed all chunks with bge-small and save the vectors (folder per model, model name as a setting) (2,835 chunks in ~8 s, ~4 MB, fingerprint check)
- [x] A simple search: question → top 5 chunks with book and pages (`search.py`, 6–9 ms per question)
- [ ] Later: a book filter for questions that name a book or author
- [ ] Later: hybrid search (BM25 + embeddings) for exact terms like "top-k" (moved to `search.md`)
- [ ] Write ~50 test questions (book + pages for each answer): **72 drafted** in `eval/questions.jsonl` (16 hand-picked, 56 generated from random chunks), still to check by me in the PDFs
- [x] Eval script: Hit@5 and MRR, per type and per book (`evaluate.py`; baseline bge-small: Hit@5 92%, MRR 0.79 on 71 questions)
- [x] Fix the 3 label problems (g21 + Chollet 502–504, g38 + Chollet 368–370, g55 + Dixon 422–423 and 512–513)
- [ ] Check the rest of the questions in the PDFs
- [ ] Skip Exercises and Appendix A (exercise answers) in the chunks (g37 hit the trap)
- [ ] Save each eval run to a file, so runs can be compared side by side
- [x] Embed with Qwen3-Embedding-0.6B and Qwen3-Embedding-4B, and compare all three (both Qwen 99% dense; 4B best MRR 0.88; hybrid + rerank worse than dense with Qwen)
- [x] Set `EMBEDDING_MODEL` to Qwen3-Embedding-4B and keep `SEARCH_METHOD` set to dense.
- [ ] Later: try an API model as a "best case" reference, and a reranker
