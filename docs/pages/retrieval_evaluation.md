# Retrieval evaluation

| Test questions | Found in top 5 (books) | Found in top 5 (papers) |
|---:|---:|---:|
| 112 | 71 of 72 | 38 of 40 |

Before looking at the answers, I test search on its own. I take questions where I already know
where the answer is and check if a right page comes back in the top 5. If search misses it, the
answer model never even sees it.

## How it works

### An answer key

Every test question comes with where its answer is: a book and a page range, sometimes more than
one. I wrote down pages on purpose, because passage ids change every time I change the chunking, and
the pages stay the same.

<details>
<summary>Example: one line of <code>eval/questions.jsonl</code></summary>

```json
{"id": "h05", "source": "hand", "type": "cross-book", "question": "How does batch normalization work?", "answers": [{"book": "chollet_deep-learning-with-python_3e", "pages": [276, 278]}, {"book": "geron_hands-on-machine-learning_2e", "pages": [338, 341]}]}
```

</details>

### What counts as a hit

A result counts as right if it is from the correct book and its pages overlap the answer's pages.
For each question I keep the rank of the first right result.

<details open>
<summary>Code: <code>is_right</code>, <code>first_right_rank</code> in <code>evaluate.py</code></summary>

```python
def is_right(chunk, answers):
    """Is this chunk from one of the answers' books, on that answer's pages?"""
    for answer in answers:
        first, last = answer["pages"]
        if (chunk["book"] == answer["book"]
            and int(chunk["first_page"]) <= last and int(chunk["last_page"]) >= first):
            return True
    return False


def first_right_rank(results, answers):
    """The rank (1 = top) of the first right chunk in the results, or None if there is none."""
    for rank, (score, chunk) in enumerate(results, start=1):
        if is_right(chunk, answers):
            return rank
    return None
```

From [`evaluate.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/evaluate.py)

</details>

### Hit@5 and MRR

Hit@5 is the share of questions that have a right result somewhere in the top 5. MRR (mean
reciprocal rank) also looks at how high it is: rank 1 scores 1, rank 4 scores 1/4 and a miss scores
0, and then I take the average. Two setups can have the same Hit@5, and MRR shows which one ranks
better.

<details>
<summary>Code: <code>hit_rate_and_mrr</code> in <code>evaluate.py</code></summary>

```python
def hit_rate_and_mrr(ranks):
    """Hit@k and MRR for a list of ranks (None = miss)."""
    hit_rate = sum(rank is not None for rank in ranks) / len(ranks)
    mrr = sum(1 / rank for rank in ranks if rank is not None) / len(ranks)
    return hit_rate, mrr
```

From [`evaluate.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/evaluate.py)

</details>

### Checking the misses

For every miss I read what search returned instead. In the first run, 3 of the 6 misses were
actually good passages that I had left out of my answer key. After fixing the key, Hit@5 went from
92% to 96% without changing anything in search, so that improvement came from my test, not from
search.

## Papers

For the papers I wrote 40 questions, two per paper, and checked them the same way.

## Results

I used this test to choose the embedding model and the search method (that's on those pages). These
are the results with the final setup, Qwen3-Embedding-4B and dense search:

| Questions | Searched in | Hit@5 | MRR |
|---|---|---:|---:|
| 72 book questions | Books | 71 of 72 | 0.871 |
| 72 book questions | Books and papers | 69 of 72 | 0.850 |
| 40 paper questions | Papers | 38 of 40 | 0.812 |
| 40 paper questions | Books and papers | 38 of 40 | 0.770 |

Searching books and papers together costs a bit. Sometimes a paper passage that is actually useful
takes a spot in the top 5 and pushes out the book page my answer key expects, because there are still
only 5 spots.

One thing to keep in mind: I used these same questions to make my choices, so the scores are probably
a bit optimistic for questions the system hasn't seen.

## The final output

This is the output of `evaluate.py` on the book questions (I shortened it):

<details open>
<summary>Output: <code>uv run python -m ml_assistant_rag.evaluate</code></summary>

```text
dense (Qwen/Qwen3-Embedding-4B), top 5, 72 questions with an answer
115 ms per question
                             questions   Hit@5    MRR
all                                 72     99%   0.87

first right chunk at rank 1..5: [56, 11, 3, 0, 1], missed: 1

MISS g09 (definition): What is a sequence model for text, and which architectures can I use for one?
    expected: chollet pp. 405-405
    got 0.634  chollet  pp. 395-396  '14.3 Sets vs. sequences'
    got 0.625  geron    pp. 523-524  'Exercises'
    got 0.611  geron    pp. 565-566  'Exercises'
```

</details>

For 56 of the 72 questions the first result was already right. For the one miss, the script prints
what it found instead, so I can look into why.
