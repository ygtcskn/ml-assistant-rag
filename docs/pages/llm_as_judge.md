# LLM as judge

| Answers graded | Required ideas covered | Judge |
|---:|---:|---|
| 57 | 154 of 174 (88.5%) | Claude Opus 5.5 |

Even when search finds the right page, the answer can still be incomplete or wrong. To check the
answers themselves, I let a stronger model grade them. It checks each answer against a checklist I
wrote and gets the same passages the answer model saw.

## How it works

### A checklist per question

For every test question I wrote down the key points a good answer has to contain, and a few
optional details. A key point counts as covered if the answer has the same idea, in whatever words.

<details>
<summary>Example: one line of <code>eval/answer_eval.jsonl</code></summary>

```json
{"id": "h01", "key_points": ["retrieves information relevant to the query from an external source", "puts the retrieved text into the prompt so the model answers from it", "has two parts: a retriever and a generator", "reduces hallucinations", "gives the model information it lacks: newer than its training cutoff, or private data"], "details": ["the source can be documents, a database or a search engine"]}
```

</details>

### The judge sees the passages

The judge gets the passages, the question, the checklist and the answer. My first version didn't
give it the passages, and it marked some statements as wrong that were written exactly like that in
the books. Now a statement only counts as wrong if it goes against the passages.

<details open>
<summary>Code: <code>JUDGE_PROMPT</code> in <code>judge_answers.py</code></summary>

```python
JUDGE_PROMPT = """You are grading an answer from a study assistant for machine learning books.
The assistant was given the numbered passages below and told to answer only from them.

First, check the answer against each key point. A key point is covered if the answer states the same idea, in any words.
It is not covered if it is missing, only hinted at, or stated wrongly.
Then check each detail the same way. Details are extras from the book; return an empty list if there are none.

Then list the statements in the answer that are wrong: they contradict the passages, or they are false and not in the passages.
A statement that matches the passages is not wrong, even if you would phrase it differently.
Leave the list empty if there are none. Ignore citation numbers like [1]; they are checked elsewhere.

<PASSAGES>
{passages}
</PASSAGES>

<QUESTION>
{question}
</QUESTION>

<KEY_POINTS>
{key_points}
</KEY_POINTS>

<DETAILS>
{details}
</DETAILS>

<ANSWER>
{answer}
</ANSWER>
"""
```

From [`judge_answers.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/judge_answers.py)

</details>

### A fixed answer format

The judge has to answer in a fixed structure: for each point it gives the point, a reason and
whether it's covered. Because the format is fixed, I can count the scores with code instead of
reading free text.

<details>
<summary>Code: <code>PointCheck</code>, <code>Judgment</code> in <code>judge_answers.py</code></summary>

```python
class PointCheck(BaseModel):          # CHANGED: was KeyPointCheck; now used for key points and details
    point: str
    reason: str      # where the answer says it, or what is missing
    covered: bool


class Judgment(BaseModel):
    key_points: list[PointCheck]
    details: list[PointCheck]         # NEW
    wrong_statements: list[str]
```

From [`judge_answers.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/judge_answers.py)

</details>

### Checking the judge

The judge makes mistakes too. Once it returned an extra, empty check marked as covered, which gave
an answer a higher score than it deserved. Now only as many checks count as points were sent. I also
read the flagged answers myself and ran the 10 Python answers. 6 worked as they were and 4 needed
small fixes, and the judge had missed two of those four.

## Papers

The paper questions have the same kind of checklist and the same judge. The 10 graded paper answers
covered 20 of 22 key points.

## Results

These are the answers from Qwen3.5 9B, graded by Claude Opus 5.5:

| Questions | Key points covered | Answers with every key point |
|---|---:|---:|
| Books | 46 of 59 | 8 of 17 |
| Papers | 20 of 22 | 9 of 10 |
| General ML | 27 of 29 | 8 of 10 |
| Deep learning | 28 of 31 | 7 of 10 |
| Python | 33 of 33 | 10 of 10 |
| **Total** | **154 of 174 (88.5%)** | **42 of 57** |

This is one judge model and one run, and the grades can change a bit between runs. The groups are
also small (10 to 17 answers), so I see these numbers as a rough guide.

## The final output

This is the saved judgment of Qwen3.5 9B's answer to "How does batch normalization work?" (I left
out the detail checks to keep it short):

<details open>
<summary>Output: one line of <code>data/judgments/qwen3.5_9b.jsonl</code></summary>

```json
{
 "id": "h05",
 "covered": 3,
 "total": 4,
 "details_covered": 2,
 "details_total": 3,
 "wrong_statements": [],
 "checks": [
  {"point": "normalizes a layer's inputs with the mean and standard deviation of the current mini-batch",
   "reason": "Steps 1-3 describe computing mean/variance over the mini-batch and normalizing.",
   "covered": true},
  {"point": "then scales and shifts with two learned parameter vectors, gamma and beta",
   "reason": "Step 4 states this explicitly.",
   "covered": true},
  {"point": "at inference it uses moving averages of the mean and variance collected during training",
   "reason": "Answer states the model uses an exponential moving average of the statistics seen during training at inference.",
   "covered": true},
  {"point": "helps gradient propagation and makes deeper networks trainable",
   "reason": "The answer does not mention gradient propagation or deeper networks.",
   "covered": false}
 ]
}
```

</details>

Every check comes with a reason, so I can go back and see why a point was counted or not. Here the
answer missed that batch normalization helps gradients flow and makes deeper networks trainable.
