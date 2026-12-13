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
wrong if a book had extra pages inserted somewhere. (Checked on index 82, and on the
first and last content page of every book. Dixon really does have such a jump, see
"Reading the content pages".)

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

## Reading the content pages (`pdf_reader.py`)

`read_pages(book)` reads only a book's content pages (`start_index` to `end_index`
from `books.toml`, both included). It returns a list of pages, each with its index,
its label and the raw text. First run:

| Book | Pages read | First label | Last label |
|---|---|---|---|
| Chollet | 608 | `'1'` | `'608'` |
| Huyen | 496 | `'1'` | `'496'` |
| Géron | 800 | `'1'` | `'800'` |
| Dixon | 534 | `'3'` | `'541'` |

The page counts are exactly end − start + 1, so the ranges are read correctly.

Chollet, Huyen and Géron start at page 1, and the last label equals the number of
pages. `scripts/check_labels.py` confirms it: it compares every content page's label
with the one before, and in these three books every label is exactly one higher than
the last. No gaps, and no labels that aren't numbers.

**Dixon's chapter 1 starts on printed page 3**, not 1. And its numbers don't add up:
from 3 to 541 there are 539 page numbers, but I read only 534 pages. So **5 printed page
numbers are missing somewhere.** The offset is index − 22 at the start (index 25, label
`'3'`) and at index 82, but index − 17 at the end (index 558, label `'541'`). So the skip
is somewhere after index 82. Either way, this is exactly where a fixed offset would
have given wrong page numbers in citations.

`scripts/check_labels.py` found where. There are 5 jumps, and each one skips exactly
one number:

| Index | Label | Comes after | Missing |
|---|---|---|---|
| 132 | `'111'` | 109 | 110 |
| 211 | `'191'` | 189 | 190 |
| 298 | `'279'` | 277 | 278 |
| 365 | `'347'` | 345 | 346 |
| 536 | `'519'` | 517 | 518 |

5 jumps × 1 page = the 5 missing numbers. Two of the jumps come right after the
"Part II" and "Part III" divider pages (index 210 and 297). The missing numbers are all
even, and the page after each jump is odd. My guess: these are blank left-hand pages
(a new part or chapter starts on a right-hand page) that were left out of the PDF.
Not checked yet. If that's right, no text is lost, and the labels still give the right
printed page for every page I have.

Checking the first jump: index 131 (label `'109'`) is the last page of a chapter's
References list. It starts with the header `References` / `109` and ends with the last
reference (`Whittle, P., & Sargent, T. J. (1983)…`). So the page before the jump really
is a chapter end. Index 132 (label `'111'`) starts with `Chapter 4` / `Feedforward Neural
Networks`. So the first jump is exactly the gap between two chapters: chapter 3 ends on
109, chapter 4 starts on 111, and page 110 (the blank back of 109) just isn't in the PDF.
Nothing lost. I've only checked this first jump. Two of the others come right after the
Part dividers, which fits the same pattern. The last two (index 365 and 536) I haven't
looked at.

That header is different from the one at index 82 (`60` / `2` / `Probabilistic Modeling`:
page, chapter number, chapter title). Here it's the section name and then the page
number. So Dixon has more than one header layout, and the cleaning rule for Springer
has to handle both.

**Chapter opening pages have a third layout (Dixon).** Index 132 has no header at the top,
just `Chapter 4` and the title. At the bottom there's a block that isn't part of the text:
`© Springer Nature Switzerland AG 2020`, `M. F. Dixon et al., Machine Learning in Finance,`,
a `https://doi.org/…` link, and then the page number `111`. That has to go too. Also,
section headings come out on two lines: `1` and then `Introduction`.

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

But that rule isn't enough. Dixon's index 131 has `high-` / `dimensional` at a line
end: a real hyphenated word ("high-dimensional") that happens to be broken there. Joining
it would give `highdimensional`. On the same page, `regulariza-` / `tion` is a normal
broken word that should be joined. Both use the normal `-`, so the hyphen alone can't
tell them apart. Not solved yet.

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

## Unicode normalization (NFKC)

`text_cleaner.py` has `normalize_unicode(text)`, which applies NFKC. Before using it,
I counted which characters it would change on the content pages of each book
(top 10 per book):

- **Chollet:** `' '` (an extra-wide space) → space 817×, `…` → `...` 34×,
  `ﬁ` 20×, `º` → `o` 2×, `ﬂ` 2×, `ﬀ` 1×
- **Huyen:** `…` → `...` 59×, fractions like `⅞` → `7⁄8`, `½` → `1⁄2` (5× in total)
- **Géron:** `ℓ` → `l` 50×, `ϕ` → `φ` 49×, `'\xa0'` (non-breaking space) → space 27×,
  `…` 17×, `ℒ` → `L` 11×, `ϵ` → `ε` 8×, `½` 5×, `˙` → space + dot accent 3×,
  `²` → `2` 2×, `³` → `3` 1×
- **Dixon:** `ﬁ` → `fi` 2,194×, `˜` → space + tilde accent 236×, `ϵ` → `ε` 190×,
  `ℓ` → `l` 175×, `¯` → space + bar accent 158×, `ﬂ` → `fl` 122×, `ϖ` → `π` 3×, `ϒ` → `Υ` 3×

Géron printed exactly 10 lines, so it may have more characters that I didn't see.
The other three printed fewer than 10, so their lists are complete.

**Good changes (most of them):** the ligatures (`ﬁ`, `ﬂ`, `ﬀ`), the odd spaces, `…`,
and Greek letter variants (`ϵ` → `ε`, `ϕ` → `φ`), which makes search match whichever
version someone types.

**Changes that lose a bit of meaning, all in math:**
- `²` → `2` and `³` → `3`: "x²" becomes "x2". Only 3 times (Géron).
- `ℓ` → `l`, `ℒ` → `L`: the fancy math letters become plain letters. Still readable.
- `ϖ` → `π`: in math these can be two different symbols. Only 3 times (Dixon).
- `˜`, `¯`, `˙`: these are accents from formulas (like x̃, x̄) that already came out
  separated from their letter. NFKC turns each into a space plus an invisible accent
  mark. That doesn't make the math worse than it already is, but it adds odd characters.
- `º` → `o` (Chollet, 2×): not checked what it was used for.

**What NFKC does not fix:** Huyen has no ligature characters at all, so the `of fers`
problem (a space inside a word) needs a different fix. Chollet's `¡` bullets aren't on
the list either.

**Decision: I'm keeping NFKC as it is for now.** It fixes thousands of characters, and
what it breaks is a handful of math symbols in formulas that were already broken. If math
answers turn out bad later, I can come back to this.

## Words broken at line ends

`scripts/check_hyphens.py` finds every line (after NFKC) that ends with a hyphen and
counts the word pairs on both sides of the break. It looks for three hyphens: the normal
`-`, the special `‐` (U+2010) and the invisible soft hyphen `\xad` (U+00AD).

| Book | Line-end hyphens | `\xad` (soft) | `‐` (special) | `-` (normal) |
|---|---|---|---|---|
| Chollet | 1,470 | 1,412 | 0 | 58 |
| Huyen | 1,701 | 0 | 1,547 | 154 |
| Géron | 2,164 | 0 | 2,046 | 118 |
| Dixon | 443 | 0 | 0 | 443 |

**Each publisher marks "broken by the layout" differently:** Chollet (Manning) with the
invisible soft hyphen, Huyen and Géron (O'Reilly) with `‐`, and Dixon (Springer) with the
normal `-`, the same one it uses for real hyphenated words.

**The two O'Reilly books (Huyen, Géron) break words with the special `‐`.** All their top
15 pairs use it, and all are broken words that should be joined: `exam‐ | ple,`,
`train‐ | ing`, `How‐ | ever,`, `algo‐ | rithm`.

**Their normal `-` at line ends are real hyphens.** I changed the script to print the
pairs for each hyphen kind separately. The top 15 `-` pairs are all real hyphenated words:
- Huyen: `domain- | specific`, `AI- | generated`, `pre- | training`, `on- | device`, `self- | hosted`
- Géron: `mini- | batch`, `K- | Means`, `trade- | off`, `fine- | tune`, `Scikit- | Learn`
- Chollet too: `real- | world`, `test- | time`, `three- | layer` (plus two lone dashes, `- | The`)

So for Chollet, Huyen and Géron the rule is simple: at `\xad` or `‐`, remove the hyphen
and join the halves. At `-`, keep the hyphen and also join the halves, just without
removing anything (`real-` + `world` → `real-world`, no space). Only checked on the top 15
per book, but not a single exception there.

**Chollet breaks words with an invisible soft hyphen (`\xad`).** My first run only looked
for `-` and `‐` and found just 58, almost all real hyphenated words
(`sequence-to- | sequence`, `real- | world`, `three- | layer`). So I first thought Chollet
hardly breaks words. Then I saw `rep-` / `resent the visual world` in the PDF viewer
(printed page 267). In the text, the hyphen there is `\xad`, a soft hyphen: the viewer
draws it as `-`, but it's a different, invisible character, and NFKC doesn't change it.
After adding it to the script, Chollet has 1,412 soft hyphens at line ends, and the top 15
are all broken words: `learn­ | ing`, `train­ | ing`, `represen­ | tations`, `mod­ | els`.
So in Chollet `\xad` means "broken by the layout" and can always be removed, and the 58
normal `-` look like real hyphens (only checked on the top pairs of the first run).

Lesson: a character that looks like a hyphen on screen can be one of several characters.
Searching for the one I expect can miss most of them.

(That screenshot also shows that Chollet's bullet is a small square `■`. In the extracted
text it comes out as `¡`.)

**Dixon mixes both, with the same `-`.** Broken words (`distribu- | tion`,
`rein- | forcement`) and real hyphenated words (`non- | linear`, `high- | dimensional`,
`long- | term`, `Q- | learning`, `cross- | entropy`). In Dixon the hyphen alone can't
tell them apart.

**But the book itself can (mostly).** Idea: a word that was only broken by the layout
probably also appears whole somewhere else in the book, and a real hyphenated word
probably also appears with its hyphen in the middle of a line. `scripts/check_dictionary.py`
counts every word in Dixon, then checks for each line-end break which form shows up
elsewhere:

| Group | Breaks | Examples |
|---|---|---|
| only the joined word → join | 221 | `distribu- \| tion`, `rein- \| forcement`, `super- \| vised` |
| only the hyphenated word → keep | 141 | `G- \| learning`, `high- \| dimensional`, `cross- \| entropy` |
| both forms | 17 | `non- \| linear`, `back- \| propagation`, `sub- \| optimal` |
| neither form | 52 | `judg- \| ment`, `tax- \| onomy` vs `stress- \| testing`, `Monte- \| Carlo` |

So 362 of 431 breaks (84%) are decided by the book alone, and the examples all look
right. The other two groups need an extra rule:
- **both:** probably use whichever form appears more often. I haven't printed the
  counts yet.
- **neither:** a mix of both kinds. One idea: if both halves are real words in the book
  (`stress` + `testing`, `Monte` + `Carlo`), keep the hyphen. If not (`judg` + `ment`,
  `covari` + `ates`), join. Not tested yet.

`neither` also has a broken web address: `asimovinstitute.org/neural- | network-zoo`.
There the hyphen is real and must stay.

**Testing the two extra rules.** I changed `check_dictionary.py` to print both counts for
`both`, and to split `neither` by "are both halves words on their own?". (I also had to
stop the dictionary from counting the second half of every broken word as a word, or
`onomy` from `tax- | onomy` would count as a real word just because of its own break.)

- **both (17): the hyphenated form always wins, by a lot.** `non-linear` 89× vs
  `nonlinear` 8×, `back-propagation` 23× vs 5×, `sub-optimal` 19× vs 1×. All 17 are real
  hyphenated words, so "use the more common form" gets every one right.
- **neither, both halves are words → keep (22):** all right (`stress-testing`,
  `Monte-Carlo`, `one-layer`, `low-rank`) except one lone `-- | where`.
- **neither, halves aren't words → join (30): mostly wrong.** Only 10 are really broken
  words (`judg-ment`, `tax-onomy`, `covari-ates`, `con-nectivity`, `conclu-sion`). The
  other 20 are real hyphens: prefixes that never stand alone (`non-Gaussian`,
  `non-Markovian`, `sub-algorithms`, `self-regularizing`, `re-balances`), names
  (`Neumann-Morgenstern`, `Wise-Banyan`), web addresses, and words with punctuation glued
  on (`“mode- | seeking”`, `directions”—hyper- | surfaces`). The curly quotes `“ ”` aren't in
  my `PUNCTUATION` list.

So the "halves" rule makes about 21 mistakes. Simply keeping the hyphen for everything
in `neither` makes about 11 (the 10 broken words plus `--`). Simpler and better.

**Possible rule for Dixon, in one line:** join if the joined word appears more often in
the book than the hyphenated word, otherwise keep the hyphen. That covers all four groups
at once: only-joined → join, only-hyphenated → keep, both → the more common one,
neither (0 vs 0) → keep. About 11 mistakes in 431 breaks (≈ 97–98% right).

(Lone dashes like `- | =` are skipped by the script, because nothing is left once the
hyphen is removed. That's why the total is 431 and not 443.)

**Lone dashes:** some lines end in a `-` that isn't part of a word: Chollet `- | The`,
Dixon `- | ,` and `- | =` (probably minus signs in formulas). The rule should only join
when there's a letter right before the hyphen.

Chollet's `hyperparameter­- | tuning` seems to have an invisible character before the
`-`, probably a soft hyphen too. Not checked yet.

### Decision: the rule for line-end hyphens

I'm using one rule for all four books:

- **`\xad` or `‐` at a line end:** always remove it and join the halves
  (`train‐` + `ing` → `training`).
- **`-` at a line end:** join if the joined word appears more often in the book than the
  hyphenated word (`distribu-` + `tion` → `distribution`). Otherwise keep the hyphen and
  still join the halves without a space (`high-` + `dimensional` → `high-dimensional`).
- **Only when there's a letter right before the hyphen.** Lone dashes and minus signs
  (`- | =`) stay as they are.

There's no setting per publisher. For Chollet, Huyen and Géron the `\xad`/`‐` do the work,
and their normal `-` are real hyphens, which the rule keeps anyway.

**Known mistakes, and why I accept them:** about 11 in Dixon's 431 breaks, which is about
0.2% of the ~5,800 line-end hyphens in all four books. They're broken words that stay
hyphenated because the book never writes them whole (`judg-ment`, `tax-onomy`,
`covari-ates`, `conclu-sion`). That's harmless: one odd word barely changes a 300-word
chunk's embedding, Claude reads `judg-ment` fine, and these words appear correctly in other
places. Getting to 100% would need an English dictionary or spell-checker, and those don't
know words like `G-learning`, `Q-function` or `Neumann-Morgenstern`, so they'd just make
different mistakes. If my evaluation questions ever show a retrieval miss caused by a
hyphen, I'll come back to this.

### The joining code (`join_broken_words` in `text_cleaner.py`)

`count_words()` builds each book's word counts, and `join_broken_words()` glues every line
that ends with a broken word onto the next line, removing or keeping the hyphen by the rule
above. It works page by page. First run, counting lines that end with a hyphen right after
a letter:

| Book | Before | After |
|---|---|---|
| Chollet | 1,425 | 0 |
| Huyen | 1,688 | 0 |
| Géron | 2,158 | 0 |
| Dixon | 431 | 1 |

The only one left is in Dixon: `γ can be identified with a continuously-`. Nothing comes
after it on its page, so maybe it's broken across two pages. Not checked yet.

But "0 after" only means no line ends with a hyphen anymore. It doesn't prove the joins are
right. Two things I haven't checked yet:
- **Do the joined words look right?** I haven't looked at any actual results.
- **Did a word broken at the bottom of a page get glued onto the footer?** In the O'Reilly
  books the footer (`Get the Data | 53`) comes after the last line of text, so a broken
  last line would be joined with it. Almost nothing is left over at page ends, so either
  the books avoid breaking words across pages, or this happened.

**Checking the joins.** I changed the test to print 5 random joined lines per book
(a joined line is one that didn't exist on the page before cleaning), plus every joined
line that contains `|`, the O'Reilly footer marker.

- **The samples read like normal text**, with whole words and real hyphens kept:
  `English-language`, `post-training`, `end-of-sequence`, `non-parametric`. Only 20 lines,
  but not one broken word in them.
- **Nothing got glued onto a footer.** Every joined line with `|` is math:
  `p(token|past tokens)`, `DKL (P | | Q)`, `p(z|X)`, `πθ(a|s)`. So in the O'Reilly books no
  word is broken across two pages, and in Chollet nothing is left over at page ends either.
  The books seem to avoid it, like good typesetting does. The only exception might be
  Dixon's `continuously-`.

  **Correction (later):** this was wrong. The O'Reilly footer's first line is the page
  number or the chapter name, not the `|`, so a word glued onto it doesn't contain `|`, and
  this check couldn't see it. After removing footers, 16 words broken across two pages
  showed up (Géron 15, Huyen 1). See "Cleaning a whole book" below.
- Joined lines (Chollet 1,313, Huyen 1,486, Géron 1,932, Dixon 428) are fewer than the
  breaks, because a line with a broken word at both ends becomes one long line.

**New things the samples showed:**
- **Huyen's math is broken too**, not just Dixon's: the cosine similarity comes out as
  `fracA · B | | A | | | | B | |`. The `frac` is left over from a fraction.
- **Dixon has control characters in its text:** `\rp` in
  `parameters updates  ̄ut,  ̄vt, \rp to the new values`. `\r` is an invisible
  "carriage return" character, probably what a math symbol turned into. Not checked yet
  how often this happens.
- Also seen again: Chollet's `¡` bullet, a Huyen footnote in the middle of the text
  (`3 The prompt here contains a typo…`), and Dixon's ` ̄ut` (an accent after NFKC).

## Headers and footers

### O'Reilly (Huyen, Géron)

`scripts/check_footers.py` looks at the last line with text on every content page and
checks whether it ends with `| <page label>` or starts with `<page label> |`.

**No page matched either pattern.** The footer isn't one line like `Get the Data | 53`,
which is how it looks on screen. In the extracted text it's spread over several lines.
The last line alternates, in both books:
- **odd pages** (labels `1`, `3`, `5`…): the last line is just the page number,
  e.g. `'3'`
- **even pages** (`2`, `4`, `6`…): the last line is the chapter name, e.g.
  `'Chapter 1: The Machine Learning Landscape'` (Géron),
  `'Chapter 1: Introduction to Building AI Applications with Foundation Models'` (Huyen)

So the footers of left and right pages are different. I've only seen the first 10 pages
of each book, and only the last line, not the full footer. Not checked yet: what the lines
before it are, and whether this holds on every page.

**What it looks like in the PDF viewer (Huyen, printed page 2):** at the bottom there's
first a footnote (`1 In this book, I use traditional ML to refer to all ML before
foundation models.`), then a line across the page, then the footer
`2 | Chapter 1: Introduction to Building AI Applications with Foundation Models`. So on
even pages the footer is page number, `|`, chapter name, with the number on the left (the
outer edge). In the text, the chapter name is the last line, so the `2` and the `|` must
come somewhere before it. Not checked yet how exactly.

**Printed page 3 is the mirror image:** a footnote (`2 For non-English languages, a single
Unicode character can sometimes be represented as multiple tokens.`), the line, and then
the footer `The Rise of AI Engineering | 3`, aligned to the right. So on odd pages it's the
**section** name, `|`, page number, with the number on the right (again the outer edge).
That fits the text, where the page number is the last line.

| Page | Footer on screen | Last line in the text |
|---|---|---|
| even (left) | `2 \| Chapter 1: Introduction to…` | the chapter name |
| odd (right) | `The Rise of AI Engineering \| 3` | the page number |

So a page can have two things at the bottom that aren't main text: a footnote and the
footer. Earlier I found that O'Reilly footnotes come out at the **start** of the page text,
even though they're printed at the bottom.

**In the extracted text** (`scripts/show_page_edges.py` prints the first and last lines
of chosen pages), Huyen index 25 and 26:

```
index 25 (label '2')                     index 26 (label '3')
first: '1 In this book, I use …'         first: '2 For non-English languages, …'
       'large-scale, readily …'                 'The statistical nature of …'
last:  'English should predict …'        last:  'nization method and vocabulary …'
       '2 '                                     'The Rise of AI Engineering '
       '| '                                     '| '
       'Chapter 1: Introduction to …'           '3'
```

- **The footer is exactly the last 3 lines:** page number, `|`, chapter name on even pages,
  and section name, `|`, page number on odd pages. Some pieces have a space at the end
  (`'2 '`, `'| '`).
- **The footnote really does come first**, before the main text, on both pages. So the
  footer lines are the very last lines of the page, with nothing after them.
- **There's no header at the top.** After the footnote, the page goes straight on with the
  main text, often in the middle of a sentence.

That gives a safe rule for O'Reilly footers: if the last 3 lines (without spaces at the
ends) are `label`, `|`, anything, or anything, `|`, `label`, remove those 3 lines. Using
the page's own label means I won't cut off a real line of text by accident. Only checked
on these 2 pages so far.

**Testing the 3-line rule on every page** (`check_footers.py`, now with a
`has_oreilly_footer(lines, label)` function):

| Book | Footer found | Not found |
|---|---|---|
| Huyen | 481 | 15 |
| Géron | 761 | 39 (I printed 15 of them) |

The pages without a match fall into three kinds:
- **Last line is just the page number, with no `|` and no title.** Huyen 24, 72, 136, 182,
  234, 276, 330, 386, 428, 472, 518; Géron 30, 64, 114, 140, 182, 204, 218, 242, 264, 308.
  Huyen 24 and Géron 30 are chapter 1's first pages, so these are probably all chapter
  opening pages, which only have the number at the bottom. Not checked against the
  bookmarks yet.
- **Empty pages:** Huyen 181, 233, 517, 519 (the blank pages I already knew from the word
  counts) and Géron 139, 217, 307, 359.
- **The "Part II" divider** (Géron 306): `'PART II'`, `'Neural Networks and Deep Learning'`,
  no page number at all.

So the rule needs one more case: if the last line is exactly the page's label, remove that
one line. Empty pages and the divider have no footer, so there's nothing to remove.

**With both cases** (`oreilly_footer_size(lines, label)` returns 3, 1 or 0, the number of
footer lines at the end of the page):

| Book | 3-line footer | 1-line footer | No footer |
|---|---|---|---|
| Huyen | 481 | 11 | 4 |
| Géron | 761 | 24 | 15 |

**Every page without a footer is either empty or the Part II divider** (Géron 306). Huyen's
4 are the blank pages 181, 233, 517 and 519. Géron's other 14 are all empty too, including
829, the blank page right before the Index that I found earlier. So the rule explains every
content page of both books.

Huyen's 11 one-line footers match its 10 chapters plus the Epilogue, which fits the idea
that they're chapter opening pages. I haven't compared Géron's 24 with its chapters and
appendices yet.

**The O'Reilly footer rule is done:** remove the last 3 lines if they're `label | …` or
`… | label`, otherwise remove the last line if it's just the label.

### Manning (Chollet)

`show_page_edges.py` on index 25 and 26 (raw text, before NFKC):

```
index 25 (label '2')                         index 26 (label '3')
first: '2'                                    first: '3'
       'Chapter 1  What is deep learning?'       'Machine learning'
       'tackle these questions: …'                    'knowledge stored in explicit …'
last:  'Deep', 'learning',                     last:  '…for the Analytical '
       'Figure 1.1  Artificial intelligence, …'  '1\t A. M. Turing, “Computing Machinery…'
       'and deep learning'                            '2\t Although the Turing test has …'
```

- **The header is the first 2 lines:** the page number, then the chapter
  (`Chapter 1  What is deep learning?`) on the even page, or the section (`Machine learning`)
  on the odd page. The same left/right idea as O'Reilly, but at the top instead of the bottom.
- **There's no footer.** The page ends with main text.
- **Chollet's footnotes come at the end** of the page text (`1\t A. M. Turing, …`), with a tab
  after the number. That's the opposite of O'Reilly, where they come first.
- **Figure text can end up at the end too:** index 25 ends with the words inside the
  figure (`Deep`, `learning`) and its caption (`Figure 1.1  Artificial intelligence, …`).

**Chapter opening page (index 24, label `'1'`):** it starts with `'1'`, `'1'`,
`'What is deep learning?'`, `'This chapter covers'`, then `¡` bullets. So the first line is
the page number here too, but the second line is the chapter number, followed by the
chapter title. If I remove the first 2 lines on every page, the chapter title stays, which
is fine.

**Printed page 273 (index 296):** in the viewer, its bottom has a footnote
(`1 Kaiming He et al., "Deep Residual Learning for Image Recognition," … arxiv.org/abs/1512.03385.`).
That's a footnote, not a footer: it belongs to this one page and can contain real
information. In the text, the page starts with `'273'`, `'Residual connections'` (the
header), but the footnote is **not** in the last 3 lines. The page ends with short lines
(`'output. The final output will thus '`, `'always preserve full information '`), so this
page probably has text next to a figure, and the reading order is different. So Chollet's
footnotes are **not always** at the end. Not checked yet where this one ends up.

Rule idea for Chollet: if the first line is the page's label, remove the first 2 lines.

**Checked on every page** (`scripts/check_headers.py`, function
`manning_header_size(lines, label)`): **all 608 content pages start with their own page
number.** Not a single exception, and there are no empty pages in Chollet's range.

The second line has 121 different values. The most common are chapter names, as expected,
since every even page repeats its chapter: `'Chapter 15  Language models and the
Transformer'` 22×, `'Chapter 2  The mathematical building blocks of neural networks'`
21×, and so on. I've only looked at the top 10. The rare ones (section names, and chapter
numbers on opening pages) are where a real sentence could hide.

So I printed every second line that shows up only once. There are 40, and all of them are
either a **chapter number** (`'1'` to `'20'`, from the opening pages) or a **section name**
(`'Machine learning'`, `'Beware of the short-term hype'`, `'Batch normalization'`,
`'Where are LLMs heading next?'`). No sentences and no captions. So the rule never cuts off
real text.

**The Manning header rule is done:** if the first line is the page's label, remove the
first 2 lines. On chapter opening pages that removes the page number and the chapter
number, and the chapter title stays.

### Springer (Dixon)

`show_page_edges.py` on six pages that cover all the layouts I knew about:

| Page | First lines | Last lines |
|---|---|---|
| 26 (even, label `'4'`) | `'4'`, `'1'`, `'Introduction'` | main text |
| 82 (even, label `'60'`) | `'60'`, `'2'`, `'Probabilistic Modeling'` | main text |
| 27 (odd, label `'5'`) | `'1'`, `'Background'`, `'5'` | main text |
| 131 (odd, References, label `'109'`) | `'References'`, `'109'` | main text (references) |
| 25 (chapter 1 opening, label `'3'`) | `'Chapter 1'`, `'Introduction'`, then text | `'© Springer Nature Switzerland AG 2020'`, `'M. F. Dixon et al., Machine Learning in Finance,'`, `'https://doi.org/10.1007/978-3-030-41068-1_1'`, `'3'` |
| 132 (chapter 4 opening, label `'111'`) | `'Chapter 4'`, `'Feedforward Neural Networks'`, then text | the same 4-line block, ending in `'…41068-1_4'`, `'111'` |

- **Even pages:** a 3-line header: page number, chapter number, chapter title.
- **Odd pages:** the mirror image: section number, section title, page number. The page
  number comes **last** (outer edge again). The References page has no section number,
  so its header is just 2 lines: `References`, page number.
- **Chapter opening pages:** no header at the top. `Chapter 1` and the title are real
  headings, so they stay. At the bottom there's a **4-line footer**: copyright, citation,
  DOI link, page number.
- **Normal pages have no footer.** They end with main text.

Rule idea for Springer:
- **Header:** if the page's label is one of the first 3 lines, it's a header. If the label
  is the first line (even page), remove 3 lines. Otherwise (odd page), remove everything up
  to and including the label.
- **Footer:** if the last line is the label and the line 4 from the end starts with `©`,
  remove the last 4 lines.

**Checked on every page** (`scripts/check_headers.py`, functions
`springer_header_size(lines, label)` and `springer_footer_size(lines, label)`), all 534
content pages:

| Header size | Pages | | Footer size | Pages |
|---|---|---|---|---|
| 3 lines | 501 | | 4 lines | 12 |
| 2 lines | 19 | | none | 522 |
| none | 14 | | | |

- **12 four-line footers = 12 chapters.** Every chapter opening page has the copyright
  footer, and no other page does.
- **The 14 pages without a header** are the 12 chapter openings plus the 2 Part dividers.
- **Only 2 pages have neither:** index 210 (`Part II`, `Sequential Learning`) and index 297
  (`Part III`, `Sequential Data with Decision-Making`). On each one the whole page text is
  just those two lines, so there's nothing to remove. Whether to keep divider pages at all
  is a later question.
- **The 19 two-line headers** I expect are References pages (`References`, page number).
  I haven't printed them to be sure.
- **Header texts seen only once** (the header lines without the page number, glued with
  `/`): 15 of them, and all are "section number / section title", like
  `'4 / Interaction Effects'` or `'12 / Exercises'`. No sentences. So the header rule
  never cuts off real text.

I had three typos on the first run, and they made the result look strange: the even-page
check (`first_lines[0] == label`) was missing, so even pages came out as a 1-line header;
I'd typed `@` instead of `©`, so no footer was ever found; and the prints were indented
inside the page loop, so the summary printed after every page. After fixing them, the
numbers above came out.

**The Springer rule is done:** header = everything up to and including the label, if the
label is one of the first 3 lines (3 lines on even pages, 2 or 3 on odd pages). Footer =
the last 4 lines, if the last line is the label and the line 4 from the end starts with
`©`.

(My first run said all 496/800 pages ended with an empty line. That was a bug in my
script: `if line.strip` instead of `if line.strip()`, so empty lines were never removed.)

### Removing them (`remove_headers_footers` in `text_cleaner.py`)

One function for all four books: `remove_headers_footers(text, label, publisher)`. It keeps
only the lines with text, picks the rule by `publisher` from `books.toml`, and cuts
`header` lines at the top and `footer` lines at the bottom. An unknown publisher raises an
error instead of quietly doing nothing. The cut is `lines[header:len(lines) - footer]`,
not `lines[header:-footer]`, because `-0` would cut away the whole page when there's no
footer.

**Test:** from the checks above I could predict exactly how many lines should go. The
`__main__` counts the lines with text on every page before and after:

| Book | Expected | Removed |
|---|---|---|
| Chollet | 608 × 2 = 1216 | 1216 |
| Huyen | 481 × 3 + 11 × 1 = 1454 | 1454 |
| Géron | 761 × 3 + 24 × 1 = 2307 | 2307 |
| Dixon | 501 × 3 + 19 × 2 + 12 × 4 = 1589 | 1589 |

**All four match exactly.** I also looked at the first and last 2 lines of one page from
the middle of each book after cleaning (Chollet 305, Huyen 249, Géron 401, Dixon 272):
no page numbers, chapter names or `|` lines left, just main text and code.

Something for later: Huyen page 249 now starts with a figure caption, and it looks cut:
`'Figure 5-16. tion hierarchy proposed by Wallace et al. (2024).'`. Figure captions are a
separate problem from headers and footers.

### Cleaning a whole book (`clean_book` in `text_cleaner.py`)

`clean_book(book)` puts the steps together in this order: NFKC → remove headers and
footers (pass 1, every page) → count the book's words → join broken words (pass 2, every
page). The dictionary has to wait for pass 1, so page numbers and chapter names don't end
up in it. It returns the same shape as `read_pages`, a list of `{index, label, text}`.

| Book | Pages | Lines | Broken words left | Pages still starting/ending with their label |
|---|---|---|---|---|
| Chollet | 608 | 21,324 | 0 | none |
| Huyen | 496 | 13,507 | 1 | none |
| Géron | 800 | 21,995 | **15** | none |
| Dixon | 534 | 26,340 | 1 | none |

No pages lost, and no page number left at the start or end of any page. But Géron went
from 0 broken words left (in the join check, before removing footers) to 15, and Huyen
from 0 to 1.

**Why:** I printed every broken line that's left, with its position on the page and the
start of the next page. **All 17 are the last line of their page**, and the word goes on
over the next page (`popu‐` / `lar`, `Chap‐` / `ter 10)`, `SavedMo‐` / `del`). Joining
only works within a page, so these can't be joined. Before, the O'Reilly footer came right
after that last line, so the broken word got glued onto the footer's first line: a wrong
join that my `|` check couldn't see. Removing the footers made these breaks visible.

What the next page starts with:

| Next page starts with | Cases | Example |
|---|---|---|
| the rest of the word | 10 (Géron 9, Huyen 1) | Géron 6: `'… (see Chap‐'` → `'ter 10), and get it to …'` |
| a footnote | 6 (all Géron) | Géron 192: `'… When sam‐'` → `'1 Leo Breiman, "Bagging Predictors," …'` |
| a figure caption | 1 (Dixon) | Dixon 290: `'continuously-'` → `'Fig. 9.1 The causality diagram …'` |

The footnote cases come from O'Reilly putting footnotes **first** in the page text (see the
O'Reilly section), so the rest of the word sits somewhere after the footnotes. 17 words
across ~2,400 pages is small, but a fix has to handle footnotes and captions at the top of
a page, not just glue the first line on.

(The prints showed up under the wrong book name: I put the new loop before
`print(book["file"])`, so each book's broken lines printed above its own name.)

## Figure and table captions

Captions aren't noise like headers: `Figure 5-16. Instruction hierarchy …` says what a
figure shows, so they're worth keeping. What I wanted to know is how each book writes
them, and whether they land cleanly between sentences or in the middle of one.

`scripts/check_captions.py` looks at the text **after** removing headers and footers. It
finds lines that **start** with `Figure`, `Table`, `Fig` or `Tab`, turns every number into
`N` to see the "shape" (`Figure 5-16.` → `Figure N-N.`), and prints 5 random ones with the
line before and after.

| Book | Lines found | Most common shapes |
|---|---|---|
| Chollet | 222 | `Figure N.N` 214, `Table N.N` 7, `Figure N` 1 |
| Huyen | 260 | `Figure N-N.` 170, `Table N-N.` 49, `Figure N-N` 34, `Table N-N` 5 |
| Géron | 391 | `Figure N-N.` 293, `Figure N-N` 37, `Figure N-N).` 22, `Table N-N.` 12, plus appendix figures `Figure E-N.`, `Figure D-N.` |
| Dixon | 159 | `Fig. N.N` 94, `Table N.N` 35, `Figure N.N` 18, a few with `a`/`b`/`c` |

So every publisher has its own style: Manning `Figure 9.2` (with two spaces before the
title in the samples), O'Reilly `Figure 5-16.` with a dot, Springer `Fig. 10.3`.

**Not every line that starts with Figure/Table is a caption.** Some are normal sentences
that happen to start a line:
- Chollet 374: `'Figure 13.11 shows the results. Success! …'`
- Dixon 42: `'Table 1.8 when x = (1, 0).'`, the end of an exercise sentence that wrapped.
- Huyen 219: the line after a caption is `'Figure 5-4 shows the result from the paper …'`.

My guess (not checked): in the O'Reilly books the dot after the number separates the two.
`Figure N-N.` is a caption, while `Figure N-N` without a dot, and Géron's `Figure N-N).`
and `Figure N-N,`, are references in the text. In Dixon, `Fig.` might be the captions and
`Figure` the references.

**Where captions land:** in all 20 samples the caption sits **between** sentences. The
line before ends a sentence (or is empty because the caption starts the page), and the
line after starts a new one or continues the caption. None cut a sentence in half. That's
only 20 samples, though, and Huyen 249 (`tion hierarchy`) is still unexplained.

Other things the samples show:
- **Captions often run over 2 lines** (Chollet 9.2, Huyen 2-8 and 5-8, Dixon 10.3 and 9.2).
  Huyen's even breaks a word inside the caption (`num‐` / `ber`), which my joining code
  already handles.
- **Text from inside figures and tables comes out as loose lines:** `'stride=2×2'` right
  before Chollet's Figure 9.2, `'Hyperparameter'` (the first table cell) right after
  Géron's Table 10-2, and Dixon's `'Fig. 4.4 Hyperplanes'` / `'defined by three neurons
  in'`, which looks like a narrow caption beside the figure.

**Decision for now:** keep captions as they are, no removal. When I turn lines back into
paragraphs, a caption should become its own paragraph and not be glued onto the text
around it. Figure labels and table cells go with "tables, images and math: later".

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
  line ends (see "Decision: the rule for line-end hyphens"), put lines back into paragraphs, tidy up spaces and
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
- [x] Check the page labels on a few more pages (index 82, plus the first and last content page of every book)
- [x] Read the content pages of every book with `read_pages()` (`pdf_reader.py`)
- [x] Find where Dixon's page labels skip 5 numbers (5 jumps of one page each, `check_labels.py`)
- [x] Check why: are the missing Dixon pages just blank pages before a new chapter or part?
  (Yes for the first jump, index 131/132. Index 365 and 536 not looked at.)
- [x] See which characters NFKC changes in each book (`text_cleaner.py`)
- [x] Decide: use NFKC as it is, or my own list of replacements? (NFKC as it is, for now)
- [x] Count line-end hyphens per book and per kind (`check_hyphens.py`)
- [x] Chollet: what does `rep-` / `resent` look like in the extracted text? (a soft hyphen `\xad`)
- [x] Look at the normal `-` pairs in Huyen and Géron: are they all real hyphenated words? (yes, top 15 of each, Chollet too)
- [x] Dixon: sort line-end breaks with the book as its own dictionary (`check_dictionary.py`)
- [x] Dixon: print both counts for the "both" group, and test the "both halves are words" idea on "neither" (both: hyphenated always wins; halves idea: worse than just keeping)
- [x] Decide the joining rule (especially for Dixon): one rule for all books, ~11 known mistakes accepted
- [x] Write the joining function in `text_cleaner.py` (line-end hyphens: ~5,700 → 1)
- [x] Look at a sample of joined lines, and check nothing got glued onto a footer (samples looked right; the footer part was wrong, see the correction)
- [ ] Dixon: how often do control characters like `\r` show up in the text?
- [x] O'Reilly footers: print the last few lines of a page to see the whole footer, then check the pattern on every page (3-line or 1-line footer; every other page is empty or a divider)
- [x] Manning (Chollet) headers (first line is the label on all 608 pages, remove 2 lines)
- [x] Springer (Dixon) headers and footers (header up to the label on 520 pages, 4-line © footer on the 12 chapter openings, only the 2 Part dividers have neither)
- [x] Write one `remove_headers_footers` in `text_cleaner.py` with a rule per publisher (removed lines match the prediction exactly in all four books)
- [x] Look at figure and table captions in every book (`check_captions.py`: each publisher has its own style, all 20 samples sit between sentences, keep them)
- [ ] Huyen: why does the caption on page 249 start with `tion hierarchy`?
- [ ] Paragraph step: keep each caption as its own paragraph (check whether "dot after the number" really separates captions from references)
- [x] Put the cleaning steps together in order: NFKC → headers/footers → count words → join broken words (`clean_book`)
- [x] Géron: why are 15 broken words left after `clean_book` (0 before removing footers)? (all 17 in all books are words broken across two pages; before, they were glued onto the footer)
- [ ] Join words broken across two pages (10 easy cases; 6 have footnotes in between, 1 a caption)
- [ ] Decide whether to drop Part divider pages (Dixon 210, 297; Géron 306)
- [ ] Huyen: open pages 109 and 454 (probably full-page figures)
- [x] Check that Géron's Index starts on a new page (it does, at 830)
- [x] Write the settings file with the facts for each book (`config/books.toml`)
- [x] Read `config/books.toml` with Python to check it (`config.py` reads all four books)
