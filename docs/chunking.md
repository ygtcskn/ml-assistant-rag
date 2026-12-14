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

## Still to do

- [x] Decide the chunking method for version 1 (paragraph packing, ~300 words)
- [ ] Look at the paragraphs of the joined text: how many are over 300 words now?
- [ ] Chunk by paragraph packing, with the page of each chunk
- [ ] Give every chunk its chapter and section title
- [ ] Later: compare with other chunking methods in evals (fixed size baseline, section titles, small-to-big, contextual, semantic)
