# Generation notes

How an LLM turns the retrieved chunks into an answer, and how different LLMs compare. The
search that finds the chunks is in `search.md`; this file starts where search ends.

## Goal

Give the LLM the top 5 chunks from my search (Qwen3-Embedding-0.6B, dense) and have it answer
**only from them**, citing each claim with `[n]`. A cited chunk has a book and pages, so I can
check any sentence in the PDF.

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
material." Same 5 unrelated sources as with 0.8b. That's the right answer, though not the exact
sentence I asked for ("…in the books"). When I score refusals with a script later, it shouldn't
check for that exact sentence (e.g. look for "couldn't find").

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

## Still to do

- [ ] Check the citations of the first run in the PDFs
- [ ] Ask a question the books don't cover (GNN message passing): does it say "I couldn't find
      this in the books"?
- [ ] Start the ladder with `qwen3.5:0.8b`
- [ ] Build a small answer eval (~15 questions) so the models get a score, not just my
      impression
- [ ] Without RAG gets cut off at 500 tokens; it doesn't matter for the comparison (I compare
      RAG answers), but keep it in mind
