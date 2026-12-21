# Search notes

How I find the right chunks for a question, and how the search methods compare. The
embeddings themselves (model, vectors, the t-SNE map) are in `embeddings.md`; this file is
about the search on top of them.

## Goal

Compare three ways to search the same 2,835 chunks, with the same test questions
(`../eval/questions.jsonl`) and the same eval (`evaluate.py`: Hit@5 and MRR), so the only thing
that changes between runs is the search method:

1. **Dense** (what I had first): search by meaning with bge-small vectors.
2. **BM25**: search by words.
3. **Hybrid**: run both and merge the two rankings.

## The three methods

**Dense search**
- The question gets bge's query instruction in front and becomes a vector; the score of a chunk
  is the dot product with its vector (= cosine, the vectors are normalized). Top 5 win.
- Good at meaning: finds the answer even if the words are different.
- Weak at exact tokens: numbers ("10-billion", "16-bit"), code names (`predict()`), rare terms.

**BM25** (keyword search, an improved TF-IDF)
- The question and every chunk are split into lowercase words (`tokenize`). A chunk scores
  higher when it has more of the question's words, and rare words (`predict`, `roberta`) count
  much more than common ones (`how`, `model`). Long chunks don't win just for being long.
- Good at exact words: names, code, numbers.
- Weak at different wording: "make a network faster" won't find a chunk that says "speed up
  inference".
- Library: `rank-bm25` (`BM25Okapi`, default settings k1 = 1.5, b = 0.75). Building the index
  for all chunks is done in memory when the program starts; nothing is saved.

**Hybrid search** (BM25 + dense, merged with reciprocal rank fusion, RRF)
- Run both searches, take each one's ranking, and give every chunk 1 / (60 + rank) from each
  list, then add them up. A chunk that is high in both lists wins.
- RRF only uses ranks, so it doesn't matter that BM25 scores (like 24.1) and cosine scores (like
  0.78) are on different scales.
- The idea: each method covers the other's blind spot.

## Decisions

- One `search(method, ...)` function in `search.py` picks the method by name, so `evaluate.py`
  runs any method with the same code: `uv run python -m ml_assistant_rag.evaluate bm25`.
- Hybrid settings are standard defaults, not tuned on my books:
  - `RRF_K = 60`: from the RRF paper (Cormack et al., 2009); also the default in Elasticsearch
    and LangChain. Each list gives 1 / (60 + rank), so rank 1 is worth only ~1.8× rank 50:
    a chunk both methods half-like beats one only a single method really likes.
  - `CANDIDATES = 50`: each method hands its top 50 to the merge. No single standard (20–100 is
    usual); big enough for second chances (g03 was below 5 in both lists and still won).
- Simple tokenizer for BM25: lowercase, split on anything that isn't a letter, digit or `_`.
  No stop-word removal or stemming for now (BM25's word weights already make "the" and "how"
  count for almost nothing). Can try them later and measure.

## Results

71 questions with an answer (the 3 fixed answers included), top 5.

| Method | Hit@5 | MRR | Rank 1..5 | Missed |
|---|---:|---:|---|---:|
| Dense (bge-small) | **96%** | **0.84** | 54, 7, 2, 3, 2 | 3 |
| BM25 | 90% | 0.76 | 47, 9, 3, 4, 1 | 7 |
| Hybrid (RRF) | 93% | 0.83 | 54, 6, 4, 1, 1 | 5 |

**Dense is the new baseline: 96%, MRR 0.84.** Same search as the first baseline (92%, 0.79), the
only change is the 3 fixed answers.

**Per group, dense vs BM25** (Hit@5 / MRR):

| Group | Dense | BM25 | Better |
|---|---|---|---|
| Code (6) | 83% / 0.67 | 83% / **0.83** | BM25 ranks code answers higher |
| Hand (15) | 93% / 0.90 | **100%** / 0.86 | BM25 finds all hand questions |
| How-to (7) | **100%** / 0.78 | 71% / 0.71 | dense |
| Advice (4) | **100%** / 0.88 | 75% / 0.56 | dense |
| Definition (11) | **100% / 1.00** | 91% / 0.69 | dense |
| Chollet (15) | **93%** / 0.75 | 80% / 0.68 | dense |
| Names-a-book (1) | rank 1 | rank 2 | dense |

**Which questions each method misses:**

| Question | Dense | BM25 |
|---|---|---|
| h07: 10B model memory in 16-bit | miss | **hit** |
| g37: fully connected layers for large images | miss (Exercises trap) | **hit** |
| g03: `predict()` instead of calling the model | miss | miss |
| g09: sequence model for text | **hit** | miss |
| g12: combine several models' predictions | **hit** | miss |
| g17: what could stop models getting bigger | **hit** | miss |
| g34: how many hidden layers | **hit** | miss |
| g35: deep network faster at prediction time | **hit** | miss |
| g52: QLBS test settings | **hit** | miss |

- **BM25 wins where the exact words matter:** the numbers in h07 ("10", "16", "bit") and the
  words in g37. It also ranks code answers higher (MRR 0.83 vs 0.67).
- **BM25 loses where the question is worded differently from the book:** how-to, advice and
  definition questions ("make faster at prediction time", "how many hidden layers"). Its misses
  are full of chunks that share common words (Exercises, chapter intros, the wrong chapter).
- **The two methods miss different questions.** Only g03 is missed by both. That's the reason for
  hybrid: together they could find 70 of 71.
- g12 under BM25 returned Géron's chapter 7 intro (Ensemble Learning, p. 189). That's probably
  also a right answer (a label problem, like g21 and g38): to check.
- BM25 scores (16–53 here) are not on a 0–1 scale, and the unanswerable question's best score
  (18.3) is in the same range as real answers, so no threshold there either.

### Hybrid (RRF, top 50 from each, k = 60)

**Hybrid is not better than dense alone: 93% vs 96% Hit@5, MRR 0.83 vs 0.84.**

| Question | Dense | BM25 | Hybrid |
|---|---|---|---|
| g03: `predict()` instead of calling the model | miss | miss | **hit** |
| g37: fully connected layers for large images | miss | hit | **hit** |
| h07: 10B model memory in 16-bit | miss | hit | miss |
| g09: sequence model for text | hit | miss | miss |
| g12: combine several models' predictions | hit | miss | miss |
| g17: what could stop models getting bigger | hit | miss | miss |
| g35: deep network faster at prediction time | hit | miss | miss |
| g34, g52 | hit | miss | hit |

- **Gained 2:** g37 (BM25's find came through), and g03, which **neither method found alone**:
  the right chunk was lower than 5 in both lists, but high enough in both to add up.
- **Lost 4 that dense found** (g09, g12, g17, g35). All are questions where BM25 failed: its wrong
  chunks got as much weight as dense's right ones and pushed them out of the top 5.
- **h07 still missed:** BM25 found it, dense didn't, and one list's vote wasn't enough.
- Code got better (100%, MRR 0.78), how-to fell to BM25's level (71%).
- **Why:** plain RRF gives both lists the same weight, but on my questions BM25 is clearly the
  weaker method (90% vs 96%). With only 5 places, every wrong chunk BM25 pushes up costs a right one.
- **How much this means:** 71 questions, so one question = 1.4 points. Dense vs hybrid is 68 vs 66
  questions found, a small difference. Hybrid didn't help here, but it also isn't much worse.

## Reranking (second stage)

A reranker is a **cross-encoder**: it reads the question and one chunk *together* and gives one
relevance score. Much more careful than comparing two vectors made separately (bi-encoder, my
dense search), but it can't be precomputed, so it only runs on a few candidates:

search (dense / BM25 / hybrid) → top 20 candidates → reranker → top 5

- **Model: `BAAI/bge-reranker-base`** (~280M, same family as my embedding model, local and free;
  `RERANK_MODEL` in `config.py`). Options I looked at: small MiniLM cross-encoders (faster,
  weaker), `bge-reranker-v2-m3` (8k tokens, slower), Qwen3-Reranker (with the Qwen3 comparison
  later), API rerankers (would send book text out), an LLM as judge (later).
- **`RERANK_CANDIDATES = 20`**: how many chunks the first search hands to the reranker.
- Any method can be reranked by adding `+rerank`: `dense+rerank`, `bm25+rerank`,
  `hybrid+rerank`.
- It reads at most 512 tokens of question + chunk, so the end of a long chunk can be cut off.
- The eval now also prints **ms per question**, because speed is the price of reranking.

### Results with bge-reranker-base (top 20 → top 5, on the GPU)

| Method | Hit@5 | MRR | Rank 1..5 | Missed | ms per question |
|---|---:|---:|---|---:|---:|
| Dense | 96% | **0.84** | 54, 7, 2, 3, 2 | 3 | 6–9 (from my search runs) |
| Dense + rerank | 94% | 0.78 | 47, 12, 4, 3, 1 | 4 | 154 |
| BM25 + rerank | 92% | 0.77 | 47, 11, 4, 2, 1 | 6 | 154 |
| **Hybrid + rerank** | **97%** | 0.79 | 47, 13, 4, 3, 2 | **2** | 158 |

- **Hybrid + rerank finds the most: 69 of 71** (only g12 and g30 missed). Hybrid's candidates
  are the widest net, and the reranker sorts out BM25's wrong chunks that hurt plain hybrid.
  All 4 questions plain hybrid lost came back, and h07 (numbers) was found too.
- **But the reranker makes MRR worse everywhere** (0.84 → 0.77–0.79): fewer right chunks at
  rank 1 (54 → 47). It finds more right chunks, but puts them a bit lower.
  - Definition MRR 1.00 → 0.75–0.78, formula 0.78 → 0.68.
  - Part of this is probably my labels: each question has one or two answer locations, so when
    the reranker puts another chunk that also answers the question at rank 1 (a summary, the
    other book, the next page) it counts as wrong. E.g. g12: Géron's chapter 7 intro (p. 189) at
    rank 2, g40: Géron pp. 634–635 right next to the labelled 637–638.
- **Code questions: 100% and MRR 1.00 with rerank** (dense: 83%, 0.67). The reranker reads
  the code names in the question and the chunk together.
- **New misses the reranker made:** g30 (accuracy with skewed classes) was found by dense but
  the reranker gave it a low score; every candidate scored low (≤ 0.11). Maybe the relevant part
  is near the end of a long chunk and cut off at 512 tokens: to check.
- **Reranker scores are spread out (0 to 1):** right answers often 0.8–0.9, the unanswerable
  question only 0.008–0.086 (dense: 0.733, like a real match). So a threshold for "nothing
  relevant" might work with a reranker, but some real questions scored low too (g17, g30 ≈ 0.1).
- **Speed:** ~155 ms per question instead of 6–9 ms, about 20× slower, but still fast enough for
  one question at a time.

**So far:** for RAG, Hit@5 matters most (all 5 chunks go to the LLM), so **hybrid + rerank is the
best setup on my questions.** Dense alone is best at putting the answer at rank 1, and 20× faster.
The differences are 1–3 questions out of 71, so checking the labels matters before deciding.

**Decision (replaced later, see below): hybrid + rerank is my default search** (`SEARCH_METHOD` in `config.py`). It's what
`search.py` uses and what `evaluate.py` runs without an argument; the other methods still work
by name (`evaluate dense`).

**Update after the model comparison (`embeddings.md`):** with Qwen3 embeddings, `dense` alone
finds 70 of 71 (99%), and `hybrid+rerank` is worse (96% with 0.6B, 94% with 4B): the reranker
drops g12, g30 and g17 for every model. So hybrid + rerank only helped because bge-small's dense
search was the weaker part. The default has to be decided again.
Every method with every model is in `embeddings.md` ("Every model with every method"): with Qwen,
equal-weight BM25 costs the 4 questions BM25 itself misses (g09, g12, g17, g35), and the reranker
costs g12 and g30, with every model. Dense alone is best.

**Why hybrid didn't win, even though it's the usual recommendation:**
- Hybrid helps most when the dense model is weak or doesn't know the domain, or when questions are
  full of exact strings (function names, error messages, IDs, numbers). Strong modern embedding
  models like Qwen3 already catch most of that (it found `predict()` and the numbers that bge missed).
- My questions are mostly concept and how-to questions in my own words, and only 3 of 71 are
  exact-term questions. That's where BM25 is weakest.
- All four books are about ML, so the same words ("model", "training", "layer") are everywhere,
  and BM25's word matches are noisy.
- Plain RRF trusts BM25 as much as dense. Real systems often weight it lower, or use BM25 only to
  add candidates for a reranker.
- So hybrid is a safe default when you haven't measured. I measured, and for my books and
  questions dense alone is better. If real users type exact names and errors, this can change:
  more exact-term questions and weighted RRF would show it.

**Current default** is plain `dense` search with Qwen3-Embedding-4B. The
[five-book comparison](embeddings.md#five-book-default-after-v020) explains the switch from 0.6B.
BM25, hybrid and the reranker stay in `search.py` and can still be run by name.

## To-do

- [x] BM25 search + method choice in `evaluate.py`
- [x] Run dense again with the fixed answers (the new baseline) and BM25, fill in the table (dense 96% / 0.84, BM25 90% / 0.76)
- [ ] Check g12: is Géron's chapter 7 intro (p. 189) also a right answer?
- [x] Hybrid search with RRF, run it, fill in the table (93% / 0.83, not better than dense)
- [ ] Maybe: weighted RRF (less weight for BM25). Careful: tuning the weight on the same 71
      questions would just fit these questions, so I'd need more questions or a separate set
- [ ] Compare per type and per book: which questions each method wins or loses
- [x] Reranker (bge-reranker-base) on dense, BM25 and hybrid: Hit@5, MRR and ms per question (hybrid + rerank 97% / 0.79, ~155 ms)
- [ ] Check labels where the reranker's rank 1 counts as wrong (g12 + Géron p. 189, g40 + pp. 634–635, definitions)
- [ ] g30: why did the reranker drop it? (512-token cut-off? try `bge-reranker-v2-m3`, which reads 8k tokens)
- [ ] Later: save each run to a file, a book filter, skip Exercises/Appendix A
