# Data notes

Notes on what the text looks like when I pull it out of the PDFs with PyMuPDF,
and what I need to fix before building the RAG.

A quick note on page numbers, because there are three of them:
- **index** = the page number in code, starting at 0
- **viewer page** = the page number in my PDF viewer (index + 1)
- **printed page** = the number printed on the page itself

## Books

| Book | Pages | Avg words/page | Most words on a page | Nearly empty pages |
|---|---|---|---|---|
| Huyen – AI Engineering | 535 | 324 | 501 | 13 (2%) |
| Chollet – Deep Learning with Python 3e | 650 | 307 | 605 | 4 (1%) |
| Dixon – Machine Learning in Finance | 565 | 361 | 589 | 7 (1%) |
| Géron – Hands-On Machine Learning 2e | 851 | 313 | 633 | 24 (3%) |

All four books have real text in them. None of them is scanned.

**Chollet isn't scanned.** I thought it might be, because the file is 178 MB while
the others are 6–58 MB. But its pages have about as many words as the other books,
and almost none are empty. The big size is probably just high-quality images.

**My first Dixon PDF was incomplete.** It only had 300 pages. Its table of contents
listed all three parts of the book, but the pages for a lot of it just weren't there.
I replaced it with a full copy (565 pages, and the Index at the end is there now).
Lesson: check that a downloaded book is actually complete before using it.

**Dixon's PDF has no title or author saved inside it at all.** Another reason to
rely on the file names.

**Total size:** about 2,600 pages, roughly 840,000 words, so around 1.1 million tokens.
With 300-word chunks that overlap by 50 words, that's about 3,400 chunks. That's
small enough to embed on my laptop in a few minutes.

Content start and end pages: only known for Huyen so far (starts at index 24).

## Huyen – AI Engineering

The PDF has a title and author saved inside it, but the author comes out as
`Chip Huyen;` with a random semicolon. So I won't trust PDF metadata. The file
names are cleaner.

Page numbers: printed page = index − 23. For example, index 40 is printed page 17.
Chapter 1 starts at index 24, and index 23 is a blank page right before it.
Everything before that is cover, copyright, contents and preface.

On average a page has about 324 words, and the fullest page has 501.

13 pages have fewer than 50 words: 0, 4, 11, 23, 109, 181, 233, 454, 505, 517,
519, 532, 534. The first few are front matter, the ones at the end are probably
back matter. I still need to look at 109, 181, 233 and 454.

## A normal page from each book (index 82)

I printed index 82 from every book to see what normal content pages look like.

**Each publisher puts the page number and title in a different place:**

| Publisher | Books | What it looks like |
|---|---|---|
| O'Reilly | Géron, Huyen | At the bottom: `Get the Data \| 53` |
| Manning | Chollet | At the top: `59`, then the section name (`Summary`) |
| Springer | Dixon | At the top, on three lines: `60`, `2`, `Probabilistic Modeling` (page, chapter number, chapter title) |

So one rule won't clean all four books. I'll need a rule per publisher. At least
the O'Reilly rule works for two books.

**Page offsets at index 82:**
- Huyen: printed 59, so index − 23 still holds. The formula works all the way from chapter 1.
- Chollet: printed 59, so index − 23 here too.
- Dixon: printed 60, so index − 22.
- Géron: printed 53, so index − 29.

(I've only checked these on one page each, apart from Huyen.)

**Good news: code keeps its indentation.** Géron's code listings come out with their
spaces intact, and inline comments survive too.

**Géron's page 82 has 458 words**, which is over the ~390-word limit of the
embedding model. A real example of why I need smaller chunks than a page.

## Problems I found in the extracted text

**Tables fall apart.** On index 40 there's a table of jobs and how exposed they
are to AI. The text comes out column by column: first all the job names, then
all the numbers. You can't tell which number goes with which job anymore. The
caption also ends up in the middle of the numbers.

**Footers get mixed in.** Every page ends with something like
`Foundation Model Use Cases | 17`. That's noise in the text, but it also gives
me the printed page number.

**Words are split across lines.** For example `expo‐` / `sure`. In Huyen the hyphen
is a special character (`‐`), not the normal `-`, so a simple find-and-replace
for `-` won't catch it. Dixon uses the normal `-` (`distribu-` / `tion`). So I need to
handle both. I should only join words when the hyphen is at the end of a line,
because real hyphenated words like `well-conducted` (Géron) have to stay as they are.

**Some letter pairs break apart or turn into special characters.** In Huyen, "offers"
came out as `of fers`. In the PDF, "ff" is stored as a single combined character, and
it doesn't come back cleanly. In Dixon it's the opposite: "defined" comes out as
`deﬁned`, where `ﬁ` is one special character. It looks right, but a search for
"defined" won't find it. There's a standard fix for that kind of character called
Unicode normalization (NFKC), which turns them back into normal letters.

**Footnotes show up at the start of the page.** In both O'Reilly books (Géron and Huyen),
the footnote from the bottom of the page comes out first, before the main text:
`15 The location information is actually quite coarse…`. The footnote number is
also glued to the word it belongs to: `like so:15`, `next.6`. So the reading order
gets mixed up.

**Pages start and end in the middle of a sentence.** Chollet's page 82 starts with
`move is defined by the learning rate)…`, and Géron's ends with `a skewed test set`.
If I split the book page by page, those sentences get cut in half.

**Math falls apart (Dixon).** Summation signs disappear, fractions get split over
two lines (`7` / `27` was 7/27, `1` / `2` was ½), and spaces go missing (`−∞and +∞`).
Neither search nor the model can really make sense of formulas like this. Dixon is
very math-heavy, so answers about its formulas will be weak.

**Odd bullet characters.** Chollet's bullet points come out as `¡`, because the book
uses a special symbol font for them. Sub-bullets come out as `–` plus a tab.

**Every line ends with a line break.** Sentences get cut in half, and it's hard
to see where paragraphs start and end.

**Small whitespace mess.** Tabs, extra spaces, bullet points.

**The cover pages look like real content.** The back cover text mentions "RAG",
"finetuning" and so on, so it could show up as a search result without actually
explaining anything. It also has quotes from other people praising the book, and
the RAG might present those as if the author said them. The index at the end
of the book will probably have the same problem: lots of keywords, no explanations.

**Counting words doesn't find junk pages.** The back cover has 355 words, which is
more than a normal page with a table on it. So I can't just skip short pages.

**Images are missing.** `get_text()` only reads text, so anything that's only in a
figure is lost. Figure captions do come through (`Figure 2-4. Seq2seq architecture
versus transformer…`), so at least there's a hint of what the figure showed.

## What I'll do about it

- Only read the real content pages of each book (start and end index per book).
- Show printed page numbers in citations, since that's what a reader would look up.
- Clean the text before splitting it: Unicode normalization, join words broken at
  line ends (both `-` and `‐`), put lines back into paragraphs, tidy up spaces and
  odd bullets, remove headers/footers (one rule per publisher), handle footnotes.
- Don't split page by page. Join all of a book's pages into one long text, but keep
  track of where each page starts, so every chunk still knows its page for citations.
- Use chunks of about 300 words. Roughly 1 word ≈ 1.3 tokens, and the embedding model
  I'm planning to use (bge-small) only reads 512 tokens, which is about 390 words.
  Anything longer gets cut off without a warning. Every book has pages longer than that
  (up to 633 words in Géron), so one page per chunk is out. 300 words is the safer choice.
- Tables, images and math (Dixon): I'll leave them for now and come back to them later.

## Still to do

- [x] Run the script on all four books
- [x] Check if the Chollet PDF is scanned (it isn't)
- [x] Replace the incomplete Dixon PDF
- [x] Look at a page with code on it and see if the indentation survives (it does)
- [ ] Find the start and end page of every book (try the PDF bookmarks)
- [ ] Check the page offsets of Chollet, Dixon and Géron on a few more pages
- [ ] Huyen: look at pages 109, 181, 233 and 454
