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

## Still to do

- [x] Decide the chunking method for version 1 (paragraph packing, ~300 words)
- [x] Look at the paragraphs of the joined text: how many are over 300 words now? (0 / 0 / 3 / 0, all Géron prose)
- [x] Chunk by paragraph packing, with the page of each chunk (2,988 chunks, nothing lost, none over 300)
- [ ] Look at the 8 chunks under 100 words (Géron 3, Dixon 5)
- [x] Save the chunks to `data/processed/` (`.chunks.jsonl` per book, with `id` and `book`; read back the same)
- [ ] Give every chunk its chapter and section title
- [x] Decide on overlap for version 1 (none for now)
- [ ] Later: compare with other chunking methods in evals (fixed size baseline, section titles, small-to-big, contextual, semantic)
- [ ] Later: try paragraph overlap (the last paragraph of the chunk before, if 50 words or less) and compare in evals
