# Chunking notes

How I cut each book's cleaned, joined text into chunks for the RAG. What the text looks like
and how I cleaned it is in `data_notes.md`. This file is only about chunking.

## The size

I'm using chunks of about 300 words. Roughly 1 word ≈ 1.3 tokens, and the embedding model
I'm planning to use (bge-small) only reads 512 tokens, which is about 390 words. Anything
longer gets cut off without a warning. Every book has pages longer than that (up to 633
words in Géron), so one page per chunk is out. 300 words is the safer choice.

Every chunk should also know its printed page (for citations), and later its chapter and
section title (cleaned up), for better citations and better search.

## Decision: start with paragraph packing, try others later

Methods I looked at:
- **Fixed size:** cut every N words, maybe with some overlap.
- **Recursive splitting:** cut at empty lines, then at lines, then at sentences.
- **Paragraph packing:** add whole paragraphs to a chunk until the next one would go over the size.
- **By sections:** cut at chapter and section headings.
- **Semantic chunking:** cut where the meaning of neighbouring sentences changes.
- **Small-to-big:** search small chunks, but give the LLM the bigger piece around them.
- **Contextual chunks:** glue a short note about where the chunk sits to its front, written
  by an LLM or just made from the book, chapter and section titles.
- **LLM-based:** let an LLM cut or rewrite the text.

**Version 1 is paragraph packing**, at about 300 words per chunk. My paragraphs are already
clean, code is fenced and footnotes sit next to their paragraph, so chunks will rarely cut a
sentence or a listing. A paragraph that's too long on its own will need to be split further.

**I'm going to try the other methods later too**, and compare them with evals: fixed size as
the baseline, section titles on each chunk, small-to-big, contextual chunks, and maybe
semantic chunking. Comparing them is part of the point of this project.

## The paragraphs of the joined text (`check_joined_paragraphs.py`)

Packing works with whole paragraphs, so a paragraph over 300 words is the one problem case.
Per page there were only 0 / 0 / 2 / 0, but joining pages made some paragraphs longer.
`scripts/check_joined_paragraphs.py` loads each saved book (`load_joined_book`), splits it at
the empty lines, finds each paragraph's page with `bisect` on the page starts (the last page
that starts at or before the paragraph), and counts words.

| Book | Paragraphs | Median words | Longest | Over 300 |
|---|---|---|---|---|
| Chollet | 6,480 | 16 | 253 | 0 |
| Huyen | 3,826 | 37 | 204 | 0 |
| Géron | 6,275 | 23 | 373 | **3** |
| Dixon | 4,814 | 25 | 299 | 0 |

- **Only 3 paragraphs in all four books are over 300 words, all in Géron, all prose:**
  p. 32 (373, `'In some cases, it’s easy to get a large amount of data for t…'`), p. 520 (314,
  `'In Chapter 14, we saw that a 2D convolutional layer works by…'`), p. 559 (334, `'To
  understand how a Multi-Head Attention layer works, we mus…'`). Splitting those at sentence
  ends will do. **No code listing is over 300**, so I don't need a rule for splitting code.
- Joining pages made some paragraphs longer (Huyen's longest 182 → 204, Géron 2 → 3 over 300),
  but not by much.
- **The counts make sense:** per-page paragraphs minus the joined page breaks, plus one
  paragraph per page with footnotes. Huyen 3,701 − 70 + 195 = 3,826, Géron 6,240 − 218 + 253 =
  6,275, Dixon 4,914 − 158 + 58 = 4,814. Chollet comes out 1 higher than that (6,602 − 157 + 34
  = 6,479, I got 6,480). Not checked why.
- **Paragraphs are small** (median 16–37 words), so most chunks will be several paragraphs
  packed together.

## Decision: no overlap in version 1

Overlap (repeating the end of one chunk at the start of the next) helps when a cut falls in
the middle of a sentence, or when a chunk starts with "This approach…" and loses what it refers
to. Packing only cuts between paragraphs, so the first problem almost never happens. The second
can. Overlap costs more chunks, repeated text when neighbouring chunks are both retrieved, and
less room for new text under the 300-word cap. Published comparisons are mixed.

**Version 1 has no overlap.** It's the simpler baseline. **I might add it later** as an
experiment: start each chunk with the last paragraph of the chunk before, if that paragraph is
short (e.g. 50 words or less), and compare with and without in my evals.

## Paragraph packing (`chunk_book` in `chunker.py`)

`src/ml_assistant_rag/chunker.py`:
- `pieces_of(text)` cuts the book text at the empty lines into `(start, end)` positions. A
  paragraph over 300 words is cut at sentence ends instead (`sentence_spans`, the regex
  `(?<=[.?!])\s+`).
- `chunk_book(text, starts)` packs pieces into a chunk until the next one would go over
  `MAX_WORDS = 300`, then starts a new chunk.
- A chunk is one slice of the book text, `text[start:end]`, so it keeps the `"\n\n"` between
  its paragraphs and nothing has to be glued back. Each chunk is
  `{text, start, end, words, first_page, last_page}`. The pages come from `page_at` (`bisect`
  on the page starts), and `last_page` is the page of the chunk's last character.

`scripts/check_chunks.py` loads the saved books, chunks them and checks the result:

| Book | Chunks | Median words | Smallest | Largest | Under 100 | Over a page break |
|---|---|---|---|---|---|---|
| Chollet | 698 | 279 | 102 | 300 | 0 | 507 (73%) |
| Huyen | 587 | 276 | 144 | 300 | 0 | 410 (70%) |
| Géron | 956 | 270 | 37 | 300 | 3 | 677 (71%) |
| Dixon | 747 | 271 | 57 | 300 | 5 | 461 (62%) |

- **2,988 chunks in all**, none over 300 words.
- **Nothing lost:** in every book the chunks are in order, only spaces/empty lines sit between
  them, and the words in all chunks add up to exactly the words in the book.
- **Chunks are full:** median 270–279 words, close to the 300 cap, because most paragraphs are
  small.
- **Most chunks run over a page break** (62–73%). That makes sense: a chunk is about as long
  as a page, so it usually crosses one. Those get cited as two pages, e.g. "pp. 365–366".
- **8 small chunks (under 100 words)**, in Géron (smallest 37) and Dixon (smallest 57). Not
  checked what they are (maybe the last chunk of the book, or one closed early before a big
  paragraph).
- Samples look right. They also show things I already know about:
  - A chunk can start in the middle of a list (Chollet `'¡ Given an incomplete sentence, …'`),
    so the sentence that introduces the list is in the chunk before. That's the case overlap
    would help with.
  - A chunk can run from one section into the next (Géron `'… Figure 8-10. Swiss roll …'` then
    the heading `'Selecting a Kernel and Tuning Hyperparameters'`). That's for when I add
    section titles.
  - Dixon's math is still messy (`'… f ∼MGP(μ, k′, \x06) …'`), as decided.

## Saving the chunks (`save_chunks` in `processed_books.py`)

Each book's chunks go to `data/processed/<book>.chunks.jsonl` (git-ignored, like the rest of
`data/`). JSON Lines: one chunk per line, each line a JSON object. Every chunk gets two more
fields:
- `id`: the book name plus a 4-digit number, e.g. `huyen_ai-engineering_1e-0042`. The
  embedding store and my evals will point to chunks by this id.
- `book`: the book's file name without `.pdf`. Title and author can be looked up in
  `books.toml` from it.

`load_chunks(book)` reads them back. `uv run python -m ml_assistant_rag.processed_books` now
builds everything in one go: clean, join, save the text, chunk, save the chunks, and read both
back to check.

Result: **698 / 587 / 956 / 747 chunks saved, and read back exactly the same** in all four
books (every chunk minus `id` and `book` equals what `chunk_book` made). The joined text and
page starts still read back the same too. The first chunks are pages 1–2 (Chollet, Huyen),
1–1 (Géron) and 3–3 (Dixon, whose first content page is labelled 3).

## Chunk quality review (2026-12-15)

> GPT ASTRA = "Keep the 2,988 chunks as the baseline. Once you have retrieval scores, try packing by token count first, then test keeping headings and code examples with their explanations."

### What fits in the embedding model?

I counted the tokens in each saved chunk with the `BAAI/bge-small-en-v1.5` tokenizer,
including special tokens, with truncation off. The inputs were just the chunk texts.

| Book | Chunks | Median tokens | Most tokens | Over 512 tokens |
|---|---:|---:|---:|---:|
| Chollet | 698 | 409 | 961 | 190 (27.2%) |
| Huyen | 587 | 367 | 598 | 8 (1.4%) |
| Géron | 956 | 387 | 1,197 | 147 (15.4%) |
| Dixon | 747 | 392 | 718 | 59 (7.9%) |
| **Total** | **2,988** | **384** | **1,197** | **404 (13.5%)** |

The 300-word cap kept every word in the saved text, but a 512-token cutoff would leave
37,205 content tokens out of the embeddings. **341 of 822 chunks with fenced blocks**
exceed the limit, compared with 63 of 2,166 without them. In 171 chunks the cutoff falls
inside the content of a block. Chollet 0139 packs seven listings into 298 words (961 tokens).
The cutoff falls in listing 4.20, before the example of retraining the model.

### What gets separated?

Only 4 of the 2,984 boundaries fell inside paragraphs, all at sentence ends. Every chunk
had balanced code fences. A review of 48 sampled boundaries and checks across all four
books still found places where retrieving one chunk could leave out important context.

- **Headings.** Of 1,248 headings matched to PDF bookmarks by title and page, 309 ended
  a chunk. Géron 0103 ends with “Precision/Recall Trade-off” and 0104 opens by referring
  to “this trade-off” without the heading.
- **Code.** At 94 boundaries a colon ends one chunk and a fenced block starts the next.
  In 21 Chollet examples the listing title and code are separated. Géron 0631, the
  shortest chunk (37 words), contains a complete masking example. Its introduction is
  in 0630 and its results are in 0632.
- **Lists.** Huyen 0321 gives the reciprocal rank fusion formula and defines two terms.
  The explanation of `k` starts 0322.
- **Citations and extraction.** In 21 cases a moved footnote starts in a chunk whose
  page range excludes its source page (e.g. Huyen 0033 cites p. 29 for a note from p. 28).
  Also, 319 Dixon chunks contain unusual control characters. Check the original equations
  when evaluating math questions, especially Dixon 0522.

### Experiment to repeat after the baseline

An in-memory trial packed whole paragraphs up to 510 content tokens plus 2 special tokens.
Only four paragraphs needed splitting, all fenced blocks. Splitting those at line boundaries
and closing and reopening the fences gave **2,628 chunks** (665 / 458 / 860 / 645).
All fit in 512 tokens and retained the original words in order. The saved files stayed
unchanged. Whether retrieval improves is still open.

Compare Hit@5 and MRR on the same questions with the same model. Match answers by book
and supporting passage because chunk IDs change. Then try keeping headings and listing
titles with the text that follows. Count any added titles in the 512-token budget.

## Decision: chunking version 2 (2026-12-15)

The token count showed that 404 of my 2,988 chunks (14%) are over bge-small's 512 tokens (see
`embeddings.md`), so the end of those chunks would never be embedded. I'm changing the chunker:

1. **512 tokens instead of 300 words.** The packer counts bge-small tokens (`[CLS]` and `[SEP]`
   included). A paragraph that's too long on its own gets split: prose at sentence ends, code at
   line breaks. A code block that gets split keeps its fences on both parts, and the added
   fences count toward the 512.
2. **Chapter and section on every chunk**, from the PDF bookmarks (chapter level per book in
   `books.toml`, section = the level below). Titles cleaned up (tabs, trailing spaces, Dixon's
   LaTeX quotes).
3. **A heading stays with the paragraphs after it.** A chunk never ends with a heading.
4. **A listing title stays with its code** (Chollet `'Listing 2.1  Loading the MNIST dataset in
   Keras'` + the code block below it).

Packing by tokens also fits the two Qwen3 models (they read much longer texts), so all three
embedding models get the same chunks. The 2,988 word-based chunks can stay as a baseline to
compare against in the evals.

### Step 1: packing by 512 tokens (`chunker.py`)

- `MAX_WORDS = 300` is replaced by `MAX_TOKENS = 512`. `token_count` uses bge-small's
  tokenizer (`[CLS]` and `[SEP]` included). The packer asks: "how many tokens would the whole
  chunk text have if I add this piece?" and counts the real text, because tokens don't simply
  add up piece by piece.
- Pieces are now `(start, end, in_code)`. A paragraph over 512 tokens is split: prose at sentence
  ends, a code block at line breaks (`line_spans`: the first line keeps the opening fence, the
  last keeps the closing fence).
- `chunk_text` adds a fence when a chunk starts or ends inside a split code block, so every
  chunk's code is still a proper block. The added fences count toward the 512.
- Each chunk has a new `tokens` field. `words` is still counted on the book slice, so the
  "every word kept" check works.
- The word-based version is in git (commit `4bb5f41`).

| Book | Chunks (before) | Median tokens | Largest | Median words (before) | Under 100 words | Over a page break | With added fences |
|---|---|---|---|---|---|---|---|
| Chollet | 665 (698) | 478 | 512 | 284 (279) | 4 | 514 (77%) | 2 |
| Huyen | 458 (587) | 475 | 512 | 351 (276) | 0 | 389 (85%) | 0 |
| Géron | 859 (956) | 469 | 512 | 293 (270) | 14 | 670 (78%) | 6 |
| Dixon | 645 (747) | 471 | 512 | 308 (271) | 1 | 455 (71%) | 0 |

- **2,627 chunks, none over 512 tokens** (`check_chunks.py` and `count_chunk_tokens.py` agree).
  The review's trial got 2,628, so mine is almost the same.
- **Nothing lost:** in order, only spaces between chunks, every word kept, in all four books.
  No chunk has an odd number of fences.
- **Fewer, fuller chunks:** median 469–478 tokens. Prose chunks now hold more words (Huyen 276 →
  351), while code- and math-heavy ones hold fewer.
- **Only 8 chunks got added fences** (Chollet 2, Géron 6), so only a few code blocks were too
  long on their own and had to be split at line breaks.
- **More small chunks by words** (Géron 3 → 14, smallest 37; Chollet 4, smallest 21). Not checked
  yet. Some may be code, which has few words but many tokens (a Géron sample: 170 words, 465
  tokens, mostly a `>>>` session).
- The token example shows why code is expensive: a fence is 3 tokens (`` ` `` `` ` `` `` ` ``), and
  so is `>>>` (`>` `>` `>`).

### Step 2: finding the headings (`scripts/find_headings.py`)

Bookmarks only give the page a heading is on, so I look for each one in the joined text.
- **Which bookmarks:** chapters at `chapter_level` from `books.toml`, and sections one level
  below their chapter. Level 3 and deeper are left out. "Part …" dividers and bookmarks outside
  the content pages are skipped. An appendix counts as a chapter even when it sits at a higher
  level (Géron's appendices are level 1, its chapters level 2), so Appendix A's
  "Chapter 1: …" bookmarks become its sections.
- **Titles are compared "squashed":** lowercase, only letters and digits. So tabs, line breaks,
  dashes and quotes don't matter.
- **A chapter starts on a new page,** so its position is its page's start. The script only checks
  that its name (without "Chapter 1." or "1 ") is near the top of the page.
- **A section is searched on its bookmark page,** after the heading found before it, best match
  first: the whole paragraph, a heading wrapped over two paragraphs, or the start of a paragraph.
  A title somewhere inside a paragraph doesn't count, because that's usually a sentence that
  only mentions it.

| Book | Chapters | Sections | Whole paragraph | Two paragraphs | Not found |
|---|---|---|---|---|---|
| Chollet | 20 | 90 | 90 | 0 | 0 |
| Huyen | 11 | 43 | 43 | 0 | 0 |
| Géron | 26 | 185 | 177 | 8 | 0 |
| Dixon | 12 | 117 | 117 | 0 | 0 |

- **Every chapter and section was found: 69 chapters and 435 sections.** Every chapter was at the
  top of its page.
- **8 Géron section headings are split over two paragraphs** because the long title wrapped
  onto a second line (`'An Encoder–Decoder Network for Neural Machine'` + `'Translation'`).
  Step 3 must not cut a chunk between those two.
- **No heading is glued to the text after it**, so a heading is always its own paragraph (or two).
- Géron has 26 chapters: 19 chapters and 7 appendices (A–G).
- 504 headings in all, far fewer than the review's 1,248, because I only use chapters and
  sections (no level 3).
- **Fixed later (step 3):** "found" didn't always mean found in the right place. Huyen chapter
  10's printed title wraps, and its first line is "AI Engineering Architecture", the same as the
  chapter's first section. The section got matched to the chapter's own title line, which would
  have made a chunk of just `'CHAPTER 10'`. Now `find_chapter` also finds where the printed title
  ends (within its first 4 paragraphs), and sections are searched only after it. The counts
  stayed the same.

### Step 3: chapter and section on every chunk (`headings.py`, `chunker.py`)

- The heading code moved from the script into `src/ml_assistant_rag/headings.py`, because the
  chunker, `processed_books` and the checks all need it. `chunk_headings` gives the chunker a
  list of `(position, kind, title)`. `find_headings.py` now just prints its results.
- **A heading always starts a new chunk** (`chunk_book` closes the current chunk when a piece
  starts at a heading). So the heading stays with the text after it, and no chunk runs from one
  section into the next. A two-paragraph heading stays together, because only its first line
  counts as the heading's start.
- **Every chunk has `chapter` and `section`** (`heading_at`: the last chapter before the chunk's
  start, and the last section after that chapter). Chunks in a chapter's intro, before its first
  section, have `section: None`. Titles are the cleaned bookmark titles, so they look different
  per book (`'13 Timeseries forecasting'`, `'Chapter 7. Finetuning'`).

| Book | Chunks (step 1) | Median tokens | Under 100 words (step 1) | Under 20 words | Headings | Chapter intros (no section) |
|---|---|---|---|---|---|---|
| Chollet | 707 (665) | 472 | 27 (4) | 2 | 110 | 25 |
| Huyen | 477 (458) | 475 | 8 (0) | 0 | 54 | 16 |
| Géron | 946 (859) | 453 | 62 (14) | 10 | 211 | 35 |
| Dixon | 698 (645) | 459 | 32 (1) | 1 | 129 | 12 |

- **2,828 chunks** (201 more than step 1). Every heading starts a chunk, no heading is inside a
  chunk, and every chunk has a chapter. Still none over 512 tokens, and nothing lost.
- **The cost is small chunks:** 129 under 100 words (was 19), 13 under 20 words. When a section
  ends, its last chunk is whatever was left over.
- **What the tiny ones are:**
  - Real tiny sections: Géron Appendix A answers that only say "see the Jupyter notebooks"
    (`'Chapter 3: Classification'`), and the start of Appendices A and G.
  - Leftovers at the end of a section: the previous chunk was full, so the last bit got a chunk
    of its own. A lone footnote (Géron `'9 If you’re interested in this topic, check out
    federated learning.'`), a short code block (Géron `joblib.dump(...)`), Chollet's
    `'¡ You can follow François (@fchollet) and Matt…'`.
  - Dixon's one-line `'Reference'` section.
- **Reference lists now have their own section name.** A Dixon sample is a chunk of references
  with `section: 'References'`. That makes skipping them easy later, as planned in
  `data_notes.md`.
- Dixon's first chunk is now pages 3–3 (was 3–4), because chapter 1's first section starts a
  new chunk.

### Step 4: listing titles (`scripts/check_listing_titles.py`)

First a look at the titles. A listing title is a paragraph that starts with `Listing` or
`Example` and a number (`Listing 2.1`, `Example 1-1`), and it only counts when the next
paragraph is code.

| Book | Listing titles | Followed by code | Followed by something else | Cut off from their code (step 3 chunks) | Title + code over 512 |
|---|---|---|---|---|---|
| Chollet | 298 | 297 | 1 | **43** | 0 |
| Huyen | 0 | 0 | 0 | 0 | 0 |
| Géron | 1 | 1 | 0 | 0 | 0 |
| Dixon | 48 | 0 | 48 | 0 | 0 |

- **This is a Chollet problem.** 297 listings, and 43 of them (14%) have their title at the end
  of one chunk and their code at the start of the next (e.g. `'Listing 2.4  Preparing the image
  data'`). The review found 21 with the 300-word chunks; fuller chunks made it worse.
- Huyen doesn't number its code. Géron has a single `Example 1-1.` (O'Reilly style).
- **The "followed by code" rule is needed.** Chollet's one exception is a sentence
  (`'Listing 13.10 shows a fully connected model…'`), and Dixon's 48 are math examples
  (`'Example 1.1\nModel Selection'`), not code.
- **No title + code is over 512 tokens**, so gluing them never makes a piece too big.
- Some titles have two spaces (`'Listing  3.1'`), which `\s+` handles.

**The rule (`glue_listing_titles` in `chunker.py`):** before packing, a listing title and the
whole code block right after it become one piece, so the packer can't put a chunk break between
them. Only a whole block counts (starts and ends with a fence), and only if the two fit in 512
tokens. The glued piece is marked not "in code", because it already holds a complete block and
`chunk_text` must not add a fence in front of the title. `LISTING_TITLE` now lives in
`chunker.py`, and `check_listing_titles.py` imports it.

Result after rebuilding:
- **0 titles cut off from their code** in every book (Chollet was 43).
- Chollet 707 → **714 chunks** (median tokens 472 → 467): a glued title + code sometimes doesn't
  fit at the end of a chunk anymore, so it moves to the next one. Huyen, Géron and Dixon didn't
  change (477 / 946 / 698).
- **2,835 chunks in all.** Everything else still holds: none over 512 tokens, nothing lost, 0 odd
  fences, every heading starts a chunk, every chunk has a chapter.
- Saved and read back exactly the same.

## Version 2 summary

| Book | Version 1 (300 words) | Version 2 | Median tokens | Over 512 |
|---|---|---|---|---|
| Chollet | 698 | 714 | 467 | 0 (was 190) |
| Huyen | 587 | 477 | 475 | 0 (was 8) |
| Géron | 956 | 946 | 453 | 0 (was 147) |
| Dixon | 747 | 698 | 459 | 0 (was 59) |
| **Total** | **2,988** | **2,835** | | **0 (was 404)** |

Every chunk fits bge-small, starts a new chunk at each chapter and section, carries its chapter
and section, and keeps listing titles with their code.

## Still to do

- [x] Decide the chunking method for version 1 (paragraph packing, ~300 words)
- [x] Look at the paragraphs of the joined text: how many are over 300 words now? (0 / 0 / 3 / 0, all Géron prose)
- [x] Chunk by paragraph packing, with the page of each chunk (2,988 chunks, nothing lost, none over 300)
- [x] Save the chunks to `data/processed/` (`.chunks.jsonl` per book, with `id` and `book`; read back the same)
- [x] Give every chunk its chapter and section title (step 3)
- [x] Version 2, step 1: pack by 512 bge tokens (split long prose at sentences, long code at lines with fences on both parts) (2,627 chunks, none over 512, nothing lost)
- [x] Version 2, step 2: find where each bookmarked chapter and section heading sits in the joined text (69 chapters, 435 sections, all found; 8 Géron headings over two paragraphs)
- [x] Version 2, step 3: chapter and section on every chunk, and a heading never ends a chunk (2,828 chunks, every heading starts one)
- [ ] Decide what to do with leftovers at the end of a section (13 chunks under 20 words): keep, or merge back into the chunk before even if it goes a bit over?
- [ ] Skip reference lists and exercises by section title (`References`, `Exercises`), as planned in `data_notes.md`
- [ ] Maybe make chapter titles look the same in every book (`'Chapter 7. Finetuning'` vs `'13 Timeseries forecasting'`)
- [x] Version 2, step 4: keep listing titles with their code (0 cut off, was 43 in Chollet; 2,835 chunks)
- [ ] Maybe: keep an intro sentence ending in ":" with the code block after it (the review found 94 such boundaries in version 1)
- [x] Decide on overlap for version 1 (none for now)
- [ ] After the baseline eval, revisit the [GPT ASTRA review](#chunk-quality-review-2026-12-15) and compare token-based packing with version 1
- [ ] Later: compare with other chunking methods in evals (fixed size baseline, section titles, small-to-big, contextual, semantic)
- [ ] Later: try paragraph overlap (the last paragraph of the chunk before, if 50 words or less) and compare in evals
