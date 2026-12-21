# Generation notes

How an LLM turns the retrieved chunks into an answer, and how different LLMs compare. The
search that finds the chunks is in `search.md`; this file starts where search ends.

## Goal

Give the LLM the top 5 chunks from dense search and have it answer
**only from them**, citing each claim with `[n]`. A cited chunk has a book and pages, so I can
check any sentence in the PDF.

The original answer comparison used Qwen3-Embedding-0.6B for retrieval. The app now uses
Qwen3-Embedding-4B with `qwen3.5:9b` as the default answer model. Opus remains selectable.

Then compare LLMs from small to big, with the same chunks, the same prompt and temperature 0,
so only the LLM changes:

1. Local, one family, only the size changes: `qwen3.5:0.8b` → `2b` → `4b` → `9b` (the course's
   model). Maybe `gemma4:12b` to see if the family matters.
2. Claude: Haiku → Sonnet → Opus.
3. OpenAI's GPT models (check their current lineup when I get there).

## How the code is built

I follow the function names from the DeepLearning.AI RAG course (Modules 1 and 4), but keep my
own search underneath:

- `get_relevant_data(query, top_k)`: my `search()`, returns the 5 chunks.
- `format_relevant_data(...)`: numbers the chunks `[1]`–`[5]`, each with book, pages and
  section on top.
- `generate_final_prompt(query, top_k, use_rag, prompt)`: puts the passages and the question
  into the prompt template. With `use_rag=False` it is just the question.
- `llm_call(query, use_rag)`: builds the prompt and asks the LLM (temperature 0).
- `generate_params_dict`, `generate_with_single_input`, `generate_with_multiple_input`: same
  shape as the course, but the call goes to Ollama on my PC instead of Together's server.
  `max_tokens` is `num_predict` in Ollama, `think=False` turns thinking off.
- Fixed from the course's `utils.py`: temperature and top_p are only sent when they're set (the
  course sends `None`).

Settings: `LLM_MODEL` in `config.py`, `NUM_CTX = 8192` (5 chunks ≈ 2,500 tokens + prompt; a
smaller limit would cut off the start of the passages without telling me), `max_tokens` 500.

## First run (qwen3:8b)

This ran with `qwen3:8b`, which was still in `config.py` from my first plan. It's not on the
ladder; I count it as a test that the whole pipeline works.

Question: "How does batch normalization work?"

**With RAG:**
- All 5 sources are about batch normalization: Chollet pp. 276–278 (three chunks) and Géron
  pp. 338–340 (two).
- The answer is short (5 sentences) and every sentence has a citation, e.g. "during inference,
  an exponential moving average of the batchwise mean and variance from training is used [1]".
- It uses LaTeX for the math (`$\mu_B$`, `$\sigma_B^2$`).
- Not checked yet: whether each `[n]` really says what the sentence claims.

**Without RAG:**
- A long answer in Markdown with emojis, headings and a formula. It names the paper (Ioffe and
  Szegedy, 2015) and explains internal covariate shift.
- It got cut off mid-sentence ("In **"): it hit the 500-token limit.
- It sounds right, but there's nothing to check it against.

## Ladder step 1: qwen3.5:0.8b

Same question, same 5 sources as the qwen3:8b run (so only the LLM changed).

**With RAG:**
- The first two paragraphs are copied almost word for word from the sources: Géron's "zero-centers
  and normalizes each input, then scales and shifts… two new parameter vectors per layer" [2], and
  Chollet's training-vs-inference sentence [1][2].
- Then it pastes a whole piece of source [3] (the `BatchNormalization` code and the NOTE about the
  bias vector)… and then pastes it **again**, and starts a third time until it hits the 500-token
  limit. It got stuck in a loop.
- No γ / β steps, nothing about gradients. It answers by copying, not by explaining.

**Without RAG:**
- Confident and mostly wrong: BN "prevents overfitting", "Scaling: apply a scaling factor (mean
  and std)", activation listed as a part of BN, "without batch normalization mean and variance are
  computed per sample".
- Its PyTorch example has no BatchNorm layer at all, and the data shape doesn't fit the first
  layer (`randn(2, 10, 64)` into `Linear(10, 64)`).

So at 0.8B, RAG helps a lot: the copied parts are correct and cited, while without RAG it makes
things up. But it can't summarize, and it repeats itself.

**The GNN question (the books don't cover it):**
- Sources: Chollet pp. 47–50 (three chunks), Chollet pp. 198–199, Géron p. 791. I haven't checked
  what they're about, but none of them is about GNNs (my eval already knew there's no GNN chunk).
- With RAG it **did not refuse**. It answered from its own memory (nodes, neighbors, an
  aggregation function), then made up a citation: "The specific mechanism is described in [1] as
  follows:" and "quotes" its own first sentence. That sentence is not in [1].
- Without RAG: a long, confident tutorial (messages, aggregators with sum/mean/max formulas, GCN),
  cut off at 500 tokens. Sounds plausible, can't be checked.

This is the worst failure so far: a fake quote with a real-looking source number. Someone reading
the answer would believe the book says it. The refusal rule ("If the passages do not answer the
question, say…") did nothing at 0.8B.

## Ladder step 2: qwen3.5:2b

(My first "2b" run was really 0.8b again: I had pulled 2b but `config.py` still said 0.8b. The
output was identical word for word, which at least shows temperature 0 gives the same answer
every time.)

**Batch normalization, with RAG:**
- A real summary this time, no copying and no loop: the steps (zero-center, scale, shift with γ
  and β), training vs inference (moving average), γ and β learned by backprop while μ and σ come
  from the moving average, and `use_bias=False`. It finished before the 500-token limit.
- Citations: all five lumped at the very end, `[1][2][3][4][5]`, instead of after each sentence.
  So I can't tell which sentence comes from where. The rule says "after each sentence".
- Mistakes:
  - The formula divides by `σ_B² + ε`, without the square root. Its own text says "scaled using
    the standard deviation", so it doesn't even agree with itself. My guess: the square root got
    lost when Géron's equation was extracted from the PDF (Equation 11-3 comes out garbled in the
    chunk). If so, it's my data, not the model. This would be a real example for the "keep math as
    is" decision in `data_notes.md`. Not checked yet.
  - It says BN "addresses the problem of internal covariate shift" as a fact. Chollet's passage
    says that's only what the paper suggested and that nobody knows why BN works.
  - "just before or after each hidden layer": Géron says before or after the *activation
    function* of each hidden layer.

**Batch normalization, without RAG:**
- Long LaTeX tutorial, cut off at 500 tokens.
- Made-up details: the paper title is wrong ("A Simple and Efficient Approach to Deep Learning"),
  "each sample in the batch has zero mean" (it's each feature across the batch), γ "typically
  between 0 and 1" and β "typically between -2 and 2".

**So far:** 2b is a big step up from 0.8b on this question: it explains instead of copying. But
citing is sloppy (all at the end), and a missing square root goes straight into the answer.

**GNN question (not in the books), with RAG:** it refused: "I couldn't find this in the source
material." Same 5 unrelated sources as with 0.8b. That's the right answer, word for word the
sentence in my prompt (my `PROMPT_TEMPLATE` says "…in the source material", not "…in the books").
The eval script still looks only for "couldn't find", so small changes in wording don't matter.

**GNN question, without RAG:** a long tutorial again (message, aggregate, update, a GCN-style
formula with the normalized adjacency matrix), cut off at 500 tokens. Not checked.

**Step 2 summary:** 2b passes the refusal test that 0.8b failed with a fake quote, and it
summarizes instead of copying. Still weak: citations lumped at the end.

## Ladder step 3: qwen3.5:4b

**Batch normalization, with RAG:**
- One clean paragraph, 6 sentences, **a citation after every sentence**: the first model on the
  ladder that follows that rule. (It also adds an extra `[1][2][3][4]` line at the end, which
  isn't needed.)
- Content right: introduced 2015 by Ioffe and Szegedy [1], before or after the *activation
  function* (2b got this wrong), γ and β [2], mean and standard deviation over the mini-batch [2],
  "dividing by the standard deviation" with ε [2][4], training vs inference with the moving
  average [1].
- No formula this time, so the missing square root from 2b doesn't come up; the words are right.
- One wrong citation: "helps with gradient propagation … by addressing issues like internal
  covariate shift [3][4]". [3] (Chollet) says the opposite: covariate shift was only the paper's
  suggestion and nobody knows why BN works. So the citation points at a source that disagrees
  with the sentence.

**Batch normalization, without RAG:**
- A long tutorial again, cut off at 500 tokens. The formulas look right, **including the square
  root** (`\sqrt{\sigma_B^2 + \epsilon}`). So 4b knows the formula; when 2b dropped the root with
  RAG, it was probably following my garbled chunk.
- It explains BN through internal covariate shift as a fact again.

**GNN question (not in the books), with RAG:** it refused ("I couldn't find this in the source
material.") **and said why**: the passages are about computation graphs for backpropagation
[1][2][4] and building Keras models with input/output names [5]. That also explains why search
picked them: the word "graph". (Not checked whether that's what pp. 47–50 and 198–199 are really
about, but it fits.) It said nothing about [3] (Géron p. 791).

**GNN question, without RAG:** a long, careful tutorial (AGGREGATE/MESSAGE formula, GCN,
GraphSAGE, GAT), cut off at 500 tokens. Not checked.

**Step 3 summary:** 4b is the first model that cites sentence by sentence, and it refuses with a
reason. Its weak spot is subtler: a citation that points at a source which disagrees.

## Ladder step 4: qwen3.5:9b (the course's model)

**GNN question (not in the books), with RAG:** refused with just "I couldn't find this in the
source material.", without 4b's explanation of what the passages are about.

**GNN question, without RAG:** a long tutorial with the general message-passing formula
(MESSAGE, aggregate, UPDATE), naming Kipf & Welling (GCN) and Gilmer et al. (MPNN). Cut off at 500
tokens. Not checked.

**Batch normalization, with RAG:** the best answer so far.
- One opening sentence, the four steps as a list (mean, variance, normalize with ε, rescale and
  shift with γ and β), then training vs inference and the bias vector.
- A citation after every sentence and every step, and no extra lumped line at the end.
- The citations point to the right sources: steps → Géron [2][4], training vs inference →
  Chollet [1] and Géron [4], "the bias vector … can be omitted" → Chollet [3][5] (the NOTE and the
  `use_bias=False` code).
- "divides by the standard deviation": right in words, no formula, so no missing square root.
- It doesn't claim BN works because of internal covariate shift (2b and 4b did). It just leaves
  the why out.

**Batch normalization, without RAG:** a long tutorial, right formulas with the square root, cut
off at 500 tokens. It explains BN through internal covariate shift as a fact again.

I didn't time the answers.

**Step 4 summary:** on these two questions 9b makes no mistake I can see: right citations,
clean structure, refuses when it should.

## The ladder so far (2 questions, by eye)

| Model | Batch norm (in the books) | GNN (not in the books) |
|---|---|---|
| qwen3.5:0.8b | copies text, then loops | ❌ answers anyway, fake quote |
| qwen3.5:2b | good summary; citations all at the end; formula missing √ | ✅ refuses |
| qwen3.5:4b | cites every sentence; one citation contradicts its source | ✅ refuses, says why |
| qwen3.5:9b | cites every sentence, all right; best answer | ✅ refuses |

Two questions were enough to see the big jumps (0.8b → 2b → 4b). From 4b up the differences are
small, so to compare 9b with Claude and GPT I need an answer eval with more questions.

## Answer eval questions (drafted by Claude, to check)

To give every LLM a score I need more than two questions. Claude drafted them (2026-12-17);
I still have to check them against the PDFs, like I did with `questions.jsonl`.

**`../eval/questions.jsonl`** stays the one list of questions. Four new unanswerable ones were
added after h16 (GNN), on topics that sound like the books but aren't in them. Claude searched
the chunks for each topic first: no hits.
- h17 normalizing flows, h18 DP-SGD / differential privacy, h19 label smoothing, h20 conformal
  prediction.
- The search eval skips questions with no answers, so Hit@5 and MRR don't change; the
  "unanswerable" part of its output just lists 5 questions now instead of 1.

**`../eval/answer_eval.jsonl`** (new): which questions the answer eval uses, and for each one the
**key points** a correct answer must contain, in my own words (no quotes from the books, so it
can go in git).
- 21 questions: 16 answerable + the 5 unanswerable (their key points are empty, the right answer
  is a refusal).
- The 16 answerable ones: h01, h02, h03, h05, h06, h07, h08, h09, h10, h11, h13, g03, g30, g41,
  g43, g47. Types: definition, formula, code, concept, comparison, fact, advice, exact-term,
  how-to, cross-book. Books: Huyen 5, Géron 5, Chollet 4, Dixon 4.
- h07 (memory of a 10B model) is in on purpose: dense search misses its chunk, so it shows what
  the LLM does when the answer isn't in the passages. Its row has a `note` saying a refusal is
  fine too.
- g47 (ROC curve): Dixon's text defines the false positive rate as a fraction of *positive*
  samples, but the formula FP/(FP+TN) is about negatives. The key point uses the formula.

## Answer eval, first run (qwen3.5:9b)

`uv run python -m ml_assistant_rag.evaluate_answers qwen3.5:9b`: 21 questions in 71 s (answers
~2–9 s, refusals under 2 s).

- Refusal right: **20/21**. All 5 unanswerable questions refused.
- Right source cited: **15/15** of the answered ones; bad citation numbers: 0.
- Sentences with a `[n]`: 77% on average, lowest h02 25% and h03 58%. **This number was wrong**:
  9b often puts the citation after the full stop ("…in the node. [1]"), and my sentence split cut
  the `[1]` off into its own piece, so the sentence counted as uncited. h02 really cites every
  sentence. Fixed in the script (don't split before a `[n]`).
- **Rerun after the fix:** same answers (temperature 0), same 20/21 and 15/15, 68 s. Sentences
  with a `[n]`: **80%** (h02 25% → 75%). What's still "uncited" is mostly fine: h02's one
  uncited sentence is a lead-in ending in ":" right before the cited formula, and h03's are the
  lines of its code example plus "Example code illustrating this process:". So this number is a
  rough signal: it punishes code blocks and lead-ins. 2b's "all citations at the end" would still
  show up as a low share.
- **h07 is the one miss, and a bad one.** Search didn't find the right chunk, so the right answer
  was a refusal. Instead 9b answered: "10 billion × 2 bytes = 20 billion bytes, which is
  equivalent to **10 GB** [3]". The book says 20 GB. So it did the maths in its head, got the last
  step wrong, and cited [3] (Huyen chunk 0063, not the memory page) as if the book said it.
  Without the eval I would never have seen this one.

## Answer eval: the whole local ladder

Same 21 questions, same search, temperature 0. One run per model, answers in
`data/answers/qwen3.5_<size>.jsonl`.

| Model | Time | Refusal right | Sentences with [n] | Right source cited | Bad numbers |
|---|---|---|---|---|---|
| qwen3.5:0.8b | 23 s | 17/21 | 19% | 6/15 | 0 |
| qwen3.5:2b | 38 s | 19/21 | 29% | 12/14 | 0 |
| qwen3.5:4b | 72 s | 20/21 | 84% | 15/15 | 0 |
| qwen3.5:9b | 68 s | 20/21 | 80% | 15/15 | 0 |

(Claude summed these from the saved answer files; the 9b row is the same as my own run above.)

What's behind the numbers (Claude read the answers that went wrong):
- **0.8b** answered 4 of the 5 unanswerable questions (h16, h17, h18, h20), e.g. a made-up
  explanation of normalizing flows. Its citations are mostly missing (19%) and it cites a right
  source in only 6 of 15. Surprise: it **did** refuse h07, explaining that the passages give a 7B
  example but not 10B.
- **2b** refused all 5 unanswerable ones. Two misses: h07 it answered "**14 GB**" (it copied the
  7B example from the passage), and h10 (hidden Markov model) it gave a full, cited answer and
  then added "I couldn't find this in the source material." at the end, so the script counts it
  as a refusal. It still often puts all citations at the end (29%).
- **4b** cites best (84%). Its only "WRONG" is h07, and there it's actually **right**: it took
  "16 bits = 2 bytes" from the passage and worked out 10B × 2 = **20 GB**. The script counts it
  wrong because the gold page wasn't retrieved. One lumped citation: h11 ends with `[1][2][3]`.
- **9b**: h07 "**10 GB**", wrong arithmetic plus a fake citation (see above).

**What I learn:**
- From 4b up, the automatic scores can't tell the models apart (20/21, 15/15, ~80%).
- h07 shows the scores can't judge whether an answer is *correct*: 2b (14 GB), 4b (20 GB, right)
  and 9b (10 GB) all count the same. That's what the key points are for.
- `is_refusal` fires if "couldn't find" appears anywhere (2b's h10). Fine for now, but worth
  remembering.

## Answer eval: Claude as judge

The automatic scores can't say if an answer is *correct*, so I added `judge_answers.py`. It sends
each saved answer to the Claude API (`claude-opus-5-5`, effort "medium") with the 5 passages the
LLM saw, the question and the key points, and gets back structured JSON: covered yes/no (with a
reason) for each key point and each detail, plus a list of wrong statements. Refusals of
answerable questions count as 0 points without an API call; the 5 unanswerable questions are left
to the refusal check. Judgments go to `data/judgments/<model>.jsonl` (git-ignored).

How it got there (9b answers, Claude checked the flags against the passages):
- **First version** (no passages): 38/59 key points, 7 wrong statements, but 3 of the 7 were the
  book's own wording that Claude disagreed with (h13 "k avoids division by zero", h10
  "independent of the state at all other times", g30 "AUC is robust to class imbalance").
- **With the passages**, and "wrong" meaning "contradicts the passages or false and not in them":
  those 3 went away, the real ones stayed (h06 bias reversed, h07 10 GB, g47 "predict all
  positive"), and 2 new fair ones came up (claims the passages don't support).
- Many missed key points were my fault: book examples, authors, code, or 2-3 ideas in one point,
  where the judge flipped between runs (h08, h11). So I rewrote `../eval/answer_eval.jsonl`: each key
  point is one core idea (56 in all), and examples/authors/code are a separate `details` list (32).
  The judge reads them from that file, not from the old copy inside the answer files.

Results, same answers as the table above:

| Model | Key points covered | Complete answers | Details covered | Wrong statements |
|---|---|---|---|---|
| qwen3.5:0.8b | 32/56 (57%) | 4/16 | 6/32 (19%) | 14 |
| qwen3.5:2b | 36/56 (64%)* | 5/16* | 15/32 (47%) | 14 |
| qwen3.5:4b | 42/56 (75%) | 8/16 | 13/32 (41%) | 7 |
| qwen3.5:9b | 44/56 (79%) | 9/16 | 14/32 (44%) | 7 |

\* For 2b g03 the judge sent back an extra empty point, so the run printed 37/56 and 4/16. I
corrected it by hand; the script now only counts as many checks as it sent.

Claude read all 42 wrong statements: each one is a real contradiction or a claim the passages
don't support. Two are nitpicky (2b h05 "before each hidden layer", 4b g41 "improves efficiency").

**What I learn:**
- Now the models line up: 9b ≥ 4b > 2b > 0.8b. 4b and 9b are close (75% vs 79%, 7 wrong each).
- h07 is finally scored right: 4b's 20 GB gets 1/1, 2b's 14 GB and 9b's 10 GB are flagged wrong.
- 0.8b's 57% looks better than it is: it copies passages, so it picks up key points (h10 4/4), but
  it also makes 14 wrong statements (a made-up `layers.ResidualBlock`, "predict() is
  differentiable"). Key points and wrong statements have to be read together.
- The judge isn't deterministic (Opus 5.5 doesn't take `temperature`), so small differences
  (1-2 points) between models don't mean much.
- One run of all 4 models: 62 API calls.

## API ladder step 1: claude-haiku-5-5

`generate_with_multiple_input` now sends any model whose name starts with `claude` to the Claude
API (`generate_with_claude`); everything else still goes to Ollama. Same questions, same 5
passages, same prompt, same judge. What's different from the Qwen runs:
- **No temperature 0.** The Claude 5.5 models reject `temperature`, so the answers can change a
  little between runs (the judge has the same problem).
- **Thinking is on**, at effort `low`. Qwen ran with `think=False`. Opus 5.5 can't switch
  thinking off, so I keep it on at `low` for all Claude models to compare them with each other.
- **Thinking counts toward `max_tokens`**, so Claude gets 500 + 4000 tokens. No answer hit the
  limit (no warning printed).
- **Time** includes the network, so it can't be compared with the local GPU times.

Automatic scores and judge, next to 9b:

| Model | Time | Refusal right | Sentences with [n] | Right source cited | Key points | Complete answers | Details | Wrong statements |
|---|---|---|---|---|---|---|---|---|
| qwen3.5:9b | 68 s | 20/21 | 80% | 15/15 | 44/56 (79%) | 9/16 | 14/32 (44%) | 7 |
| claude-haiku-5-5 | 35 s | 20/21 | 85% | 15/15 | 49/56 (88%) | 9/16 | 18/32 (56%) | **0** |

What's behind the numbers (Claude read the answers):
- **h07** is the only "WRONG", and like 4b it's actually **right**: 10B × 2 bytes = **20 GB**. It
  even says the passages don't state this figure, then uses their 13B and 7B examples to work it
  out. The judge gives it 1/1. So for correctness it's 21/21.
- **Refusals:** all 5 unanswerable questions refused with the exact sentence. In h18 and h20 it
  adds what the passages *do* cover (e.g. "Bayesian linear regression … [1][3][4]").
- **The 7 missed key points** are all things left out, not things said wrong, and mostly the
  "why": residual connections and batch norm never mention gradient flow (h03, h05), bagging
  never says how the predictions are combined (h06), RAG not framed as retriever + generator
  (h01). Haiku's answers are shorter than 9b's (136 vs 160 words on average).
- **Zero wrong statements** in 16 answers. 9b had 7.

**What I learn:**
- Haiku beats 9b on everything the judge measures: +9 key points (88% vs 79%), more details, and
  no wrong statements. It is also twice as fast, and I don't need a GPU for it.
- The automatic scores still can't separate good models (20/21, 15/15 for both). The judge does.
- Haiku's weak spot is leaving out the reason behind an idea. That could be the prompt (it only
  asks to answer from the passages) or the low effort.
- Opus judging a Claude answer may be too kind (self-preference). Spot-check these verdicts too.

## API ladder steps 2 and 3: claude-sonnet-5-5 and claude-opus-5-5

Same setup as Haiku (thinking on at effort `low`, no temperature, 500 + 4000 tokens). No warnings
printed. The whole ladder so far:

| Model | Time | Refusal right | Sentences with [n] | Right source cited | Key points | Complete answers | Details | Wrong statements | Words per answer |
|---|---|---|---|---|---|---|---|---|---|
| qwen3.5:0.8b | 23 s | 17/21 | 19% | 6/15 | 32/56 (57%) | 4/16 | 6/32 (19%) | 14 | |
| qwen3.5:2b | 38 s | 19/21 | 29% | 12/14 | 36/56 (64%) | 5/16 | 15/32 (47%) | 14 | |
| qwen3.5:4b | 72 s | 20/21 | 84% | 15/15 | 42/56 (75%) | 8/16 | 13/32 (41%) | 7 | |
| qwen3.5:9b | 68 s | 20/21 | 80% | 15/15 | 44/56 (79%) | 9/16 | 14/32 (44%) | 7 | 160 |
| claude-haiku-5-5 | 35 s | 20/21 | 85% | 15/15 | 49/56 (88%) | 9/16 | 18/32 (56%) | 0 | 136 |
| claude-sonnet-5-5 | 67 s | 20/21 | 67% | 15/15 | 53/56 (95%) | 13/16 | 27/32 (84%) | 0 | 247 |
| claude-opus-5-5 | 120 s | 20/21 | 70% | 15/15 | 55/56 (98%) | 15/16 | 29/32 (91%) | 0 | 332 |

(Words per answer = average over the 16 answerable questions; Claude counted them from the saved
answer files.)

What's behind the numbers (Claude read the answers):
- **h07**: both work out **20 GB** and say it's their own extrapolation from the passages'
  13B and 7B examples. Both add that inference needs about 1.2× that (24 GB), which is in passage
  [1]. So all three Claude models get h07 right; the "WRONG" is the retrieval miss again.
- **Refusals**: all 5 unanswerable questions refused with the exact sentence, then a short note
  on what the passages cover instead.
- **Missed key points**: Sonnet missed 3 (h03 gradient flow, h06 how bagging combines the
  predictions, g47 the TPR formula); Opus missed only h03.
- **h03 can't be covered from the passages.** None of the 5 retrieved chunks for h03 mentions
  gradients or vanishing gradients (Claude searched their text). So the key point "it lets
  gradients flow through deep networks" is something the passages don't say, and every model
  misses it. That makes Opus's 55/56 really 55/55 of what the passages allow.
- **Sentences with [n] went down** (67% and 70%, Haiku 85%). The longer answers cite once per
  paragraph or list item, and code lines count as uncited "sentences" (Opus h03 has three code
  blocks and gets 37%). So a lower share here doesn't mean worse citing.
- **The answers get much longer**: Haiku 136 words, Sonnet 247, Opus 332. Part of the extra key
  points and details comes from simply saying more. The judge rewards coverage and doesn't
  punish length.

**What I learn:**
- The ladder keeps climbing: Haiku 88% → Sonnet 95% → Opus 98% of key points, and no Claude model
  made a single wrong statement. Opus has 15 of 16 complete answers.
- But each step costs more time (35 s → 67 s → 120 s) and much more money per token, and the
  answers double in length. For a study assistant, Haiku or Sonnet may be the better trade.
- Opus judging Opus (98%) is the biggest self-preference risk. Sonnet is only 2 points behind,
  so the order probably holds, but I can't tell how kind the judge is without a check by hand or
  a judge from another company.
- `cited_share` has to be read with the answer's style in mind (paragraph citations, code).
- h03's key point needs fixing in `../eval/answer_eval.jsonl` (move it to details, or drop it).

## Still to do

- [ ] Check the citations of the first run in the PDFs
- [x] Ask a question the books don't cover (GNN message passing): does it say "I couldn't find
      this in the books"?
- [x] Start the ladder with `qwen3.5:0.8b`
- [ ] Check the key points and details in `../eval/answer_eval.jsonl` against the PDFs (especially
  g47: Dixon says ROC is robust to imbalance, Géron says prefer the PR curve when positives
  are rare)
- [x] Build the answer eval script so the models get a score, not just my impression
- [ ] Spot-check about 10 judge verdicts by hand (key points marked covered / not covered)
- [ ] Move up the ladder to API models (Claude Haiku → Sonnet → Opus, then OpenAI); when Claude
      judges Claude answers, spot-check more because of self-preference (Haiku, Sonnet, Opus
      done; OpenAI next)
- [ ] h03: the key point "gradients flow" isn't in any of the 5 retrieved passages; move it to
      details or drop it
- [ ] Check the judge with a judge from another company (e.g. an OpenAI model), at least on the
      Claude answers
- [ ] Run Haiku a second time to see how much the scores move without temperature 0
- [ ] Run `qwen3.5:9b` once with thinking on, to see how much of the gap is thinking
- [ ] Without RAG gets cut off at 500 tokens; it doesn't matter for the comparison (I compare
      RAG answers), but keep it in mind
