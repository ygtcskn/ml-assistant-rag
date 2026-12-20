# How we built ML Assistant RAG

*December 8–20, 2026 · A walkthrough of the decisions, experiments and results*

> How does conformal prediction build prediction intervals?

When we started testing our machine learning assistant, the right response was *“I couldn't find this in the source material.”* The four books in our library didn't cover the question. By the end, we expected a step-by-step explanation and a citation to page 176 of a fifth book.

We changed what the assistant could look up without retraining the language model. That's the idea behind **retrieval-augmented generation (RAG)**. First, find passages that might answer a question. Then, give those passages to a language model and ask it to explain the answer with citations.

Most of the work went into figuring out what had happened when an answer went wrong. Was a page missing? Had we cut an example in half? Did search find the wrong paragraph? Did the model misread a good one? Each chapter follows one part of that investigation.

By v0.3.0 we had **5 books, 20 papers and 4,223 searchable passages**. The first three chapters explain how we prepared them. Chapters 4 and 5 cover the model comparisons. Chapters 6–8 follow the app, the expansion of the library and the final evaluation.

## Contents

1. [Data notes](#chapter-1-data-notes) — Reading PDFs, cleaning text and keeping page numbers
2. [Chunking](#chapter-2-chunking) — Why we replaced a 300-word limit with 512 tokens
3. [Embeddings](#chapter-3-embeddings) — Building three searchable versions of the same books
4. [Search](#chapter-4-search) — Comparing dense search, BM25, hybrid search and reranking
5. [Generation](#chapter-5-generation) — Testing local Qwen and hosted Claude models
6. [App](#chapter-6-app) — Building streaming chat, saving history and adding the fifth book
7. [Papers](#chapter-7-papers) — Reading 20 research papers and citing the right PDF pages
8. [Answer evaluation](#chapter-8-answer-evaluation) — Checking the evidence, answers, citations and Python code

## How the pieces fit together

We prepare the library once and reuse the result across many questions.

```text
Prepare the library
    Book PDFs  →  Clean text and preserve printed page labels
    Paper TeX  →  Read sections and match them to PDF pages
                         ↓
    Split into passages  →  Embed each passage  →  Save the index

Answer a question
    Embed the question  →  Rank passages  →  Number the best matches
                         ↓
    Combine the question, selected passages and recent conversation
                         ↓
    Generate an answer  →  Display it with the numbered sources
```

Three models appear frequently in the chapters. They do different jobs.

| Job | Model we settled on | What it produces |
|---|---|---|
| Find passages | Qwen3-Embedding-4B | A vector of 2,560 numbers for a question or passage |
| Write the answer | Qwen3.5 9B through Ollama | A local response with numbered citations |
| Evaluate saved answers | Claude Opus 5.5 | A checklist of covered ideas and possible mistakes |

The judge ran during evaluation. Ordinary chat skips the grading step. We also made Claude models available as optional answer writers.

## Chapter 1. Data notes

*How do we turn the page a person sees into the text a search model needs?*

### 1.1 Inspect the books before extracting them

We started with four PDFs. We used PyMuPDF to inspect sample pages, count words, read the bookmarks and compare the extracted text with the page layout. All four contained selectable text, so we could work directly with the PDF instead of running optical character recognition.

| Book | Main author | Publisher | PDF pages | Pages selected for processing |
|---|---|---|---:|---:|
| *Deep Learning with Python*, 3rd ed. | François Chollet | Manning | 650 | 608 |
| *AI Engineering* | Chip Huyen | O'Reilly | 535 | 496 |
| *Hands-On Machine Learning*, 2nd ed. | Aurélien Géron | O'Reilly | 851 | 800 |
| *Machine Learning in Finance* | Matthew Dixon | Springer | 565 | 534 |

Our first copy of Dixon's book had only 300 pages. Its table of contents listed all three parts, which made it look complete. Checking the last pages exposed the missing material. We replaced it with the 565-page copy before processing it.

Page length was a poor way to identify useful material. A back cover could contain hundreds of words about machine learning, while an important figure might occupy a page with almost no text. We used bookmarks and visual checks to find the start of the first chapter and the end of the content.

We put each book's filename, title, authors, publisher, page range, chapter level, code font and footnote settings in `config/books.toml`. That let us describe differences between books in one place.

### 1.2 Keep three kinds of page number straight

Take a page from *AI Engineering*.

| Where we look | Number | Why |
|---|---:|---|
| Python | 40 | PyMuPDF counts from zero |
| PDF viewer | 41 | The viewer counts the cover as page one |
| Printed book | 17 | The numbered chapters begin after the front matter |

A citation to page 41 would send a reader looking at the printed numbers to the wrong place. We used the PDF's page label for book citations and kept the underlying index for processing. Dixon's labels also skipped numbers in several places, so one fixed offset wasn't reliable across the library.

### 1.3 Reconstruct paragraphs, code and footnotes

Plain text extraction loses useful clues. A **span** is a piece of a line with a particular font, size and position. We kept those clues long enough to make three decisions in `pdf_reader.py`.

**Where does a paragraph start?** We measured the space between lines. A gap of at least 15 points was a useful signal. For Springer we also looked for an indented first line and guarded against breaking before a lowercase continuation. In the Manning book, punctuation and whether the previous line ended with a space helped distinguish a paragraph break from a wrapped line.

**Which lines are code?** Chollet's listings used JetBrains Mono. Huyen and Géron used Ubuntu Mono. We marked a line as code when all its visible text used the book's code font. This kept an inline function name like `predict()` from turning an entire sentence into code. We surrounded code blocks with Markdown fences so the later steps could recognize them.

**Where do footnotes belong?** Some O'Reilly pages returned the footnotes before the main text. The short horizontal rule above the notes was a better clue than extraction order. Its length was 90 points in O'Reilly, 144 in Manning and 102 in Springer. We located the notes on 540 pages, then checked small raised numbers against the note numbers on that page before removing them. This helped protect mathematical superscripts.

### 1.4 Clean each publisher's layout

The first attempt at repairing broken words gave us a misleading success. Géron appeared to have no words left broken at the bottom of pages. On inspection, some had been joined to the footer. We changed the order of the operations in `text_cleaner.py`.

1. **Normalize Unicode.** NFKC normalization turns the single character `ﬁ` into `fi`. It can also flatten `²` into `2`, one reason to check equations in the original PDF.
2. **Remove repeated headers and footers.** Manning placed the page number and title at the top. O'Reilly used a footer with a page number and often a vertical bar. Springer had running headers and a copyright block on chapter openings. The rules removed 6,566 header and footer lines across the four books.
3. **Count words in the cleaned book.** We used each book as its own spelling reference.
4. **Repair line breaks.** We removed soft hyphens at line endings. For an ordinary hyphen we compared the joined and hyphenated spellings. If the joined form appeared more often, we joined it. Otherwise we kept the hyphen.

That last rule could restore `distribu-` followed by `tion` to `distribution` while preserving `high-level`. A blanket rule to delete every line-ending hyphen would have damaged both code and technical terms.

### 1.5 Rejoin the pages without losing citations

A page break often falls inside an idea. On Géron's pages 398–399, a footnote came between the words “customize the training loop” and “itself”. We held the note until the paragraph had ended.

At each page boundary, we checked whether the text continued a code listing, continued an unfinished paragraph or began a new paragraph. Across the four books we rejoined **538 paragraph continuations and 65 code listings**. We also repaired 16 of 17 remaining words split across pages. A figure caption interrupted the last one in Dixon.

For every nonempty page, we recorded the character position where it began, its PDF index and its printed label. A passage could now run across several pages and still carry a usable citation. One limitation remained. Moving a footnote after a paragraph can move its text beyond its original page boundary.

**What we saved.** For each book, `processed_books.py` wrote a cleaned `.txt` file and a `.pages.json` file containing the page positions. We could now choose passage boundaries independently of the physical pages.

## Chapter 2. Chunking

*How much text should one search result contain?*

### 2.1 Start with whole paragraphs

An entire chapter covers too many topics for one search result. A single sentence can leave out the definition, formula or example that makes it understandable. We wanted a passage, or **chunk**, that made sense when read on its own.

Our first algorithm walked through the cleaned book in order. It added complete paragraphs until the next one would push the chunk over 300 words. Only three paragraphs were longer than that limit, all in Géron. We split those at sentence boundaries.

We started without overlap. Each piece of the book appeared once, which made it straightforward to check for lost words and avoided filling several search results with repeated text. We hadn't yet measured whether overlapping chunks would help.

The first version produced **2,988 chunks**. Every one met our word limit.

### 2.2 Measure what the embedding model actually sees

Our first embedding model, BGE-small, could read 512 **tokens** at a time. A token can be a word, part of a word or punctuation. Its tokenizer splits `numpy` into three pieces and `1024` into two. Code, equations and references use many more tokens per word than ordinary prose.

We ran the tokenizer over every saved chunk with truncation disabled. The counts included the special tokens the model adds at the beginning and end.

| Book | First chunks | Largest chunk in tokens | Over 512 tokens | Revised chunks | Revised median tokens |
|---|---:|---:|---:|---:|---:|
| Chollet | 698 | 961 | 190 | 714 | 467 |
| Huyen | 587 | 598 | 8 | 477 | 475 |
| Géron | 956 | 1,197 | 147 | 946 | 453 |
| Dixon | 747 | 718 | 59 | 698 | 459 |
| **Total** | **2,988** | **1,197** | **404** | **2,835** | — |

One Chollet chunk held seven code listings in just 298 words. It cost **961 tokens**. BGE would have stopped partway through a listing. The complete text would still be on disk, but the missing part couldn't influence whether search retrieved it.

Across the four books, 404 chunks exceeded the limit. Of those, 341 contained fenced blocks. Truncation would have hidden 37,205 content tokens from the embedding model.

### 2.3 Rebuild the chunks in three passes

| Pass | What changed | Chunks across four books |
|---|---|---:|
| 1 | Pack paragraphs up to 512 tokens | 2,627 |
| 2 | Start a new chunk at chapter and section headings | 2,828 |
| 3 | Keep listing titles with their code | 2,835 |

**Pass 1 changed the unit of measurement.** Before adding a paragraph, we tokenized the proposed chunk as a whole. An oversized paragraph could split at sentence endings. Oversized code could split at line breaks. We closed and reopened the code fences as needed and included those extra characters in the token count.

**Pass 2 kept headings with the text they introduce.** One early chunk ended with “Precision/Recall Trade-off”. The next began by referring to “this trade-off”. Either one alone was a poor search result. We matched PDF bookmarks to the cleaned text, allowing for spaces, punctuation and wrapped titles. We located 69 chapter or appendix headings and 435 sections. A heading now starts a new chunk.

This produced more small chunks at section ends. We accepted that cost so a passage about one topic wouldn't silently continue into another.

**Pass 3 protected code examples.** After the heading change, 43 of Chollet's listing titles were separated from their code. We treated a title and the complete code block immediately after it as one piece whenever they fit. Checking for an actual code block mattered because Dixon also used the word “Example” for mathematics. The detached listing count fell to zero.

### 2.4 Inspect a real saved passage

Here is the metadata for the passage that later answered our first search test. The full record also contains the text and its character positions.

```json
{
  "id": "huyen_ai-engineering_1e-0247",
  "chapter": "Chapter 6. RAG and Agents",
  "section": "RAG",
  "first_page": "253",
  "last_page": "255",
  "words": 367,
  "tokens": 511
}
```

This passage is 67 words above our old limit and still fits. That was the benefit of measuring tokens. We could keep more prose together while giving code the space it needed.

**What we checked.** The revised four-book set had 2,835 passages, zero above 512 tokens, balanced code fences and a chapter for every passage. We verified that the words stayed in order. Each book's `.chunks.jsonl` file stores one passage per line. We kept the same BGE token budget when comparing embedding models so each model saw the same passages.

## Chapter 3. Embeddings

*How can a question find a passage even when the author uses different words?*

### 3.1 Turn a passage into numbers

An **embedding** is a list of numbers, also called a vector, that a model computes from text. The model learns to give related questions and passages similar vectors. That lets a question about making a neural network *faster at prediction time* find passages about *speeding up inference*.

We used Sentence Transformers with a CUDA-enabled build of PyTorch on an RTX 4070 Super with 12 GB of video memory. We checked that PyTorch could see the GPU before timing the models. The timings below describe this machine and this collection.

In `embedder.py` we encoded passages in batches of 32. We normalized each vector to length one. That gives us a convenient way to measure similarity with NumPy.

```python
scores = vectors @ question_vector
```

Each row of `vectors` represents one passage. This operation computes a dot product for every row. Because both sides have length one, each score is a cosine similarity. We can sort the scores and look up the text in the same row order.

The collection was small enough to score every passage directly in memory. We used NumPy for the search and kept the index in local files.

### 3.2 Prove the idea on one book

We began with `BAAI/bge-small-en-v1.5` and the 477 passages from *AI Engineering*. They took about 1.5 seconds to encode. The result was a matrix with 477 rows and 384 numbers per row.

We asked **“What is retrieval-augmented generation?”** The three highest scores were 0.792, 0.754 and 0.744. All three passages came from Huyen's RAG section. The top result was passage `0247`, the one we inspected in Chapter 2. It opens the section on pages 253–255.

For BGE we added the model's retrieval instruction to the question. The Qwen3 models supplied their own query prompt. We embedded passage text without the question instruction. This distinction mattered because a short question and a long explanation play different roles in search.

### 3.3 Save the index and detect stale results

We gave every embedding model a separate directory under `data/embeddings/`. For each document we saved two files.

- **`.npy`** contains the matrix of vectors. Row number *n* belongs to passage number *n* in the corresponding list.
- **`.meta.json`** records the model, number of rows, vector size and a fingerprint computed from the ordered passage IDs and text.

Why include the text in the fingerprint? If we change the chunking rule, the first chunk may still be called `0001` while containing different paragraphs. Loading its old vector would let us search for one passage and show another. The loader checks the fingerprint before accepting the vectors.

Changing the embedding model requires matching vectors for both the passages and the question. Changing only the model that **writes** the answer leaves this index usable.

### 3.4 Compare the cost of three embedding models

We encoded the same 2,835 four-book passages with all three models. The last column measures dense search for one question, excluding answer generation.

| Embedding model | Numbers per vector | Build time | Saved vectors | Query time |
|---|---:|---:|---:|---:|
| `BAAI/bge-small-en-v1.5` | 384 | about 8 s | 4 MB | about 8 ms |
| `Qwen/Qwen3-Embedding-0.6B` | 1,024 | 63 s | 11 MB | 30 ms |
| `Qwen/Qwen3-Embedding-4B` | 2,560 | 308 s | 28 MB | 40 ms |

In a model name, **B** means billion parameters. The 4B model fit on the GPU, but used roughly 8 GB of its memory. The 0.6B model used about 1–2 GB. Keeping enough memory available for a local answer model influenced our first choice.

We also projected BGE's 384-dimensional vectors into two dimensions with **t-SNE** and displayed them in Plotly. Each dot represented a chunk. Hovering showed the book, section, pages and opening text. It was useful for inspecting nearby passages. We needed labeled questions to decide which model retrieved better evidence.

## Chapter 4. Search

*Which combination of model and search method gave the answer writer the best evidence?*

### 4.1 Build an answer key

We created `eval/questions.jsonl` with 16 hand-picked questions and 56 questions written from sampled passages, 14 per book. They covered definitions, comparisons, formulas, code, advice and questions that named authors. One hand-picked question about graph neural networks had no known answer in the four books.

That gave us **71 questions with known pages** for the first retrieval comparison. Each question could have several acceptable document and page ranges. We used page numbers because chunk IDs could change when we rebuilt the index.

We scored a hit when a result came from an accepted document and its page range overlapped an accepted range. For example, a passage covering pages 174–176 counts for a question labeled page 176. This checks location. It can't tell us whether the required sentence appears in that particular part of the page.

The test had two limits worth remembering. Questions written while reading a passage can be easier to retrieve than questions someone asks from memory. And for a question comparing two authors, finding just one accepted author counted as a hit. A complete answer might need both.

Two measures helped us interpret the results.

| Measure | What it asks | How we scored it |
|---|---|---|
| **Hit@5** | Did any of the first five passages match? | Count the questions with a match, then divide by the number of labeled questions |
| **MRR@5** | How close to the top was the first match? | Average the reciprocal of its rank, counting a miss as zero |

For three questions whose first matches are at rank 1, rank 4 and outside the top five, Hit@5 is 2/3. Mean reciprocal rank is `(1 + 1/4 + 0) / 3`, or about 0.417. Moving the fourth-place match into first place improves MRR while leaving Hit@5 unchanged.

### 4.2 Find the mistakes in the first baseline

BGE-small with dense search initially found 65 of 71 questions, giving **92% Hit@5 and 0.79 MRR@5**. We read the top results for each of the six misses. Three led to legitimate explanations that our answer key had left out.

| Question | What the first answer key missed |
|---|---|
| Chain-of-thought prompting | Chollet also explained it on pages 502–504 |
| Choosing an LSTM over a SimpleRNN | Chollet's Keras example on pages 368–370 |
| Inverse reinforcement learning in finance | Additional explanations in Dixon's introduction and summary |

After adding those locations, the same search found **68 of 71**, or **96% Hit@5 and 0.84 MRR@5**. The four-percentage-point improvement came entirely from repairing the test.

The remaining problems were more interesting. BGE missed a calculation involving 10 billion weights and 16-bit precision, a question about `predict()`, and a question about fully connected layers for large images. For the last one, an exercise and its answer competed with the explanatory text.

### 4.3 Try four ways to rank passages

**Dense search.** We compared embeddings as described in Chapter 3. It worked well when the question paraphrased a concept. BGE found all 11 definition questions and put a correct passage first for every one.

**BM25 keyword search.** We lowercased the text and split it into words and numbers. BM25 gives more weight to distinctive terms and accounts for document length. It recovered the 16-bit memory example BGE had missed. On six coding questions, both methods found five matches, but BM25 ranked the matches higher on average.

**Hybrid search.** We took the best 50 dense results and the best 50 BM25 results. We combined them with **reciprocal rank fusion**. A passage earned `1 / (60 + rank)` from each list where it appeared. This let us add two rankings even though the original scores used different scales.

That rescued the `predict()` example. It had been below fifth place in both lists, but the two contributions together promoted it. The trade-off was that keyword matches also displaced useful passages on other questions. The hybrid result fell to 66 hits.

**Reranking.** We then tried `BAAI/bge-reranker-base`, a cross-encoder. It reads a question and a candidate passage together and gives that pair a relevance score. We searched for 20 candidates, reranked them and kept five. We tried this after dense, keyword and hybrid search.

With BGE-small, hybrid search plus reranking reached 69 of 71. It was our early favorite for finding at least one match. It also took about 158 ms per question and put a match first only 47 times, compared with 54 for plain BGE dense search.

### 4.4 Change the embedding model and repeat the comparison

Each cell gives **Hit@5 / MRR@5** on the same 71 questions with the corrected labels. BM25 works directly on words, so its score stays the same across embedding models.

| Search method | BGE-small | Qwen3 0.6B | Qwen3 4B |
|---|---:|---:|---:|
| Dense | 96% / 0.84 | **99% / 0.85** | **99% / 0.88** |
| BM25 | 90% / 0.76 | 90% / 0.76 | 90% / 0.76 |
| Hybrid | 93% / 0.83 | 94% / 0.86 | 94% / 0.85 |
| Dense + reranking | 94% / 0.78 | 97% / 0.82 | 96% / 0.82 |
| BM25 + reranking | 92% / 0.77 | 92% / 0.77 | 92% / 0.77 |
| Hybrid + reranking | **97% / 0.79** | 96% / 0.80 | 94% / 0.79 |

With Qwen3, **dense search alone found 70 of 71** for both sizes. Hybrid search plus reranking reduced that to 68 for 0.6B and 67 for 4B. Some good candidates were already near the top and the reranker pushed them down. Reranked searches also took about 155–192 ms per question.

We chose **dense search with Qwen3-Embedding-0.6B** for the first app. It matched 4B's hit count and left more room for generation. The 4B model had the better average rank and put the answer first 56 times, compared with 53 for 0.6B. We kept both indexes to revisit that choice as the collection grew.

### 4.5 Decide when the assistant should decline

Even an unrelated question gets a nearest neighbor. The BGE-small score for the graph neural network question was 0.733, overlapping the range of some legitimate matches. One fixed similarity threshold could reject useful passages or admit irrelevant ones.

We kept returning five results and asked the answer model to decide whether they supported an answer. We then needed to measure whether the model would actually follow that instruction.

## Chapter 5. Generation

*What happens after search has chosen the passages?*

### 5.1 Build the prompt in the generator

The generator lives in `generator.py`. We adapted the structure of the DeepLearning.AI RAG course exercises to our own retriever and local models. For a new question, the generator performs four steps.

1. Fetch the highest-ranked chunks from the requested collection.
2. Number them in order and include the document title, page range, section and passage text.
3. Add instructions to answer from the supplied material and cite each claim with numbers such as `[1]` or `[1][3]`. If the evidence is absent, ask the model to say *“I couldn't find this in the source material.”*
4. Send the prompt to the selected language model. Keep the same ordered list of chunks for the citations displayed in the app.

The number is local to one answer. A citation like `[2]` means the second passage supplied for that question. A later answer may use `[2]` for an entirely different book.

### 5.2 Compare the same question with and without retrieval

We first ran `qwen3:8b` as an end-to-end check. We asked **“How does batch normalization work?”** twice.

- **With retrieval**, the model received three passages from Chollet, pages 276–278, and two from Géron, pages 338–340. It produced five sentences with citations and explained the difference between training and inference.
- **Without retrieval**, it produced a longer tutorial with formulas and stopped mid-sentence at the 500-token output limit. We had no numbered passages to check.

This run established that the pieces worked together. We then moved to four sizes of Qwen3.5 for a controlled comparison. The initial Qwen3 8B run is separate from the results below.

### 5.3 Watch four local models handle two questions

We kept the batch normalization question and added a second one about message passing in graph neural networks. The first tested explanation and citation. The second tested whether the model could decline when the four books offered no support.

| Local model | Batch normalization | Graph neural networks |
|---|---|---|
| `qwen3.5:0.8b` | Copied a passage and repeated a code example until the output stopped | Answered anyway and invented a quotation |
| `qwen3.5:2b` | Summarized the process but omitted a square root and put all citations at the end | Declined |
| `qwen3.5:4b` | Cited sentence by sentence, although one cited source disagreed with the claim | Declined and explained the mismatch |
| `qwen3.5:9b` | Explained the steps, training and inference with citations close to the claims | Declined directly |

The 2B formula was a useful warning about diagnosis. The extracted book equation was hard to read, so we couldn't be certain whether the missing square root originated in extraction or generation. Checking the original page was the next way to distinguish those causes.

### 5.4 Expand to 21 questions and seven models

We selected 16 answerable questions and five expected refusals. The five topics were graph neural networks, normalizing flows, differential privacy in training, label smoothing and conformal prediction. We added the last four to the original question file, bringing it to 76 rows. Only the 71 with known pages entered the four-book retrieval score.

For this comparison we used **Qwen3-Embedding-0.6B, dense search and the same five passages per question** across answer models. These results predate the change to the 4B embedding model.

| Setting | Local Qwen3.5 | Claude Haiku, Sonnet and Opus 5.5 |
|---|---|---|
| Interface | Ollama | Anthropic API |
| Sampling | Temperature 0 | No temperature parameter sent |
| Reasoning | Thinking disabled | Low effort |
| Output budget | 500 tokens | 500 plus 4,000 tokens of room for thinking |
| Context | 8,192 tokens locally | Same numbered source passages in the prompt |

The **512-token** limit in Chapter 2 applies to one passage as measured by BGE's tokenizer. The **8,192-token** setting applies to the local answer model's overall context. The **500-token** limit controls how much it can generate. They solve different problems.

### 5.5 Learn what the automatic checks missed

Our first scoring script checked whether the model answered or declined, whether citations were in range and whether any cited passage overlapped a labeled page. It also estimated how many sentences contained citations. We fixed a sentence splitter that had separated citations from sentences ending just before them.

Search found a labeled page for **15 of the 16** answerable questions. The exception was this one.

> How much memory do the weights of a 10-billion-parameter model take in 16-bit format?

At 16 bits, each weight takes two bytes. Ten billion weights therefore take 20 billion bytes, or about **20 GB**.

| Model | Answer | What happened |
|---|---:|---|
| Qwen3.5 2B | 14 GB | Reused a 7-billion-parameter example |
| Qwen3.5 4B | 20 GB | Correctly scaled the calculation |
| Qwen3.5 9B | 10 GB | Reached 20 billion bytes, then converted the result incorrectly |

All three failed the same automatic check. With no labeled page in the retrieved set, the script expected a refusal. It couldn't distinguish correct reasoning from faulty arithmetic. A score of 20/21 on that check meant the decision to answer or decline matched the rule 20 times. It said little about the substance of the answers.

### 5.6 Grade the substance against the sources

Our first attempt at grading gave Claude Opus 5.5 the question, the answer and a **rubric**, or checklist of ideas. In one 9B run, three of its seven flagged statements reflected wording in the books themselves. We added the exact passages the answer model had seen so the judge could check each claim against its source.

We also separated **56 required ideas** from **32 optional details** across the 16 answerable questions. The judge could now give credit for explaining a method while recording that an example or implementation detail was missing.

| Model | Required ideas | All ideas covered | Optional details | Statements flagged wrong |
|---|---:|---:|---:|---:|
| Qwen3.5 0.8B | 32/56 (57%) | 4/16 | 6/32 | 14 |
| Qwen3.5 2B | 36/56 (64%) | 5/16 | 15/32 | 14 |
| Qwen3.5 4B | 42/56 (75%) | 8/16 | 13/32 | 7 |
| **Qwen3.5 9B** | **44/56 (79%)** | **9/16** | **14/32** | **7** |
| Claude Haiku 5.5 | 49/56 (88%) | 9/16 | 18/32 | 0 |
| Claude Sonnet 5.5 | 53/56 (95%) | 13/16 | 27/32 | 0 |
| Claude Opus 5.5 | 55/56 (98%) | 15/16 | 29/32 | 0 |

We also caught a scoring error in the 2B run. The judge returned three checks for a question about `predict()` that had only two required points. The third check was empty but marked correct. The table uses the corrected results. The later evaluation checks that the judge returns exactly one decision per point.

The earlier automatic scores show why a separate check for correctness mattered.

| Model | Answer or decline check | Sentences with a citation | Cited a labeled page | Generation time for 21 questions |
|---|---:|---:|---:|---:|
| Qwen3.5 0.8B | 17/21 | 19% | 6/15 | 23 s |
| Qwen3.5 2B | 19/21 | 29% | 12/14 | 38 s |
| Qwen3.5 4B | 20/21 | 84% | 15/15 | 72 s |
| Qwen3.5 9B | 20/21 | 80% | 15/15 | 68 s |
| Claude Haiku 5.5 | 20/21 | 85% | 15/15 | 35 s |
| Claude Sonnet 5.5 | 20/21 | 67% | 15/15 | 67 s |
| Claude Opus 5.5 | 20/21 | 70% | 15/15 | 120 s |

The citation columns only include responses the script classified as answers when a labeled page was available. For 2B, one response answered and then appended the refusal phrase, leaving 14 eligible responses. The sentence measure also penalized code and lead-in lines. Times exclude retrieval and include network time for Claude.

### 5.7 Choose a default and keep the comparison in perspective

**Qwen3.5 9B became the local default.** It covered the most required ideas among the local models. The gap over 4B was two ideas, and both had seven flagged statements. The memory calculation showed why bigger models still need checking.

The three Claude models covered more required ideas in this run. Opus missed one about gradient flow through residual connections. None of the five retrieved passages explained that point, so improving the answer would also require improving the evidence.

These were small, single-run comparisons. The judge can vary between runs, Opus graded its own answers and longer responses had more chances to cover details. A zero under “Statements flagged wrong” means the judge found no such statements in that sample.

## Chapter 6. App

*How did the experiments become a tool we could use for everyday study?*

### 6.1 Put search and generation behind FastAPI

Running a Python script worked for comparisons. For a conversation, we wanted to ask another question without loading the embedding model and the index again. We put that work in a FastAPI server. The Streamlit page could then focus on the conversation.

The backend loads the embedder and book index once per process. It searches once for each question and uses the same ranked passages to build both the prompt and the source list. That keeps the numbers in the answer aligned with the sources on screen.

| Route | What we use it for |
|---|---|
| `GET /health` | Check the selected index, passage count, embedding model and search method |
| `GET /models` | Get the supported answer models and the default |
| `POST /ask` | Return a complete answer, numbered sources, model name and elapsed time |
| `POST /ask/stream` | Return sources immediately after search, followed by pieces of the answer and the final time |

The API checks that a question contains 3–1,000 characters and that the requested passage count is between 1 and 10. Our default is five. We checked the local answer routes and verified that an unknown model returned HTTP 400 and an empty question returned 422.

### 6.2 Turn a single response into a conversation

We built the interface in stages.

1. **One question at a time.** The first Streamlit form sent a question and displayed the full response. Testing batch normalization again let us compare the page with the earlier command-line output. Streamlit rendered the Markdown and equations.
2. **Readable citations.** A passage entirely on page 277 now appeared as `p. 277`. Longer passages used a range. We put the source list under each answer so earlier citations stayed with the answer they belonged to.
3. **Streaming.** The API sent one JSON event per line. The first event carried the sources, the next events carried text and the last one held the elapsed time. The page displayed each piece as it arrived.
4. **In-memory history.** Streamlit reruns the script on interactions. Session state kept the messages visible across those reruns.
5. **Saved chats.** Each conversation received its own ID and a local JSON file under `data/chats/`. Reopening a chat restored the answer, sources, model and timing without generating it again.

That gave us **v0.1.0**, a working four-book assistant with a streaming interface and saved history. The next step was making the saved conversation useful to the model itself.

### 6.3 Add the fifth book and retest search

For **v0.2.0** we added *Deep Learning for Time Series Cookbook* by Vitor Cerqueira and Luís Roque. It exposed a new PDF problem. Packt used the same font for Python listings, inline names and URLs. The listings were about 9 points, while inline text was closer to 10.

We used the font size and vertical spacing together, repaired certain imports and identifiers wrapped by the typesetter, and kept related code lines together across blank lines. The cookbook added **252 chunks**, taking us from 2,835 to **3,087**.

This also changed the answer key. Page 176 explained how conformal prediction builds prediction intervals. We moved question `h20` from the refusal group to the answerable group and wrote three required points. The book set still had 76 questions, now with **72 labeled questions and four refusal checks**.

We repeated dense retrieval with both Qwen embedders on the same five-book index.

| Embedding model | Hit@5 | MRR@5 | Additional cookbook checks |
|---|---:|---:|---:|
| Qwen3-Embedding-0.6B | 70/72 (97.2%) | 0.837 | 18/18 |
| Qwen3-Embedding-4B | 71/72 (98.6%) | 0.871 | 18/18 |

The 4B model recovered the 16-bit memory question and one about speeding up prediction, but lost a question on sequence models for text. That made the net gain one hit. The 18 supplemental cookbook checks were separate from the 72-question score.

The v0.2.0 release still used 0.6B. **After the five-book comparison we switched to Qwen3-Embedding-4B** for the better ranking and slightly higher hit count. We kept dense search and the local Qwen3.5 9B answer model.

### 6.4 Give the model recent context

Keeping a conversation on screen and letting a model use it are two separate operations. We originally stored the chat but sent only the new question to the model. We changed both answer routes to include up to the **ten most recent messages**. Each user message and each assistant message counts as one.

We tested a short exchange.

> **First question** — How does batch normalization work?
>
> **Follow-up** — And what does it do at inference time?

In the same conversation, the model could tell what “it” referred to. In a fresh chat, it lacked that context. We kept earlier questions and answers as plain messages and supplied retrieved passages only for the latest question.

One limitation remains. **Search still sees only the latest question.** A model can understand “it” from the chat and still receive unrelated passages. Asking “What does batch normalization do at inference time?” gives search a clearer target. Rewriting short follow-ups before retrieval is a possible future improvement.

### 6.5 Know what stays on the machine

The usual path runs embedding, search and Qwen generation locally. We keep the original documents, extracted text, vectors, chats and detailed evaluation outputs outside Git. The repository holds the code, configuration, question sets and scoring rules.

If you choose Claude Haiku, Sonnet or Opus in the app, the question, recent history and retrieved passages go to Anthropic. Those calls incur API charges. The separate Claude grading runs also used the API.

## Chapter 7. Papers

*How could we search research papers alongside books and still cite an exact PDF page?*

### 7.1 Use LaTeX for the text and the PDF for citations

We added **20 arXiv papers covering 526 PDF pages**. Papers introduced two-column layouts, equations, tables, references and appendices. The authors' LaTeX source gave us the intended reading order and mathematical notation. The published PDF gave readers a page they could open and check.

The papers fell into four broad groups.

| Area | Papers |
|---|---|
| Language models and architectures | Encoder–decoder translation, Attention Is All You Need, BERT, RoBERTa, GPT-3, Llama 2 |
| Vision and representation learning | ResNet, Xception, YOLO, CLIP, Segment Anything |
| Training and adaptation | Batch normalization, auto-encoding variational Bayes, adapters, LoRA, QLoRA |
| Retrieval, reasoning and evaluation | Retrieval-augmented generation, chain-of-thought prompting, Chameleon, MT-Bench and Chatbot Arena |

We recorded each paper's revision-specific arXiv ID, filename, page count, source archive checksum and reference boundaries in `config/papers.toml`. Two revisions of a paper can have different page numbers. We wanted the source text and citation link to refer to the same revision.

### 7.2 Read the LaTeX in document order

The paper pipeline had its own reader and reused the chunk and vector formats from the books.

1. **Download and verify.** `download_papers.py` fetched the versioned source package and checked its SHA-256 checksum. Valid cached copies could be reused.
2. **Find the document.** `tex_reader.py` read the package in memory, found the main document and followed included files in order. That kept unused drafts and templates out of the text. No TeX compilation was needed.
3. **Clean the body.** `tex_cleaner.py` extracted the abstract and sections, kept mathematical expressions as TeX and removed formatting commands and the bibliography. Sixteen papers contained material after the references, so stopping at the first bibliography would have lost useful content.
4. **Build passages.** `papers.py` used the existing 512-token policy and started new passages at headings. A final token-based split handled oversized equations or tables.

Figures are still a limitation. We can retain a caption, but the pipeline doesn't interpret a diagram. Complicated macros and tables can also lose structure during cleaning.

### 7.3 Recover page numbers from the PDF

LaTeX source has no reliable record of where a particular PDF page ends. We built a matcher in `paper_pages.py`.

1. Verify the PDF's revision and page count. Exclude bibliography lines and resume at the appendix where applicable.
2. Collect sequences of four consecutive words on each page. Keep decimal values together so numbers in a results table can help identify its location.
3. Discard phrases that appear on several pages of the same paper. A repeated phrase can't identify one page reliably.
4. For each passage, count matches on each page. Require at least two matches on the strongest page. Include an adjacent page if it has at least three matches.
5. For an isolated display equation, allow a page to be inferred when the passages on both sides are in the same section and agree on the page.

Four passages received an inferred page. Fourteen fragments had too little evidence for a citation, so we left them out. We kept **1,136 paper passages**. Paper citations use physical PDF pages starting at one and link to the matching arXiv revision.

### 7.4 Combine the indexes in v0.3.0

We could add the papers without reprocessing the five books. Each document kept its own chunks and vectors. The server loaded the paper index when a request needed it, then combined the rows with the existing book index for mixed searches.

| Search scope | Passages available | How five results are chosen |
|---|---:|---|
| `books` | 3,087 | Rank only the five books |
| `papers` | 1,136 | Rank only the 20 papers |
| `all` | **4,223** | Rank all 25 documents together, with no quota for either source type |

The combined prompt treats passages as quoted evidence. That matters for papers containing sample prompts or instructions that the assistant could otherwise mistake for a request.

**The release and the latest screen differ.** The v0.3.0 release offered a Books, Papers or All search selector and started in Books. The API still supports all three choices and defaults to books if no scope is supplied. The current Streamlit screen sends `all`. Its left panel browses book and paper previews, the middle holds the chat and the right lists saved conversations. Switching the preview tab leaves search unchanged.

### 7.5 Check whether papers displaced useful book results

We kept the 72 labeled book questions and added 40 paper questions, two per paper. We used the 4B embedder, dense search, five results and no reranker. The first check confirmed that searching only the books returned the same five passage IDs in the same order as the earlier five-book 4B run for every labeled question, after accounting for a filename change.

| Questions | Search scope | Hit@5 | MRR@5 |
|---|---|---:|---:|
| 72 book questions | Books | 71/72 (98.6%) | 0.871 |
| 72 book questions | All | 69/72 (95.8%) | 0.850 |
| 40 paper questions | Papers | 38/40 (95.0%) | 0.812 |
| 40 paper questions | All | 38/40 (95.0%) | 0.770 |

For the books, 17 of 72 top-five lists changed. The sequence-model question was already a miss. The memory calculation and the question asking how Chollet and Huyen describe RAG became additional misses. A useful research paper could take a place in the top five, yet the original answer key required a book page.

For the papers, 21 of 40 lists changed. Both searches missed questions about mask stability in *Segment Anything* and the program modules in *Chameleon*. We checked that the expected passages existed in the index. The problem was their ranking.

This was the first clear cost of combining the libraries. The collection offered more potential evidence, while the answer model still received only five passages.

## Chapter 8. Answer evaluation

*Once a relevant page appears in search, how often does the assistant give a complete, supported, usable answer?*

### 8.1 Separate the app from the experiment

We ran a second evaluation with `scripts/evaluate_combined.py`. It built an alternative paper index in memory, leaving the app's saved index unchanged. This distinction explains why the final experiment has different counts and different misses from Chapter 7.

| Setting | App index | Offline experiment |
|---|---:|---:|
| Book passages | 3,087 | 3,087 |
| Paper passages | 1,136 | 892 |
| Combined passages | 4,223 | 3,979 |
| Can paper passages cross section headings? | No | Yes |
| Passage budget | 512 BGE tokens | 512 BGE tokens |
| Passages sent for generation | 5 by default | 7 |
| Retrieval | Qwen3-Embedding-4B, dense | Qwen3-Embedding-4B, dense |

For the experiment, we allowed the end of one paper section and the beginning of the next to share a passage. This reduced the number of short passages. We compared retrieval at five and seven **on that same alternative index**. We generated answers only at seven, so we didn't measure how generation quality changed between five and seven.

### 8.2 Build a larger test set

We reused 72 book questions and 40 paper questions. Those 112 questions had already helped us choose settings. We added 30 fresh questions, ten each in general machine learning, deep learning and Python. They were written against the collection before we checked their ranks.

The counts below refer to different parts of the evaluation.

- **142 questions had accepted pages.** We could measure retrieval for all of them.
- **57 of those 142 also had grading checklists.** These included 17 book, 10 paper and all 30 fresh questions. The other 85 tested search only.
- **Four more questions tested refusal.** They had no accepted page in the test set. As the library grows, their status needs to be checked again, just as we did for conformal prediction.

That gave us **146 questions in total and 61 generated responses**.

### 8.3 Run retrieval, generation and judging separately

We saved each stage so we could inspect individual failures without paying to grade the same answer twice.

1. **Retrieve.** Rank the top ten passages per question and record where the first accepted page appears. For questions with a grading checklist, save the first seven numbered passages exactly as the generator will see them.
2. **Generate.** Ask Qwen3.5 9B each question independently, with no previous chat history. Use temperature zero, thinking off, an 8,192-token context and a 500-token response limit.
3. **Judge.** Give Claude Opus 5.5 the question, passages, rubric and answer. Ask for each required point and optional detail separately, then flag factual, support, citation and programming problems.
4. **Report.** Combine page ranks, model answers and judgments by question ID. Check citation numbers and compile fenced Python snippets. Running the code was a separate hands-on check.

Median local generation took **3.12 seconds**, excluding retrieval. None of the 61 responses reached the output limit. The paid grading run used 412,982 input tokens and 22,728 output tokens.

### 8.4 Read the results by question group

| Group | Page in top 5 | Page in top 7 | Required points covered | Answers covering every point |
|---|---:|---:|---:|---:|
| Original books | 71/72 | 72/72 | 46/59 | 8/17 |
| Original papers | 38/40 | 40/40 | 20/22 | 9/10 |
| New general ML | 10/10 | 10/10 | 27/29 | 8/10 |
| New deep learning | 10/10 | 10/10 | 28/31 | 7/10 |
| New Python | 10/10 | 10/10 | 33/33 | 10/10 |
| **Total** | **139/142** | **142/142** | **154/174** | **42/57** |

The three extra matches were easy to identify. The sequence-model explanation ranked sixth. A question about retrieval collapse in the original RAG paper and the question on Chameleon's program modules both ranked seventh. Both paper answers cited the seventh passage and earned full credit.

On this run, the assistant covered **88.5% of required ideas** and **73.7% of graded answers covered every required idea**. The 30 newer questions accounted for 88 of 93 required points, or 94.6%. Across the full graded set, the model also covered 25 of 46 optional details.

The 142/142 result describes page overlap on this particular test set. It includes questions we used during development. It doesn't establish that a new question will find the right explanation or that the resulting answer will be correct.

### 8.5 Inspect errors that the totals hide

The judge recorded issues separately from required points. Among the 57 answerable cases, it flagged five answers for factual issues, four for unsupported claims, nine for citation problems and two for code issues. Some answers appear in several groups. Counting distinct answers in the saved judgments gives **14 with at least one flag, including 11 of the 42 that covered every required point**.

Three examples show how these checks caught different failures.

**A page hit with the crucial sentence missing.** The LoRA question asked how matrices A and B are initialized. Search reached page four at rank two, but the initialization sentence was in the preceding chunk. The answer said both matrices started at zero. The expected explanation was that A starts with random Gaussian values and B starts at zero, making the initial update zero. The answer earned one of three required points.

**An answer with a nonexistent citation.** A learning-curve question earned all three required points, but the model cited `[9]` when it had only seven sources. Overall, 53 of the 57 answers cited at least one labeled page. That measure alone cannot establish that every claim is supported.

**A refusal after giving an answer.** On label smoothing, the model gave an explanation without enough evidence and then appended the refusal phrase. The early substring check would have counted this as a refusal. The later judge examined what the response actually did. The assistant correctly declined **three of four** controls.

### 8.6 Run the generated Python

The ten Python answers earned **33/33 required points**. All ten compiled. We then reviewed the snippets and ran them on small synthetic inputs, providing the variables named in the questions. **Six passed unchanged.** Four needed corrections.

| Task | What the original snippet did | Correction that passed |
|---|---|---|
| Fit a preprocessing pipeline | Left the fit and transform calls in comments | Run the fit on the training data and transform both splits |
| Tune a random forest | Created a replacement estimator and lost the supplied settings | Pass the supplied forest into the grid search |
| Train a PyTorch model | Reversed the loss arguments and failed with integer class labels | Call `loss_fn(predictions, y)` before backpropagation |
| Resample hourly weather data | Referred to `data` even though the input was named `weather` | Use `weather.resample('D').agg(stat_by_variable)` |

The judge caught the forest and weather problems. Execution exposed the other two. The PyTorch case is especially instructive. The model knew to clear accumulated gradients, which was the main point of the question. A separate mistake in the same training step still prevented it from running.

### 8.7 Revisit the questions we started with

**What is RAG?** Our first one-book experiment found Huyen's passage `0247`. In the combined experiment, the same passage still ranked first. The original RAG paper by Lewis and colleagues appeared second and Chollet's explanation third. The answer covered all five required points. The library could now connect a textbook explanation to the original research.

**How much memory do the 16-bit weights take?** This time, source `[5]` contained Huyen's *Memory Bottlenecks* section on pages 328–329. Qwen3.5 9B answered **20 GB** and cited it. The model that had made the early arithmetic error now had the worked example in front of it.

**How does conformal prediction build prediction intervals?** The cookbook's passage `0191` ranked second. It contained 323 words, measured 487 tokens and covered printed pages 174–176. The answer cited `[2]` and covered all three required ideas.

1. Measure forecast errors on observations set aside for calibration.
2. Use those errors to select a threshold for the desired coverage.
3. Apply the threshold around a new point forecast to construct the interval.

That was the change we wanted when we added the fifth book. The assistant could explain the method, and the reader could go straight to the page that supported it.

## What we would check first when an answer goes wrong

By the end, we had a practical way to investigate a weak answer. Start at the original page and follow the evidence through the system.

| What you notice | First thing to check | What taught us this |
|---|---|---|
| A topic seems completely absent | Is the source complete and in the selected collection? | The incomplete finance PDF and the fifth book |
| A passage is garbled | Compare the PDF with the cleaned text and code indentation | Wrapped imports and damaged formulas |
| The right page appears but a fact is missing | Read the preceding and following chunks | The LoRA initialization sentence |
| A useful passage falls outside the first five | Inspect its rank and the other sources competing for a place | The paper answers at rank seven |
| The answer cites a page but makes a questionable claim | Read the specific passage and verify the calculation | The 10 GB answer |
| The code looks correct | Execute it on the inputs the question promised | The four snippets that needed fixes |

The most useful habit we developed was to keep three questions separate. **Did search find the evidence? Did the model explain it faithfully? Does the answer work when we use it?** Each question needed its own test.
