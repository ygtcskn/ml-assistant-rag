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

**The title and author saved inside each PDF (metadata):**

| Book | Title | Author |
|---|---|---|
| Chollet | `Deep Learning with Python, Third Edition` | `Francois Chollet; Matthew Watson` |
| Dixon | `''` (empty) | `''` (empty) |
| Géron | `Hands-on Machine Learning with Scikit-Learn, Keras, and TensorFlow` | `Aurélien Géron` |
| Huyen | `AI Engineering` | `Chip Huyen;` |

Only Géron's is fully clean. Chollet's is fine but writes "Francois" without the "ç"
and separates the authors with `;`. Huyen's has a stray `;`. Dixon's is completely
empty. So I can't rely on metadata. The settings file will hold the titles and
authors instead.

**Title pages (index 2):**
- Dixon: `Matthew F. Dixon • Igor Halperin • Paul Bilokon`, `Machine Learning in Finance`,
  `From Theory to Practice`. Index 1 is a half-title page with only the title.
- Géron: `Hands-On Machine Learning with Scikit-Learn, Keras, and TensorFlow`, `SECOND EDITION`.
  The title page writes "Hands-**On**", the metadata "Hands-**on**". I'll use the title page.
- Chollet and Huyen: index 2 is a page of praise quotes from other people. More front
  matter that must not end up in the RAG.

**Text can be duplicated.** On Géron's title page, the list of publisher cities
(`Boston`, `Farnham`, `Sebastopol`, `Tokyo`, `Beijing`) comes out twice in a row.
So the extracted text can contain the same words twice, even though the page
shows them once.

**Total size:** about 2,600 pages, roughly 840,000 words, so around 1.1 million tokens.
With 300-word chunks that overlap by 50 words, that's about 3,400 chunks. That's
small enough to embed on my laptop in a few minutes.

Content start and end pages for every book are in the "Bookmarks" section below.

## Huyen – AI Engineering

The PDF has a title and author saved inside it, but the author comes out as
`Chip Huyen;` with a random semicolon. So I won't trust PDF metadata. The file
names are cleaner.

Page numbers: printed page = index − 23. For example, index 40 is printed page 17.
Chapter 1 starts at index 24, and index 23 is a blank page right before it.
Everything before that is cover, copyright, contents and preface.

On average a page has about 324 words, and the fullest page has 501.

13 pages have fewer than 50 words: 0, 4, 11, 23, 109, 181, 233, 454, 505, 517,
519, 532, 534. The bookmarks explain most of them:
- 0, 4, 11, 23: front matter (23 is the blank page before chapter 1).
- 181, 233, 505, 517, 519: right before a new chapter or at the end of the epilogue,
  so probably blank pages (chapters start on a right-hand page).
- 532, 534: Index and back pages.
- 109 (in "Preference Finetuning") and 454 (in "Model Optimization") are in the middle
  of sections, so they're probably full-page figures. I still want to open them to check.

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

**The PDFs know their own printed page numbers.** PDFs can store a *page label*
for every page: the number printed on it. `page.get_label()` reads it. At index 82
the labels are Chollet `'59'`, Dixon `'60'`, Géron `'53'`, Huyen `'59'`, exactly the
numbers in each page's header or footer. So I don't need the offsets above: the code
can ask every page for its label. That's also safer than an offset, which would go
wrong if a book had extra pages inserted somewhere. (Checked on index 82 only so far.)

Labels aren't always numbers. At index 1 they are Chollet `'ii'`, Dixon `'i'`, Géron
`'BackCover'` and Huyen `'Back_Cover'`. Front matter uses Roman numerals or names,
and the two O'Reilly books don't even spell "back cover" the same way. That's fine,
since I only use the content pages, where the labels are normal numbers.

**Good news: code keeps its indentation.** Géron's code listings come out with their
spaces intact, and inline comments survive too.

**Géron's page 82 has 458 words**, which is over the ~390-word limit of the
embedding model. A real example of why I need smaller chunks than a page.

## Bookmarks

Most PDFs have bookmarks (the clickable table of contents in the viewer's sidebar).
`scripts/show_bookmarks.py` prints them with `doc.get_toc()`. Each bookmark has a
level, a title and a page. Bookmark pages count from 1, so index = page − 1.

Check: Huyen's chapter 1 bookmark points to index 24, the same page I found by hand.
So the bookmarks can be trusted.

**Content range for each book** (index, both ends included):

| Book | Start | End | What's in it |
|---|---|---|---|
| Chollet | 24 (Ch. 1) | 631 | Chapters 1–20. The book's index starts at 632. |
| Dixon | 25 (Ch. 1) | 558 | Parts I–III. Index 24 is just the "Part I" divider. Index starts at 559. |
| Géron | 30 (Ch. 1) | 829 | Parts I–II and Appendices A–G. 28–29 is the "Part I" divider. Index starts at 830. |
| Huyen | 24 (Ch. 1) | 519 | Chapters 1–10 and the Epilogue. Index starts at 520. |

Checked for Géron with `inspect_page`: index 829 (label `'800'`) is a blank page,
and index 830 (label `'801'`) starts with `Index` and an alphabetical list
(`1cycle scheduling, 361`, `accuracy`, `defined, 89`…). So the Index starts on a new
page and nothing of it leaks into 829. The real text of Appendix G ends at 828; the
blank page 829 is harmless. The Index page is also a good example of why I skip it:
`importance of data over, 24` would match a question about data, but explains nothing.

That's about 2,440 content pages out of 2,600. The "Part II/III" divider pages sit
inside the ranges (Géron 306–307, Dixon 210 and 297), but they have almost no text,
so they don't matter.

Chollet's chapter 1 at index 24 also confirms its offset: printed page = index − 23.

**"Chapter" is at a different bookmark level in each book:**

| Book | Chapters | Sections | Section titles look like |
|---|---|---|---|
| Chollet | level 1 | level 2 (and 3) | numbered: `2.4	The engine of…` |
| Huyen | level 1 | level 2 (and 3) | no numbers: `Modeling` |
| Géron | level 2, under Parts | level 3 | `Gradient Descent` |
| Dixon | level 2, under Parts | level 3 | `5 Stochastic Gradient Descent (SGD)` |

So the code can't assume "level 1 = chapter". Each book needs to say which level
holds its chapters.

**Dixon's section numbers start again in every chapter.** "1 Introduction" shows up
12 times. A section title only makes sense together with its chapter title, so a
chunk should always carry both.

**Messy titles:** Chollet puts a tab between the number and the name
(`1.1\tArtificial intelligence…`). Huyen has trailing spaces (`Inference Optimization `,
`Step 2. Create an Evaluation Guideline `), and one section has the same name as its
chapter (Chapter 9 "Inference Optimization" has a section "Inference Optimization").
Dixon has leftover LaTeX quotes: ``` A ``Grand Unification'' ```. Titles need a
little cleaning before I use them.

**Every Dixon chapter ends with Summary → Exercises → Appendix → References.**
The References pages are lists of papers, like a book's index: lots of keywords,
no explanations. I'll skip them.

But bookmarks only know pages, not where on a page something starts. In chapter 7,
the Appendix and References both start on index 257. Skipping that page loses the end
of the Appendix, keeping it lets some references in. For now a few lines either way is
fine. Later I could look for the word "References" in the text and cut exactly there.

**Exercises are a trap.** Dixon and Géron end every chapter with Exercises (Dixon's
chapter 9 has 7 pages of them). They're questions without answers, and they're worded
just like the questions a user would ask. So an exercise like "Explain the bias–variance
tradeoff…" could beat the real explanation in search, while answering nothing. Géron's
Appendix A (exercise solutions, 748–783) has the opposite problem: answers without
their questions ("3. Yes, because…").

**Better than typing page ranges by hand:** skip sections by their bookmark title
("References", "Exercises", …). A section ends where the next bookmark starts, so the
code can find the pages itself, and it works for new books too.

**Useful for my test questions later:** both Chollet (16.4.3 "Retrieval Augmented
Generation (RAG)", index 524) and Huyen (the "RAG" section, 276–297) cover RAG.
A question like "how do Chollet and Huyen describe RAG?" would test retrieval across books.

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
it doesn't come back cleanly. In Dixon (and Chollet: `overﬁts`, `ﬁt`) it's the
opposite: "defined" comes out as `deﬁned`, where `ﬁ` is one special character. It looks right, but a search for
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

**Text inside figures comes out as word salad.** Chollet's index 1 is a page of
diagrams. The labels inside the diagrams are real text, so `get_text()` returns
them, but as loose fragments in no useful order: `Answers`, `Rules`, `Data`,
`Classical`, `programming`, `Rules`… Only the captions at the bottom read normally.
That page is front matter, so it's skipped anyway, but figures inside chapters will
do the same thing.

## What I'll do about it

- Only read the real content pages of each book (start and end index per book, see
  the Bookmarks section).
- Skip References sections, using their bookmark titles. Exercises and Géron's
  Appendix A: I'm leaning towards skipping them in version 1 and testing them later,
  but I haven't decided yet.
- Keep the per-book facts (file, start, end, page offset, publisher, chapter level)
  in one settings file, so adding a book doesn't mean changing code.
- Give every chunk its chapter and section title (cleaned up), for better citations
  and better search.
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
- [x] Find the start and end page of every book (from the PDF bookmarks)
- [x] Check whether Dixon has References sections (yes, every chapter)
- [ ] Decide: skip Exercises and Géron's Appendix A in version 1?
- [x] Re-run `inspect_book` on the new Dixon file
- [ ] Check the page labels on a few more pages (only index 82 so far)
- [ ] Huyen: open pages 109 and 454 (probably full-page figures)
- [x] Check that Géron's Index starts on a new page (it does, at 830)
- [x] Write the settings file with the facts for each book (`config/books.toml`)
- [x] Read `config/books.toml` with Python to check it (`config.py` reads all four books)
