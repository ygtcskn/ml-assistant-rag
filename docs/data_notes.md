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

## Footnotes

What I knew before: O'Reilly puts footnotes **first** in the page text, and the mark in
the main text is a number glued to a word (`ning”.9 These kernelized`). Chollet's are
usually at the **end** of the page with a tab after the number, but not always (index 296).
I hadn't seen one in Dixon.

`scripts/check_footnotes.py` runs on `clean_book` (headers and footers already gone) and
finds lines that start with a 1–2 digit number, then spaces or tabs, then something else.
For each one it notes where on the page it is (top = first 5 lines, bottom = last 5,
otherwise middle), the separator, and the first character after it.

| Book | Lines found | Most common kind | What the samples are |
|---|---|---|---|
| Chollet | 129 | separator `'\t '` (tab + space), in the middle and at the bottom | footnotes **and** code notes |
| Huyen | 280 | **top**, one space, a capital letter | footnotes (7 of 8 samples) |
| Géron | 453 | **top**, one space, a capital letter | footnotes, plus math in the middle |
| Dixon | 179 | all of the top 10 kinds are in the middle, followed by `−`, `+`, `=`, `(` | math only |

- **O'Reilly (Huyen, Géron):** clear pattern. Footnotes sit at the top of the page and
  start with the number and one space: `'27 A friend quipped: …'`,
  `'3 César Laurent et al., "Batch Normalized …'`. The numbers go up to the 30s, so they
  count per chapter, not per page.
- **Chollet:** the `'\t '` separator is used for two different things. Footnotes at the
  bottom (`'2\t Danilo Jimenez Rezende, …'`), but also the numbered notes that explain
  code listings (`'1\t Read the picture files.'`, `'1\t Compute the intersection …'`),
  which are in the middle or even at the top (page 88). So the tab alone can't tell a
  footnote from a code note.
- **Dixon:** nothing that looks like a footnote, only lines of math that start with a
  number (`'1 + exp'`, `'0 ='`). Either Dixon has no footnotes, or they look different.
  Not checked further.
- **Noise everywhere:** figure labels (`'3 × 3 conv'`, `'37 x 37 x 256'`), math
  (`'2 −σi'`), and normal sentences that start with a number (`'56 GB exceeds …'`).
- **What footnotes contain:** both kinds, as I expected. Citations (`'18 Matteo Hessel et
  al., "Rainbow: …'`) and real explanations (`'15 The original AdaBoost algorithm does
  not use a learning rate hyperparameter.'`, `'9 If you're interested in this topic,
  check out federated learning.'`). So removing them all would lose useful text.

(I changed the script to count the first character itself instead of "is it a capital
letter?", which is why the kinds show `'T'`, `'I'`, `'A'` separately.)

Open question for O'Reilly: a footnote can run over several lines, so where does the
footnote block at the top of a page end and the main text begin?

**What the pages look like on screen** (my screenshots, one page per publisher):

- **Dixon p. 115:** Dixon **does** have footnotes. At the bottom of the page, below a short
  line: `²There is some redundancy in the construction of the network and around 50 units
  are needed.` The number is a small raised `2` with **no space** after it, so my pattern
  (number, then a space or tab) couldn't find it. The mark in the text is a raised `2`
  after `classifier performance.`
- **Chollet p. 318:** one footnote at the bottom, below a short line: `¹ Kirillov et al.,
  "Segment Anything," in Proceedings of …, https://arxiv.org/abs/2304.02643.` The mark is
  after `Segment Anything Model,`. The code note on this page (`Utility to display a
  model's prediction`) has an arrow and no number.
- **Géron p. 193:** **4 footnotes** at the bottom, below a short line. Two are citations
  (Leo Breiman ×2), two are explanations (`In statistics, resampling with replacement is
  called bootstrapping.`, `Bias and variance were introduced in Chapter 4.`). Footnote 3
  runs over 2 lines, and its second line starts lowercase: `no. 1–2 (1999): 85–103.`
  The page itself starts with `pling is performed with replacement`, which is the rest of
  `sam‐` from page 192. The marks sit right after words: `bagging¹`, `aggregating²`,
  `pasting.³`, `variance.⁴`.

So on paper, **all three publishers put footnotes at the bottom**, below a short line, in
smaller type. Only the extracted text of the O'Reilly books puts them first.

Why the plain text isn't enough to find them:
- Dixon's number is glued to the first word.
- Chollet's `N\t ` is also used for code notes.
- In Géron, a footnote's second line (`no. 1–2 …`) and the real page text after the block
  (`pling is performed …`) both start lowercase, so "lowercase = main text" doesn't work.

What they have in common is the layout: footnotes are **smaller type** and sit **at the
bottom of the page**. PyMuPDF can give the font size and position of every line, so that
might be the better way to find them. Not checked yet.

Also: the marks in the main text will come out as numbers glued to words (`bagging1`,
`performance.2`, `Model,1`). That's noise for search too.

**Font size and position on Géron 193** (`../scripts/count_font_sizes.py`, reads the page with
`get_text("dict")` and prints every line's top edge `y` and its biggest font size). The
page is 662 points high.

| What | Size | y (from the top) |
|---|---|---|
| main text (`pling is performed …`) | 10.5 | 52 – 467 |
| caption (`Figure 7-4. Bagging and pasting …`) | 10.5 | 342 – 354 |
| **the 4 footnotes, including `no. 1–2 (1999): 85–103.`** | **8.0** | **530 – 579** |
| footer (`Bagging and Pasting`, `|`, `193`) | 9.0 | 610 |

- **The order is mixed up, the position isn't.** The footnotes print first (the same order
  as the plain text), but their `y` puts them near the bottom of the page, where they are
  on paper.
- **Size alone separates them on this page:** footnotes 8.0, everything else 10.5, footer
  9.0. Even footnote 3's second line (`no. 1–2 …`, lowercase) is 8.0, so size solves the
  "where does the block end" problem that plain text couldn't.
- The figure printed nothing, so its labels are part of the image, not text.
- The marks show up as normal-sized numbers in the text: `aggregating2)`, `pasting.3`,
  `variance.4`.

That's one page of one book. Other things in a book might be small too (code, tables,
sidebars, Chollet's code notes), so the next question is which sizes each book uses, and
whether the footnote size is used only for footnotes.

**Font sizes in every book** (`scripts/count_font_sizes.py`: all content pages, raw, every
line counted by its biggest size; "bottom" = share of those lines in the lowest quarter of
the page; one random example per size). The rows that matter:

| Book | Main text | Code | Probably footnotes | Other |
|---|---|---|---|---|
| Huyen | 10.5 MinionPro (11,555) | 8.5 / 8.8 UbuntuMono | **8.0 MinionPro, 564 lines, 98% at the bottom** | 9.0 MyriadPro (footer and more, 56% bottom) |
| Géron | 10.5 MinionPro (16,154) | 8.5 UbuntuMono (3,937) | **8.0 MinionPro, 892 lines, 82% at the bottom** | 9.0 MyriadPro (footer, 89% bottom) |
| Chollet | 10.0 NewBaskerville (11,563) | **8.0 JetBrainsMono (7,004)** | not clear | 9.0 HumanistMann BoldCond (code notes: `'y is a NumPy vector.'`) |
| Dixon | 10.0 (20,488) | – | not clear | 8.5 Times-Bold (3,953), lots of small math and figure sizes (Helvetica, Calibri) |

- **Huyen:** 8.0 looks like footnotes only. Almost all of it is at the bottom, in the
  same font as the main text, just smaller. My example: `'15 It surprises me how long it
  takes Apple and Ama…'`.
- **Géron:** 8.0 is mostly footnotes too, but 18% of those lines are **not** in the lowest
  quarter. Either a long footnote block starts higher up, or 8.0 is also used for
  something else. Not checked.
- **Chollet:** **8.0 is code**, 7,004 lines. So "8.0 = footnote" would delete Chollet's
  code. His footnotes don't show up as their own row, maybe because they're also 8.0 but
  in the text font, and my script counted by size only, so they're mixed in with the code.
- **Dixon:** no clear footnote row. The fonts have odd scrambled names
  (`JckfjtBdvqgfMTMI`, the end is the real font: MTMI = math italic). Lots of small sizes
  are math and figure labels.

So **size alone is not enough**. It works for the O'Reilly books, but not for Chollet. The
font matters too: the same size can be code (mono font) or footnote (text font).

**Counted by size and font together** (same script, key = `(size, font)`, only rows with at
least 10 lines and at least 50% of them at the bottom, 3 random examples each):

| Book | Size and font | Lines | At the bottom | Examples |
|---|---|---|---|---|
| Chollet | **8.5 NewBaskervilleStd-Roman** | 71 | **100%** | `'3\t Alec Radford, Karthik Narasimhan, …'`, `'4\t Image from the COCO 2017 dataset, https://…'` |
| Huyen | **8.0 MinionPro-Regular** | 560 | 98% | `'2 A 2023 study by a16z showed that …'`, `'13 The actual memory needed is higher. …'` |
| Huyen | 9.0 MyriadPro-SemiboldCond | 1,683 | 87% | the footer (`'106 '`, `'| '`) |
| Géron | **8.0 MinionPro-Regular** | 663 | 96% | `'2 Note that Scikit-Learn separates the bias term …'`, `'2 log2 is the binary log; …'` |
| Géron | 9.0 MyriadPro-SemiboldCond | 2,344 | 98% | the footer (`'Reusing Pretrained Layers '`, `'| '`) |
| Dixon | 5.9 Helvetica | 29 | 76% | figure labels on page 404 (`'0'`, `'2'`, `'(b)'`) |

- **Chollet's footnotes found:** 8.5 in the main text font (NewBaskerville), every single
  line at the bottom. That's separate from his code (8.0 JetBrainsMono), so the font is
  what tells them apart.
- **O'Reilly:** 8.0 MinionPro is the footnotes. In Géron, size 8.0 alone had 892 lines at
  82% bottom; with the font it's 663 lines at 96%. So the other ~230 lines of size 8.0 are
  a different font, not footnotes. Looks like a footnote rule is "8.0 and MinionPro".
  (The remaining 4% not in the lowest quarter could be long footnote blocks. Not checked.)
- **The footers** (9.0 MyriadPro) also show up, as expected. They're already removed.
- **Dixon: still no footnote row.** Only figure labels. Either Dixon has very few footnote
  lines (fewer than 10 per size/font), or they're split over several font names. Not
  checked.

Something I noticed on all three screenshots: there's a **short line drawn above the
footnotes**. That might be another way to find them (everything below it), but I haven't
looked at drawings yet.

**Drawn lines on the three screenshot pages** (`scripts/show_lines.py`: everything from
`page.get_drawings()` that's at most 2 points high and at least 20 points long, so flat
horizontal lines):

| Page | y | From x to x | Length | What it is |
|---|---|---|---|---|
| Géron 193 (504 × 662) | 154.3 | 72.0 – 432.5 | 360.5 | top edge of the frame around Figure 7-4 |
| | 339.8 | 72.0 – 432.5 | 360.5 | bottom edge of the frame (the caption starts at 341.7) |
| | **524.6** | **72.0 – 162.0** | **90.0** | **the line above the footnotes** (they start at 529.6) |
| | 607.4 | 72.0 – 432.0 | 360.0 | the line above the footer (at 610.2) |
| Chollet 318 (531 × 666) | **582.0** | **57.0 – 201.0** | **144.0** | **the line above the footnote** |
| Dixon 115 (439 × 666) | **599.8** | **53.9 – 155.9** | **102.1** | **the line above the footnote** |

- On all three pages, **the footnote line is the only short one**, and it starts at the
  left edge of the text. Géron's other lines are all full width (360): the footer line,
  and also the frame around the figure, which comes out as separate top and bottom lines.
- So the two lines on Géron 193 can be told apart by length, as I thought: 90 for the
  footnote line, 360 for the footer line.
- Each publisher has its own length: Géron 90, Chollet 144, Dixon 102.

Only 3 pages so far. Tables, charts or underlines could have short lines too, so I don't
know yet whether a short line always means footnotes.

### Decision: move footnotes to the end of their page

Three options: remove them all, move them to the end of their page, or leave them where
the text puts them. I'm **moving them to the end of their page**:
- Removing them would lose the explanations, not just the citations.
- Leaving them means O'Reilly footnotes keep cutting into the text at the top of the page
  (and blocking words broken across pages, like `sam‐` / `pling`).
- At the end of the page they're out of the reading flow but still searchable, and the
  page number for citations stays right.

How to find them: every text line **below the short drawn line** near the bottom of the
page. One idea for all four books, it works in Dixon where the font count found nothing,
and it uses the position, so it doesn't matter that O'Reilly lists footnotes first. The
footnote fonts (8.0 MinionPro, 8.5 NewBaskerville) stay as a cross-check. First I need to
check on every page that the short line only shows up above footnotes.

The marks in the text (`bagging1`) are a separate step.

**Drawn lines in every book** (`scripts/count_short_lines.py`: every flat line, at most 2
points high and at least 20 long, on every content page, counted by rounded length;
"pages" = how many different pages have that length; "bottom" = share in the lowest
quarter of the page):

| Book | Footnote line | Lines | Pages | At the bottom | Footnote text lines (font check) |
|---|---|---|---|---|---|
| Chollet | **144** | 34 | 34 | **100%** | 71 (about 2 per page) |
| Huyen | **90** | 198 | 196 | 94% | 560 (about 3 per page) |
| Géron | **90** | 253 | 253 | **99%** | 663 (about 2.6 per page) |
| Dixon | **102** | 64 | 59 | 91% | not found by font |

- **Each book has one footnote-line length**, the same as on the screenshot pages, and no
  other common length is close to it. Huyen uses 90 like Géron (same O'Reilly design).
- **Chollet and Géron are clean:** one line per page, (almost) always at the bottom.
- **The page counts fit the font check:** 2 to 3 footnote text lines per page with a
  footnote line, which is about what a footnote or two takes.
- **Not perfect in Huyen and Dixon:** Huyen has 2 pages with two 90-lines and 6% of them
  (about 12) not in the lowest quarter. Dixon has 5 pages with two 102-lines and 9% (about
  6) higher up. They could be footnote lines sitting higher because the footnotes below
  are long, or a line of the same length in a table or figure. Not checked.
- **The other common lengths are clearly different:** 360 in O'Reilly (footer line, plus
  frames and tables, so only about 60% at the bottom), 332 in Dixon (full-width table
  lines, 25% at the bottom), and in Chollet a few short lines in figures (0% at the
  bottom).

**The odd cases** (same script, with the footnote-line length now in `books.toml` as
`footnote_line`: 144 / 90 / 90 / 102). Printed: every footnote-length line on a page that
has two or more of them, or that has one above the lowest quarter, with the first text
line right below it.

| Book | Odd lines | What's below them |
|---|---|---|
| Chollet | none | |
| Géron | 3 (pages 43, 197, 609) | footnotes (`'6 I'll show the installation steps …'`, `'8 Tin Kam Ho, …'`). The line is at y≈486–492 of 662, just above the lowest quarter. |
| Huyen | 9 single lines | footnotes (`'10 Fun fact: Ilya Sutskever …'`, `'2 A 2023 study by a16z …'`), at y≈448–492 of 662 |
| Huyen | **3 lines on page 139** (y 463, 476, 500) | **a table**: `'MLflow.metrics'`, `'LangChain Criteria Evaluation'`, `'Ragas'` |
| Dixon | **6 lines on page 212** (y 63–123, top of the page) | **a table**: `'Predicted'`, `'Actual'`, `'m11'`, `'m21'`, … |

- **Every single odd line is a real footnote line**, just a bit higher because the
  footnotes below it are long. Lowest seen: y=447.6 of 662 (Huyen 186), about two thirds
  down the page.
- **The only false alarms are two tables** that happen to use lines of the same length:
  Huyen 139 (3 lines) and Dixon 212 (6 lines). This also explains the earlier numbers:
  Huyen 198 lines on 196 pages (page 139 has 3), Dixon 64 lines on 59 pages (page 212 has
  6), so every other page has exactly one.
- **So the rule:** a page has footnotes if it has **exactly one** line of the book's
  footnote length, and it's in the **lower half** of the page. Exactly one rules out both
  tables. The lower half is extra safety, since every real one is at least two thirds
  down.

(The tables printed twice in this run, because I left the old print block in as well.)

### Splitting footnotes off when reading (`pdf_reader.py`)

Change to the plan: the footnotes don't go straight onto the end of the page text, they get
their own field. If they came right after the main text, a word broken at the end of the
page (like Géron's `sam‐`) would be joined onto the first footnote, the same wrong join I
had with the footer. So `read_pages` now gives every page `text` (everything except the
footnotes, in the normal order, headers and footers included) and `footnotes` (the lines
in the footnote area, sorted top to bottom).

How it works: `text_lines` reads every line with its `y` (`get_text("dict")`),
`flat_lines` finds the drawn lines, and `footnote_area` applies the rule (exactly one
footnote-length line, in the lower half). The area ends at the next **longer** drawn line
below it, so the O'Reilly footer (below its own 360 line) stays in `text`.

(First run: `doc.close()` / `return pages` and `return lines` were indented one level too
far, so only one page was read, and only its first block. Plus a misplaced bracket in the
last `join`.)

| Book | Pages with footnotes | Footnote lines | Font check (footnote font) |
|---|---|---|---|
| Chollet | **34** | 73 | 71 |
| Huyen | **195** | 564 | 560 |
| Géron | **253** | 712 | 663 |
| Dixon | **58** | 156 | not found |

- **The page counts are exactly as predicted:** the footnote-line counts from
  `count_short_lines.py` minus the two table pages (Huyen 139, Dixon 212).
- **The line counts are close to the font check.** Géron has 49 more. Maybe lines whose
  biggest piece is in another font (italic, or code like `tf.keras`) were counted as a
  different font in the font check. Not checked.
- **Dixon's footnotes are found now** (58 pages), e.g. page 222:
  `'1Dynamic Bayesian networks models are a graphical model …'`, with the number glued on.
- **The samples look right:** the footnotes are footnotes (`'6\t See Cho et al., …'`,
  `'7 Shreya Shankar shared a great writeup …'`, `'8 This function is specific to
  tf.keras. …'`), and the text starts with main text or the header, not with a footnote.
  Huyen 219 now starts with `'idea is to insert a random piece of information …'`.
- Chollet 375's text starts with a line that's just `'\t'`, then the header. The header
  rule skips empty lines, so it shouldn't matter. The header/footer counts will tell.

Zoomed in on Dixon p. 115 (screenshot): the footnote (`²There is some redundancy …`) looks
like the **same serif font as the main text, just smaller**, with the `2` raised. The same
pattern as Chollet (NewBaskerville 10.0 → 8.5) and O'Reilly (MinionPro 10.5 → 8.0). By eye
I can't tell the exact size. Dixon's font names are scrambled (`BvvpydFykrbnTimes-Roman`),
so the same font might show up under different names.

**Cross-check: footnote areas vs footnote font** (`scripts/check_footnote_areas.py`). It
uses the real `footnote_area` from `pdf_reader.py`, sorts every line of every page into
"inside an area" or "outside", takes the most common size + font **inside** as the book's
footnote style, and then lists the two suspicious groups: footnote style **outside** the
areas (missed footnotes?) and other styles **inside** (wrong lines?).

| Book | Footnote style (inside) | Missed? | Wrong? |
|---|---|---|---|
| Chollet | 8.5 NewBaskerville-Roman (71 of 73) | **0** | 2: one italic footnote line, and **`'466'` (9.0 bold)** |
| Huyen | 8.0 MinionPro-Regular (560 of 564) | **0** | 4, all italic footnote lines |
| Géron | 8.0 MinionPro-Regular (635 of 712) | 28 | 77, all italic footnote lines (titles of papers) |
| Dixon | **8.5 Times-Roman** (148 of 156) | 3,416 | 8, math in footnotes and one italic line |

- **Dixon's footnote font:** 8.5 Times-Roman. So my screenshot was right: Times-style
  like the text, just smaller. The scrambled names didn't split it (148 lines under one
  name); the other lines inside are math fonts (`MTMI`, `MTEX`) inside footnotes with
  formulas, plus a few control characters (`'\x07'`, `'\x08'`) from the math font.
- **"Wrong" lines are almost all fine:** footnote lines with italics (paper and book
  titles). This explains Géron's extra 49 lines from before: 77 italic lines.
- **One real problem: Chollet page 466.** Its page number `'466'` is **inside** the
  footnote area, so it's at the bottom of the page. Every Chollet page starts with its
  label in the text, so this one probably has the page number printed at the bottom
  (a chapter opening page?), and now it would be moved into the footnotes. Not checked.
- **"Missed" isn't clear yet:**
  - Chollet and Huyen: 0.
  - Géron 28: the 8 examples are a lone `'2'` (7×, probably small exponents in formulas,
    like x²) and `'recall'`. Not footnotes, but I haven't seen the other 20.
  - Dixon 3,416: 8.5 Times-Roman is also used for running headers (`y=36`: `'112'`,
    `'Maximum Entropy Inverse Reinforcement Learning'`), reference lists (`'Dixon, M.
    (2018b). …'`) and figure labels. So in Dixon the font alone says nothing, and 3,416
    lines are too many to read.

**Chollet 466 explained:** on Chollet's chapter opening pages the page number is printed
at the **bottom middle** of the page (normal pages have it at the top). In the plain text
it still comes first, which is why the header rule worked on all 608 pages. It only
becomes a problem when a chapter opening page **also has footnotes**: then the number is
inside the footnote area and gets moved into the footnotes. Page 466 is the only such page
in Chollet. Fix: a line that's just the page's own label never counts as a footnote.
(Dixon's chapter openings have their page number and © block at the bottom too. If one of
them has footnotes, the © lines would land in the footnotes. The header/footer counts
would show it: Dixon must still lose 1589 lines.)

After the fix (`split_page` keeps a line that's just the page label in `text`): Chollet
72 footnote lines (was 73), as expected. **Dixon 155 (was 156)**, so a Dixon page also had
its page number inside the footnote area. That fits a chapter opening page with a
footnote, and then its © lines are probably in the footnotes now. Not checked yet; the
header/footer count (1589) will show it.

Found it (screenshot): **Dixon p. 81, the opening page of Chapter 3.** Footnote 1
(`Surrogate models learn the output of …`) sits below the short line, and right under it
comes the © block (`© Springer Nature Switzerland AG 2020`, `M. F. Dixon et al., …`, the
DOI link) with the page number `81` on the same row as the © line. There's **no drawn
line** between the footnote and the © block, so the footnote area runs to the bottom of
the page and takes the © block with it. The page number now stays in `text` (label fix),
but the 3 © lines don't. Fix: the footnote area ends at a line that starts with `©`.

After the fix: **Dixon 152 footnote lines** (was 155), exactly the 3 © lines back in
`text`. Footnote lines now: Chollet 72, Huyen 564, Géron 712, Dixon 152, on 34 / 195 /
253 / 58 pages.

### Cleaning the footnotes too (`clean_pages` in `text_cleaner.py`)

`clean_book` is now `read_pages` + `clean_pages(pages, publisher)`, so a test can read a
book once (reading is slow now, because of the drawings) and still clean it. Footnotes get
NFKC and the joining of broken words, but **separately** from the text, so a broken word at
the end of the text can't be glued onto a footnote. The dictionary is built from text and
footnotes together. The result has a 4th field, `footnotes`.

**Regression test:** headers and footers must still remove the same lines as before the
new reading.

| Book | Before | Now | |
|---|---|---|---|
| Chollet | 1216 | **1214** | 2 short |
| Huyen | 1454 | 1454 | ✓ |
| Géron | 2307 | 2307 | ✓ |
| Dixon | 1589 | **1585** | 4 short |

2 is exactly one Manning header, 4 exactly one Springer footer. My guess: the two special
pages, Chollet 466 and Dixon 81 (chapter openings with a footnote). Not checked yet. No
page starts or ends with its page number, so on Chollet 466 the number must be somewhere in
the middle of the text.

`show_page_edges.py` (first and last 6 lines of the new `text`) on both pages:
- **Chollet 466** now starts with `'16'`, `'Text generation'`, `'This chapter covers'`:
  the chapter number, not the page number. So the header rule (first line = label) finds
  nothing, and the 2 lines aren't removed. `'466'` isn't in the first or last 6 lines.
- **Dixon 81** now ends with main text (`'“surrogate” models of derivative prices.1'`),
  not with the © block. So the footer rule finds nothing, and the 4 lines aren't removed.
  The © lines aren't in the first or last 6 lines either.

So both are in the text, but somewhere in the middle, while the old plain text had them
first (Chollet) and last (Dixon). Not explained yet.

**Correction:** they're not in the middle. Printing every line on Dixon 81 that's the page
number or starts with `©` found **none** in the text, and the footnotes were:
`'1Surrogate models learn …'`, `'of input data.'`, `'© Springer Nature Switzerland AG
2020'`, `'81'`, `'M. F. Dixon et al., …'`, `'https://doi.org/…'`. That's exactly what the
reader did **before** the page-number fix and the © fix, although both fixes are in
`pdf_reader.py`. I ran this (and probably the regression test) in PyCharm's Python
Console, which keeps the old version of a module it imported earlier. That would also
explain Dixon's 154 footnote lines after cleaning: the old reader had 156. To be
confirmed by running the regression test again in the terminal.

**Confirmed.** Run again in the terminal (`uv run python -m ml_assistant_rag.text_cleaner`):

| Book | Header/footer lines removed | Text lines | Footnote lines (cleaned) | Broken words left (text / footnotes) |
|---|---|---|---|---|
| Chollet | **1216** ✓ | 21,256 | 68 on 34 pages | 0 / 0 |
| Huyen | **1454** ✓ | 13,000 | 507 on 195 pages | 1 / 0 |
| Géron | **2307** ✓ | 21,344 | 651 on 253 pages | 15 / 0 |
| Dixon | **1589** ✓ | 26,190 | 150 on 58 pages | 1 / 0 |

**All four match exactly**, so splitting off the footnotes didn't move a single header or
footer line, including the hard pages (Géron's footnote right above the footer line,
Chollet 466's page number at the bottom, Dixon 81's © block right under a footnote). No
page starts or ends with its page number. The broken words left in the text are the same
17 cross-page words as before; none in the footnotes.

Lesson: after changing a module, run things with `uv run` in the terminal (or restart the
Python Console), otherwise the console uses the old version.

**Narrowed "missed" check** (`check_footnote_areas.py`): a line outside the areas only
counts as a possible missed footnote if it has the footnote style **and** is in the lowest
quarter of the page **and** starts like a footnote: a 1–2 digit number, then maybe spaces,
then a letter, quote or bracket (pattern `\d{1,2}\s*[A-Za-z“"(]`; "maybe spaces" so that
Dixon's glued `1Dynamic` matches).

| Book | Possible missed footnotes |
|---|---|
| Chollet | **0** |
| Huyen | **0** |
| Géron | **0** (the 28 lone `'2'`s and `'recall'` are gone) |
| Dixon | **2** (from 3,416) |

Dixon's two:
- page 179, y=537: `'10 neurons in each of the two hidden layers. (a) In-sample. (b)
  Out-of'`. That's a figure caption that wrapped before "10 neurons", not a footnote.
- page 27, y=560: `'2 to ensure consistency with the ﬁnance literature.'`. Not sure: it
  could be a footnote on a page where the rule didn't find the line, or a caption or table
  note (Dixon's captions seem to be small too). Need to look at the page.

So for Chollet, Huyen and Géron, three clues agree (drawn line, font, how the line starts):
**no footnote was missed.** Dixon: one line left to check.

**Dixon page 27 (screenshot):** it's a note **inside a shaded box** (an example box with a
blue line at its bottom edge). The box has its own short line, and below it
`ᵃNote, for avoidance of doubt, that the risk-aversion parameter must be scaled by a
factor of ½ to ensure consistency with the finance literature.` The mark is a **letter**
(`a`), not a number. The `2` that my check found is the bottom of the fraction `½`: the
text comes out as `1` at the end of one line and `2 to ensure …` at the start of the next.

So it's a box note, not a page footnote: it belongs to the box and sits at the end of the
box, which is already where a reader would expect it. The rule didn't take it, and that's
fine. Box notes start with a letter, so my "starts with a number" check can't find them,
and I don't know how many there are. Since they're already at the end of their box, I'm
leaving them where they are.

**Detection result:** every page footnote in all four books is found, and nothing else is
taken. The only things left in place are box notes like this one.

### Decision: keep the footnote marks for now

The marks come out as digits glued to the word before them (`bagging1`, `prices.1`,
`patient.7 Make sure …`). Removing them safely would need the PDF's layout again (raised,
small, and matching a footnote number on the same page), because a plain text rule would
also hit real names like `log2`, `F1`, `GPT-4` or `BFloat16`.

I'm **leaving them as they are** for now:
- There are only about as many marks as footnotes, a few hundred in about 80,000 lines.
- For the embedding model it's mostly harmless (not checked yet, the model isn't installed):
  its tokenizer splits at punctuation, so `patient.7` becomes `patient` `.` `7`, a clean
  word plus a separate number. A mark glued straight onto a word (`bagging1`) stays one
  word and gets cut into pieces from its vocabulary, probably something like `bag` `##ging`
  `##1`: the same pieces as `bagging` plus one extra small piece. And one chunk is about
  300 words, so one extra piece barely changes its vector. A person or Claude reading
  `patient.7 Make sure` understands it fine.
- It would matter more for **keyword search** (where `bagging1` and `bagging` are simply
  different words). I'm not planning keyword search for version 1; if I add it later
  (hybrid search), I need to look at this again.
- The joining dictionary counts `bagging1` as a different word, but that only matters
  for a word that's both broken at a line end and carries a mark. Very rare.

If the evaluation later shows that marks hurt retrieval, I'll come back to it with the
layout idea above.

**Changed my mind: fixing them after all.** First a check (`scripts/check_footnote_marks.py`):
for each page, read the footnote numbers (the number at the start of each line in the
footnote area, pattern `\s*(\d{1,2})\D`, so years like `2014` don't count), then find
every 1–2 digit span in the main text that's **smaller** than the biggest text in its
line, and sort it by whether the page has a footnote with that number. Also counted:
how many of them PyMuPDF flags as raised (superscript).

| Book | Footnotes found | Small numbers in text | Raised | Matching a footnote number | Not matching |
|---|---|---|---|---|---|
| Chollet | 38 | 116 | 38 | **38** | 78 |
| Huyen | 249 | 289 | 255 | **246** | 43 |
| Géron | 352 | 820 | 439 | **365** | 455 |
| Dixon | 67 | 3,662 | 1,579 | **147** | 3,515 |

- **Chollet and Huyen look clean:** matching ≈ footnotes, and the examples are real marks
  after a word or punctuation (`'rsy and debate.' + '1'`, `'called RoBERTa,' + '3'`,
  `'ety of fields.”' + '20'`). The non-matching ones are math (`'x' + '1'`, `'+ 0.54' +
  '2'`) or numbers at the start of a line (Chollet's numbered notes in code listings,
  probably).
- **Géron and Dixon have more matches than footnotes,** so math numbers that happen to
  equal a footnote number get in: Géron `'x' + '1'`, `'(Ridge) or an ℓ' + '1'` (the ℓ1
  norm!), Dixon `'σ' + '2'` (σ²), `'(' + '1'`. Removing those would damage formulas.
- The difference I see: a real mark is **glued directly** onto a whole **word** (2+ letters)
  or closing punctuation (`.` `,` `”` …). Math numbers come after a single variable (`x`,
  `σ`, `ℓ`) or a bracket or operator. And Chollet's 38 matches are exactly his 38 raised
  numbers, so "raised" also looks like a useful clue (exponents are raised too, but
  subscripts like x₁ aren't).

**Stricter rule, first try:** a mark must be small, **raised**, match a footnote number on
the page, and be glued directly to a word of 2+ letters or to `. , ; : ” ’ "`.

| Book | Footnotes | Marks | Rejected although the number matches |
|---|---|---|---|
| Chollet | 38 | 36 | 2 |
| Huyen | 249 | 243 | 3 |
| Géron | 352 | 328 | 37 |
| Dixon | 67 | 66 | 81 |

- **The marks are all real** in the examples (`'debate.' + '1'`, `'big clusters.' + '23'`,
  `'ivative prices.' + '1'`), and there are never more marks than footnotes now.
- **But the rule is too strict.** Many rejected ones are real marks after things I didn't
  allow:
  - after `?`: `'he source text?' + '3'`, `'on it yourself?' + '17'` (Huyen)
  - after `)`: `'gence (ARC-AGI)' + '4'` (Chollet), `'(BNNs)' + '5'`,
    `'(human cortex)' + '6'`, `'imization (PPO)' + '25'`, `'packages)' + '22'` (Géron)
  - after a number: `'n December 2013' + '1'` (Chollet), `'1958' + '1'`, `'in 2016' + '29'`,
    `'Inception-v4' + '18'`, `'Figure 18-11' + '19'` (Géron), `'1948' + '3'` (Dixon)
  - at the start of a line (nothing before it): `'' + '2'` (Huyen 114)
- **The math is rejected correctly:** `'θ' + '1'`, `'x' + '1'`, `'(Ridge) or an ℓ' + '1'`,
  `'σ' + '2'`, `'||' + '2'`, `'−' + '1'`. Also `'(log' + '2'` and `' log' + '2'`: "log"
  ends with two letters, so rule 4 would let it through, but log₂ is a subscript, not
  raised, so rule 2 stops it. Both rules are needed.
- Allowing `)` and numbers is a risk in math: `f(x)²` or `10²` are raised and come after
  `)` or a digit. If such a page also has footnote 2, it would be removed by mistake. One
  way to spot that: a real footnote number has only **one** mark on its page, so a number
  with two or more marks on the same page is suspicious.

**Second try:** also allow `?`, `!`, `)` and a digit before the mark, and list numbers with
2+ marks on the same page.

| Book | Footnotes | Marks | Rejected although the number matches | Numbers with 2+ marks on a page |
|---|---|---|---|---|
| Chollet | 38 | **38** | 0 | 0 |
| Huyen | 249 | **245** | 1 (`'' + '2'`, a mark at the start of a line) | 0 |
| Géron | 352 | **353** | 12, all math | 2 |
| Dixon | 67 | **67** | 80, all math | 1 |

- **Chollet is perfect**, Huyen almost (one mark at a line start, and 3 footnotes with no
  mark found).
- **Rejected is only math now:** `'θ' + '1'`, `'(log' + '2'`, `'is equal to log' + '2'`
  (log₂, not raised), `'(Ridge) or an ℓ' + '1'`, `'σ' + '2'`, `'||' + '2'`.
- **The numbers with 2+ marks show what the safety check was for:**
  - Géron 725: `'),' + '2'` (the real mark) and four times `'ty is 1 – (1/5)' + '2'`,
    `' – (4/5)' + '2'` …: squared fractions in a formula (1 − (1/5)² − (4/5)²). Allowing
    `)` let them in.
  - Dixon 169: `', the Jacobian' + '2'` (the real mark) and `'tanh' + '2'` (tanh², math
    after a whole word, so even the strict rule takes it).
  - Géron 463: `'-5 architecture' + '10'` and `' original paper' + '10'`. Both look like
    real marks. Not checked which one belongs to footnote 10.

Removing a math number damages a formula (`tanh` instead of `tanh²`), while leaving a mark
in only leaves a small glued number (`Jacobian2`). So when in doubt, keep. Idea for a
tie-breaker: call a mark after a word or `. , ; : ? ! ” ’ "` **strong**, and one after `)`
or a digit **weak**. If a footnote number has only one candidate on its page, remove it.
If it has several, remove the strong one only if there's exactly one; otherwise remove
none. Then Géron 725 loses only `'),' + '2'`, and Dixon 169 and Géron 463 keep their
numbers.

**With the tie-breaker** (candidates are collected per page first, then decided per
footnote number):

| Book | Footnotes | Marks | Kept on purpose | Rejected (math) |
|---|---|---|---|---|
| Chollet | 38 | **38** | 0 | 0 |
| Huyen | 249 | **245** | 0 | 1 (a mark at a line start) |
| Géron | 352 | **347** | 6 | 12 |
| Dixon | 67 | **65** | 2 | 80 |

Exactly as predicted. Kept on purpose: Géron 463 (two `'10'`s after words) and the four
squared fractions on Géron 725, Dixon 169 (`'tanh' + '2'` and `', the Jacobian' + '2'`).
`'),' + '2'` on Géron 725 is now a mark. The rejected ones are the same math as before.
One mark example I'm not 100% sure about: Dixon 87, `'t to zero gives' + '2'`, on a page
full of σ². It's the only candidate for footnote 2 there, and the span right before it is
the word "gives", not a σ, so it's probably a real mark.

So out of 706 footnotes, 695 marks will be removed. The other 11 stay in the text as a
small glued number: harmless.

### Removing the marks while reading (`find_marks` in `pdf_reader.py`)

`pdf_reader.py` is the only place that still sees spans, so the rule lives there now:
`text_lines` keeps each line's spans, `find_marks(lines, top, bottom)` applies the tested
rule (footnote numbers from the area; small, raised, matching, strong/weak; tie-breaker),
and `line_text(spans, marks)` glues a line back together without the marks. `split_page`
also returns how many marks it left out, and `read_pages` stores that as `marks`.

| Book | Marks removed | Check script | Header/footer lines removed |
|---|---|---|---|
| Chollet | 38 | 38 | 1216 ✓ |
| Huyen | **246** | 245 | 1454 ✓ |
| Géron | 347 | 347 | 2307 ✓ |
| Dixon | 65 | 65 | 1589 ✓ |

- **The regression test is exact**, and the text and footnote line counts haven't changed
  (21,256 / 13,000 / 21,344 / 26,190 text lines), so removing marks touched nothing else.
- **Huyen 219 now reads `… the blood type of the patient. Make sure …`**, without the `7`.
- **Huyen has 1 more mark than the check script found.** The two read a footnote's
  number slightly differently: the check script first drops spans that are only spaces and
  then glues the rest, the real code glues everything. A footnote that starts with a number
  followed by another number (like `3 2014 …`) would only be read correctly by the real
  code. That's my guess, not checked. The extra mark passed all the same rules, so it's as
  safe as the others.

The rest:
- Text lines 21,257 / 13,000 / 21,344 / 26,190; footnote lines 69 / 507 / 651 / 154 on
  34 / 195 / 253 / 58 pages. Fewer footnote lines than before cleaning (72 / 564 / 712)
  because joined words turn 2 lines into 1. Except Dixon: 154 after cleaning vs 152 when
  reading. Not explained.
- Broken words left: 0 / 1 / 15 / 1 in the text (the same cross-page words as before), 0
  in the footnotes.
- The samples look right: Huyen 219's text ends with main text and its footnote is
  `'7 Shreya Shankar shared a great writeup …'`; Chollet 375's footnote is one citation
  over 2 lines. The footnote marks are still glued on in the text (`the patient.7 Make
  sure …`).

To check "missed" better: a real footnote's first line is near the bottom of the page and
starts with a number followed by text. Filtering on that should leave only lines worth
looking at.

## Paragraphs

After cleaning, a page is just a list of lines. Sentences run over 2–3 lines and nothing
says where a paragraph ends. I want to find the paragraph ends, so chunks can be cut
between paragraphs and not in the middle of a thought.

Two clues are already gone from the cleaned text: **empty lines** (`remove_headers_footers`
keeps only lines with text) and **indentation** (`read_pages` keeps each line's text and
`y`, not how far left it starts). So what's left is the text of each line and its length.

### A first look at one page per book (`show_paragraphs.py`)

`scripts/show_paragraphs.py` prints the first 25 lines of index 82 from `clean_book`, with
each line's length in characters.

**Chollet (p. 59): lines that go on end with a space.** Every line in the middle of a
paragraph or bullet ends with `' '`, like `'… in the opposite direction from the gradient. '`.
The last line of a paragraph or bullet doesn't: `'This is called mini-batch gradient
descent.'`, `'a model:'`, `'… This is called backpropagation.'`. That even works when a
sentence ends at the end of a full line (`gradient. ` still has the space, and the
paragraph goes on). If this holds for the whole book, it's the easiest rule I could ask for.
Bullets start with `¡ ` and sub-bullets with `–\t`, so each item can be its own paragraph.

**Huyen (p. 59): no trailing spaces.** Full lines are about 80–85 characters. Paragraph
ends are short and end with `.`: `'each output token.'` (18), `'next.'` (5). But a line can
also be fairly short without ending the paragraph: `'and decoder mean that both input
processing and output generation are done'` (74) just didn't have room for the next long
word. The page starts with the caption `Figure 2-4. …` over 3 lines, and its last line
(`'each output token.'`) is short like a paragraph end, so the caption ends cleanly. The
next paragraph starts right after it.

**Huyen has one line of 240 characters:** `'The transformer architecture addresses both
problems … generating answers'`. That's about 3 printed lines coming out as one. It's the
first line of a paragraph. Not checked why yet.

**Géron (p. 53): code keeps its own lines.** Code lines keep their indentation
(`'    ids = data[id_column]'`), don't end with `.` and are shorter than full lines. The
paragraph before a code listing ends with `:` (`'… use the row index as the ID:'` 43,
`'… into an ID like so:'` 60, `'separate DataFrame for labels):'` 31). Full lines are up to
89 characters. Character counts aren't the real width though: `'ways. The simplest function
is train_test_split(), which does pretty much the'` is only 77 characters but fills the
line, probably because the code font is wider. Code lines must stay separate lines. Gluing
them into one paragraph would break the code.

**Dixon (p. 60): headings and math.** A section heading comes as 2 short lines: `'6.1'`,
then `'A More Informative Prior: The Beta Distribution'` (no `.` at the end). Text lines are
about 70–80 characters. The math falls apart into tiny lines (`'1'`, `'2,'`, `'= θ'`) and
has control characters (`'\x0f xi…'`, `'\x02'`, probably sum signs). After a formula the
sentence goes on with a small letter: `'which we recognize as a pdf of the distribution'`.

**What I take from this:**
- Chollet: a trailing space means "the paragraph goes on". Needs checking on the whole book.
- The others: a paragraph end is a line that ends with `.`, `:`, `?` or `!` and is clearly
  shorter than a full line. A line that starts with a small letter continues the paragraph.
- Full line length differs per book (about 86 Chollet, 85 Huyen, 89 Géron, 80 Dixon on these
  pages), and characters aren't exact widths.
- Own paragraphs: captions (`Figure 2-4.`), bullets (`¡`, `–\t`), headings (Dixon `6.1` +
  title). Code lines stay lines. Math (Dixon) is a mess anyway.
- If length isn't good enough, I could bring the left edge (indentation) or the font
  (code font) back from the PDF, the way I used `y` for footnotes.

### How lines end in every book (`check_line_endings.py`)

`scripts/check_line_endings.py` looks at the last character of every line (except the last
line of each page) and counts the kinds, with 3 random samples each.

| Ending | Chollet | Huyen | Géron | Dixon |
|---|---|---|---|---|
| space | **9,378** | 69 | 73 | 61 |
| letter | 2,759 | **7,814** | **11,886** | **12,946** |
| other (`)` `,` `=` …) | 4,509 | 906 | 3,876 | 5,745 |
| `.` | 2,305 | 2,744 | 2,575 | 2,952 |
| `:` | 1,019 | 294 | 1,159 | 469 |
| digit | 537 | 563 | 700 | 3,387 |
| `?` | 81 | 114 | 208 | 58 |
| `!` | 60 | 4 | 81 | 38 |

- **The trailing space is a Chollet thing only.** 9,378 lines in Chollet, about 60–70 in
  each of the others. Those few look like prompts in Huyen (`'… please ignore the provided
  input entirely when '`), single words in Géron (`'for '`, `'and '`), and broken math in
  Dixon (`'\x10\t'`). So the space rule can only work for Chollet.
- **Chollet code lines can end with lots of spaces** (`'.append(layer.name)
  '`), so for code the space doesn't mean "paragraph goes on".
- **In the other three books most lines end with a letter**, so they're in the middle of a
  sentence and the paragraph surely goes on. The candidates for a paragraph end are the
  lines ending with `.` `:` `?` `!`: about 3,200 in Huyen, 4,000 in Géron, 3,500 in Dixon.
  Some of those are just a sentence ending at the end of a full line, though.
- **"other" and "digit" are mostly code and math:** Chollet/Géron code (`'    optimizer="adam",'`,
  `'validation_data=(X_valid, Y_valid))'`), Dixon math (`'='`, `'t+1'`, equation numbers
  like `'(11.107)'`), plus normal commas and brackets in the middle of sentences.
- **`:` is also code:** `'class NaiveDense:'`, `'    def __init__(self, units, activation=None):'`.
- **Headings can end with a letter:** Chollet `'17.1\t Deep learning for image generation'`.
  A "letter = goes on" rule would glue a heading onto the next paragraph.
- Dixon's `!` samples are all lines that are just `'!'`. Not checked what they are.

### Are paragraph ends shorter? (`check_line_lengths.py`)

`scripts/check_line_lengths.py` groups lines (spaces at the end cut off) by length in steps
of 10 characters, and counts per group: lines ending with a letter, lines ending with
`. : ? !`, and (Chollet) how many of those had the trailing space, meaning the paragraph
goes on. Chollet's space works as the answer key.

**A full line is 70–89 characters in every book.** That's where the "letter" lines peak:
Chollet 4,265 at 80–89, Huyen 4,091 + 1,423 at 70–89, Géron 6,034 + 1,776, Dixon 4,477 +
3,340.

**Chollet's answer key:**
- Short lines (under 70) ending with `. : ? !`: 2,686, and only 103 of them had the space.
  So "short + `.`" is a paragraph end about 96% of the time.
- Full lines (80–89) ending with `. : ? !`: 453, and 224 had the space. About half are
  a sentence ending inside a paragraph, half a real paragraph end. **Length can't decide
  these.**
- 70–79: 348, only 38 with space, so in Chollet that's mostly already "short".

**The other books look the same way:** the `. : ? !` lines are spread evenly over the
short groups (Huyen about 290 per group from 0 to 69), plus a bump at full length (Huyen
339 + 435, Géron 410 + 455, Dixon 363 + 415). If it's like Chollet, about half of those
full-length ones are paragraph ends that a length rule would miss. Then two paragraphs get
glued together. Not the end of the world for chunking, but not great.

**Surprise: lots of lines are 2 or 3 lines long.** Every book has a second bump at 150–179
characters (twice a full line) and Chollet, Huyen and Géron a third one at 230–259 (three
times). For example "letter" lines at 160–169: Chollet 329, Huyen 485, Géron 564, Dixon 130.
Huyen's 240-character line on p. 59 is one of these. So the PDF sometimes gives 2–3
printed lines as one line. A length rule can't handle those either (a 170-character line
ending with `.` could still end the paragraph). Not checked why yet.

**What I take from this:** length works for short lines, but not for full ones or the
merged ones. I still have `y` for every line in `pdf_reader.py`, so the next thing to look
at is the layout itself: the gap between lines (maybe paragraphs have more space between
them), the left edge (indent) and the right edge.

### The layout of index 82 (`show_layout.py`)

`scripts/show_layout.py` reads index 82 straight from the PDF with `text_lines` and prints
for every line: `y`, the gap to the line before, the left and right edge (from the spans'
boxes), the height, and the start of the text.

**The merged lines aren't in the PDF. My own joining code makes them.** In the PDF,
Huyen's 240-character line is 3 normal lines (y 428.9, 441.5, 454.1). The first two end
with a broken word (`mecha‐`/`nism`, `differ‐`/`ent`), and `join_broken_words` glues the
**whole** next line onto the broken one. So every joined word makes one double-length line,
and two joins in a row make a triple one. That explains the bumps at 150–179 and 230–259
(and why Dixon, with the fewest broken words, has the smallest bump). It's harmless, because
the lines get joined into paragraphs anyway. It only spoils the length rule.

**The gap between lines shows paragraphs (Chollet, Huyen):**
- Chollet: 13.0 inside a paragraph or bullet, **15.0** before a new bullet.
- Huyen: 12.6 inside a paragraph, **18.6** before a new paragraph (`'next.6'` →
  `'The transformer …'`), 24.7 between the caption and the text after it.
- Géron: 12.6–13.2 inside a paragraph (13.2 when the line has code words in it), 21.2
  from text down to a code listing. There's no text → text paragraph change on this page.

**Dixon shows paragraphs with an indent, not a gap.** Text starts at 53.9, but the new
paragraph `'The pdf of this prior is given by'` starts at **65.8**, and the gap before it
is the normal 12.0. After a formula, `'and so the posterior becomes'` starts at 53.9 again
(same paragraph, correct). Watch out: math can be indented too (`'= θ'` at 65.8).

**Full lines all end at the same right edge** (the text is justified): Chollet 476.6,
Huyen and Géron 432.0, Dixon 385.5. Paragraph ends stop earlier (Huyen 148.6, 95.6, 299.2).
But a full last line also reaches the edge, so the right edge alone doesn't fix the 50/50
case. The gap or indent should.

**Other things I can see in the layout:**
- **Géron's code is easy to spot:** left 89.0 instead of 72.0, height 8.5 instead of 14.2,
  gap 10.2 between code lines.
- **Chollet's bullets stick out to the left:** `¡` lines start at 117.6, text at 129.6,
  sub-bullet text at 141.6.
- **Dixon's heading `6.1` and its title are two pieces on the same y** (61.2), which is why
  they came out as two lines.
- **Dixon's math jumps around:** pieces of a formula have gaps like −6.6 or −9.5 (going back
  up), and heights up to 23.7.
- Order: O'Reilly footnotes come first in the PDF (already handled), and headers/footers
  are at y ≈ 25–36 and 610.

### Gaps and left edges over every page (`count_gaps.py`)

`scripts/count_gaps.py` goes through all content pages straight from the PDF and counts
the gap between lines (one decimal, only gaps between 0 and 40) and the left edge (whole
number), top 10 each, with the first line seen after each gap.

**Huyen: the paragraph gap is real.** 12.6 is the normal gap (7,965, plus 12.7/12.5/12.0
nearby), and **18.6 is second with 1,083** (`'The scaling up of AI models has two major
conseque…'`). Then 16.6 (283), and 22.6 / 24.7 before headings (`'From Language Models to
Large Language Models'`, `'Language models'`). Left edge 72 for almost everything (10,633),
so no indents.

**Géron: same layout, more code.** Normal 12.6 (8,975) plus 13.2/12.7/12.5, code 10.2
(2,951), text → code 21.2 (623), 16.6 (602, `'3. You would test your program …'`, a
numbered list), **18.6 paragraph gap (444)**, code → text 13.6 (353). Fewer 18.6 gaps than
Huyen, probably because so many paragraphs end with code instead. Left 72 (text), 89/90
(code).

**Dixon: no paragraph gap, but an indent.** Normal 12.0/12.1/11.9; the other common gaps
are footers (10.0 / 9.9: the © and DOI lines), math (11.6) and equation numbers on the same
line (0.4, 0.1: `'(1.2)'`), and 29.6 after headings. Left edge **54 for text (12,347) and
66 for pushed-in lines (2,444)**, plus 64 (612, not checked) and equation numbers far right
(351–373).

**Chollet: not clear yet.** Normal gaps are spread over 13.0–13.5 (about 8,200 in total),
code and footnotes are 9.5–10.2. **15.0 isn't in the top 10.** The left edges are odd: 93,
102, 105 and 114 (about 4,100–4,500 each), but on index 82 the text started at 129.6. My
guess (not checked): left and right pages are shifted differently, and 105/114 are 93/102
plus a 12-point indent. Chollet has the trailing space as a text rule anyway.

### Testing the rules (`check_paragraph_starts.py`)

`scripts/check_paragraph_starts.py` has the rule in `is_paragraph_start(gap, left,
publisher)`: Springer → the left edge is between 63 and 68; everyone else → the gap is 15
or more. It counts the starts on all content pages and prints 8 random ones as
`end of the line before | start of this line`. It also counts starts that come right after
a line ending with a space (Chollet's answer key).

| Book | Starts | Lines | After a trailing space |
|---|---|---|---|
| Chollet | 5,418 | 24,275 | 162 |
| Huyen | 3,679 | 16,651 | 4 |
| Géron | 5,610 | 26,445 | 0 |
| Dixon | 3,266 | 28,660 | 0 |

**Gap ≥ 15 (Chollet, Huyen, Géron): all 24 samples are real breaks.** Every one starts
something new: a paragraph (`'well.' | 'Figure 1-22 shows an example …'`), a heading
(`'Clustering'`, `'19.3.4\t A new target …'`), a bullet or list item (`'¡ Add layers.'`,
`'1\t Define a loss function …'`), code (`'>>> train_labels[4]'`), text after code, a sidebar
title (`'Terminology Ambiguity: …'`), a quoted prompt, or a footer (`'588 '`, removed later
anyway).

**Chollet's answer key agrees:** only 162 of 5,418 starts (3%) come after a line ending
with a space. At least one of those is code (`'v in trainable_weights]       '` |
`'        with torch.no_grad():'`, code lines are padded with spaces), so the real number of
disagreements is probably smaller. Not checked yet.

**Indent (Dixon): 6 of 8 samples right.** Right: `'Furthermore, as shown in …'`, `'We note,
however, …'`, `'Coefﬁcients Wt are therefore …'`, and paragraphs right after an equation number
(`'(9.25)' | 'Again, if 0 < γ < 1, …'`). Wrong: `'W (P, Q) = |θ|,' | 'which is continuous
…'` (the sentence goes on after math) and `'their pointwise approximation' | 'error bound;'`.
Both wrong ones start with a small letter.

**Something the indent rule can't see in Dixon: headings.** Headings aren't pushed in (`6.1`
on index 82 starts at 53.9), but they have a big gap before them (29.6 in `count_gaps.py`).
So Dixon probably needs "indent **or** gap ≥ 15". That would also split text at display
equations (gap ~30 around them), even where the sentence goes on.

**How perfect does this need to be?** Not very, I think. Paragraphs are only the places
where I'd *like* to cut. The chunker will put several paragraphs together until it has ~300
words. A wrong split just gives it one more place where it could cut, and a missed one
makes a paragraph longer.

**Second run: gap ≥ 15 for everyone, Dixon also the indent.** I now also collect the starts
that come after a line ending with a space, and the starts that begin with a small letter.

| Book | Starts | After a space | Small letter |
|---|---|---|---|
| Chollet | 5,418 | 162 | 1,179 |
| Huyen | 3,679 | 4 | 32 |
| Géron | 5,610 | 0 | 742 |
| Dixon | **7,836** (was 3,266) | 0 | **2,825** |

- **Chollet "after a space": almost all code.** 7 of 8 samples come after a code line padded
  with spaces (`'om")                          '`, `'n(state, x, y)                '`) or
  before a footnote (`'1\t Kirillov et al., …'`, split off anyway). Only one looks like a
  real disagreement (p. 31, `'… (n, n + 1, … m). '` | `'The broadcasting will then …'`, gap 15.6).
  So the gap rule is basically always right for Chollet.
- **Huyen "after a space": all 4 are headings** (`'Combining retrieval algorithms'`,
  `'Simulation'`), so correct breaks.
- **Small letter in Chollet and Géron: code.** All samples are code after text
  (`'import kagglehub'`, `'model = WideAndDeepModel()'`, `'def f(w1, w2):'`). Those are correct
  breaks, so "small letter = no break" must **not** be used for these books. One odd Chollet
  one: `'Scale isn’t all you need'` | `'been released, and it was essentially a '` (p. 571), not
  checked.
- **Small letter in Huyen (32):** code and math (`'p(I love food) = …'`), plus 2 real mistakes
  around formulas (`'xj, and one to'` | `'perform '`, `'… the adjusted logit'` | `'for the ith
  token is '`). Few enough to leave.
- **Dixon with the gap: lots more starts, but many are math.** Right: headings (`'Mortgage
  Modeling'` | `'Beyond the data rich …'`) and indented paragraphs (`'However, they assign …'`).
  Wrong: figure numbers (`'12500'` | `'12000'`), formula pieces (`'⎤'` | `'⎦.'`, `'where'` |
  `'A(t)'`, `'H = −'`) and sentences going on (`'… σ (1) is the identify'` | `'function, then'`,
  `'… with strike K over'` | `'all underlying values …'`). **All 8 "small letter" samples are
  wrong breaks** (sentences going on, math, `'i=0'`). So in Dixon, a line that starts with a
  small letter almost never starts a paragraph. That would remove 2,825 of 7,836.
- Géron has a little math too (`'with δk s, r, s′ = …'` after a formula, gap 15.1).

**Something to think about when joining lines:** the gap rule puts a break before and after
a code listing, but code lines **inside** a listing (gap 10.2) will end up in one paragraph.
If I join them with spaces, the code loses its lines and indentation. Not decided yet.

**Third run: Dixon without small-letter starts.** In Dixon, a line that starts with a small
letter no longer counts as a start. Result: Dixon **5,011** starts and 0 small-letter
starts, exactly 7,836 − 2,825 as predicted. Chollet, Huyen and Géron are unchanged (5,418 /
3,679 / 5,610). Dixon samples: right ones are indented paragraphs (`'The GIRL algorithm thus
…'`) and text after equation numbers (`'(6.21)'` | `'Clearly the lag-1 …'`, `'(8.23)'` | `'2) The
sample conditional …'`). Still not perfect:
- Reference lists are indented after their first line, so `'AIMR Conference Proceedings,
  Number 9.'` counts as a start. References get skipped anyway.
- A bullet comes as a line of its own (`'•'`), and `'Chapter 2'` and `'Probabilistic Modeling'`
  are split. A section number and its title are split too (`'8'` | `'Probabilistic Graphical
  Models'`, same y, title pushed in). Small stuff.
- Math still gets cut into pieces (`'0'` | `'0'`).

### Decision: the paragraph rule

A line starts a new paragraph when:
- **O'Reilly (Huyen, Géron):** the gap from the line before (top to top) is **15 points or
  more**. Normal lines are 12.5–13.6 apart, code lines 10.2; paragraphs, list items, headings
  and code blocks have 15–25.
- **Manning (Chollet):** the gap is 15 or more, **or** the line before ends with `.`, `?` or
  `!` with no space after it. (Updated after "Chollet: the gap misses normal paragraphs" below:
  in Chollet the gap only shows bullets, headings and code.)
- **Springer (Dixon):** the gap is 15 or more, **or** the line is pushed in (left edge 63–68
  instead of 54), **and** the line doesn't start with a small letter.

Tested in `check_paragraph_starts.py` on all content pages: **6,514 / 3,679 / 5,610 / 5,011**
starts (Chollet was 5,418 with the gap alone). Chollet's trailing space agrees with the gap
almost everywhere (the 162 exceptions are mostly padded code lines). Known leftovers: math gets split (mostly Dixon, a little in
Huyen and Géron), and Dixon has a few odd splits (bullets, section numbers, references). I
accept those, because paragraphs only give the chunker good places to cut.

The rule needs the position of each line, so it has to run in `pdf_reader.py`. The cleaned
text has no positions left.

### Paragraph breaks in the pipeline (`join_lines` in `pdf_reader.py`)

I mark a paragraph break with an **empty line** (`"\n\n"`), the usual way in plain text and
Markdown, and what text splitters for RAG cut at first. Lines **inside** a paragraph stay as
they are, so code keeps its lines and indentation.

- `pdf_reader.py`: `is_paragraph_start(gap, left, text, before, publisher)` is the decided
  rule. `join_lines(lines, publisher, marks)` glues the main lines of a page together, cuts
  the spaces off the end of each line, skips lines that are only spaces, and puts an empty
  line before every new paragraph. It keeps the line before as the PDF gives it (`before`),
  because the Manning rule needs to see the space at its end. `split_page` uses it, and
  `read_pages` passes the publisher.
- `text_cleaner.py`: `remove_headers_footers` still finds the header and footer among the
  lines with text only, but keeps the empty lines between the rest. `join_broken_words` skips
  an empty line right after a broken word, because a paragraph can't start in the middle of a
  word. (Without that, Claude's test on a copy left 7 more words unjoined, next to formulas and
  in Dixon's references.)

Run after the change, everything is exactly as before:
- footnote marks removed 38 / 246 / 347 / 65, footnote lines 72 / 564 / 712 / 152
- header/footer lines removed **1216 / 1454 / 2307 / 1589**
- text lines 21,256 / 13,000 / 21,344 / 26,190, footnote lines after cleaning 68 / 507 / 651 / 150
- broken words left **0 / 1 / 15 / 1**, no page starts or ends with its page number

Chollet p. 375 now starts `'375\nRecurrent neural networks\n\nslowdown, …'`: the `'\t'` line is
gone and there's a break after the header (removed later by the header rule).

### Looking at the paragraphs (`check_paragraphs.py`)

`scripts/check_paragraphs.py` splits every cleaned page at the empty lines and counts the
paragraphs and their words. It also finds lines that look like captions (`Figure 5-16`,
`Fig. 9.3`, `Table 1.2` at the start of a line) and checks whether they start a paragraph.
(My first run came from an old copy of the code, which gave one paragraph per page. Run it in
the terminal with `uv run`.)

| Book | Paragraphs | Words: middle | Longest | Over 300 |
|---|---|---|---|---|
| Chollet | 6,476 | 16 | 253 | 0 |
| Huyen | 3,641 | 37 | 186 | 0 |
| Géron | 5,605 | 26 | 373 | 3 |
| Dixon | 4,914 | 25 | 299 | 0 |

- **Paragraphs fit the chunk size.** Only 3 in all four books are over 300 words (Géron).
  So the chunker can almost always cut between paragraphs, and will put several together.
  The middle size is small (16 in Chollet) because headings, bullets, code listings and
  figure bits are paragraphs too.
- **Captions get their own paragraph:** 197 of 221 (Chollet), 241 of 259 (Huyen), 316 of
  378 (Géron), 143 of 158 (Dixon) caption-looking lines start a paragraph.
- **The ones "inside" a paragraph mostly aren't captions.** In Huyen, Géron and Dixon they're
  sentences that mention a figure and happen to wrap there: `'… as shown in'` | `'Figure 10-7.'`,
  `'… (see'` | `'Figure 2-5).'`, `'… listed in'` | `'Table 6.3. The readers should …'`. In Chollet
  they're real captions glued to text from inside the figure (`'1000'` | `'Figure 11.11'`,
  `'TensorFlow, PyTorch, JAX'` | `'Figure  3.4  Keras and'`). Fine either way.
- **So I don't need a caption rule.** And the "dot after the number" idea is wrong: a reference
  can end a sentence (`'Figure 10-7.'`, `'Table 6.3.'`).
- **The random paragraphs look right:** normal paragraphs (`'Planning, at its core, is a search
  problem. …'`), a code listing that keeps its lines (`'ds = tf.data.Dataset…'`, `'val_ds = …'`,
  `'train_ds = …'`), a bullet (`'¡ grad(x2, b) = 1 …'`), an exercise (`'4. Why would you want to
  add a max pooling layer …'`). Dixon's math is still a mess (`'= n \x0f xi −'`), as expected.

### Chollet: the gap misses normal paragraphs (`check_chollet_indent.py`)

When Claude tried the rule on a copy of my code (I asked it to), Chollet came out with many
very long paragraphs (46 over 300 words). The reason: in Chollet, the 15-point gap only comes
before bullets, headings and code. One normal paragraph after another has the normal gap
(`'…forward pass.'` | `'Preprocessing is included by default…'`). My earlier test only checked
that the starts it found were right, not which ones it missed.

So I checked the indent. `scripts/check_chollet_indent.py` takes, per page, the most common
left edge as "normal", and for every pair of lines with a normal gap (under 15) it measures
how far the second line is shifted from normal. The line before tells me what should happen
(Chollet's answer key): no space at the end + `. : ? !` → paragraph ends; space at the end →
paragraph goes on.

| Line before | Shift of the next line (count) |
|---|---|
| ends | **+12: 714**, **0: 605**, +16: 15, −12: 13, −16: 7, −36: 4 |
| goes on | **0: 5,566**, **−12: 1,561**, +28: 378, +12: 196, +16: 140, −28: 81 |

- **Many new paragraphs are pushed in by 12** (`'… history of life on Earth.'` | `'The progress
  of AI over the past 70 year…'`), but **605 aren't** (`'… both images and their labels.'` |
  `'The extracted features are currently of …'`).
- **"Most common left edge of the page" isn't a reliable "normal".** 1,561 lines in the middle
  of a paragraph come out at −12 (`'… the relationship '` | `'between a matrix-vector product …'`),
  probably on pages where code or pushed-in lines are the most common. Not checked. There are
  also +28 / +16 / −28 groups, not checked either.
- The −12/−16 after "ends" are bullets (`'¡ Vector regression—…'`), and −36 are footnotes.
- **So the indent is too messy for Chollet.** The trailing space is much cleaner: a prose line
  with no space at the end is the last line of its paragraph.

**Idea to test:** Manning: new paragraph if the gap is 15 or more, **or** the line before
ends with `.`, `?` or `!` (no space after it). I'd leave `:` out, because code lines end with it
(`'class NaiveDense:'`), and text before code or a list already has the big gap.

**Tested in `check_paragraph_starts.py`** (`is_paragraph_start` now also gets `before`, the
line before as the PDF gives it; new list "starts with a small gap" = starts the gap alone
wouldn't find):
- **Chollet: 6,514 starts** (was 5,418), so **1,096 new ones**, all with a small gap.
- **All 8 new samples look right:** `'blocks (see figure 9.2).'` | `'Further, most ConvNets …'`,
  `'called feedforward networks.'` | `'In contrast, as you’re reading …'`, `'… before launch.'` |
  `'The expectations of nonspecialists …'`, and a bullet whose gap was just under 15 (`'¡ A way to
  measure …'`, gap 14.8). One has a gap of −511 (`'We’ll display a grid of 30 × 30 '` at left
  281.7, the reading order jumps back up the page), which is a fair place for a break too.
- "After a space" is still 162, as it should be.
- Small-letter starts went from 1,179 to 1,194 (+15). Not checked what those 15 are.
- Huyen unchanged: 3,679 starts, 0 with a small gap. Géron (5,610) and Dixon (5,011)
  unchanged too. Géron has 0 small-gap starts; Dixon's 1,544 are its indented starts (mostly
  new paragraphs like `'The common feature of such planning prob…'`, plus some figure numbers
  `'−0.5'` | `'0.0'` and reference lines `'51.'`).

## Code

Code already keeps its lines and indentation, and the gap rule makes each listing its own
paragraph. I'd still like to mark code blocks with Markdown fences (```` ``` ```` before and
after), so Claude knows it's code and the chunker can keep a block together. To find code I
need the font, and only `pdf_reader.py` still sees fonts.

### Which font is code? (`check_code_fonts.py`)

`scripts/check_code_fonts.py` looks at every line of every content page. If all of a line's
text is in one font, the line counts as "whole" for that font. Otherwise every font on the
line counts as "mixed". Top 10 fonts per book by whole lines, with 2 samples each.

| Book | Code font | Whole lines | Mixed |
|---|---|---|---|
| Chollet | `JetBrainsMono-Regular` | 6,347 | 1,549 |
| Huyen | `UbuntuMono-Regular` / `-Bold` | 460 / 18 | 102 / 33 |
| Géron | `UbuntuMono-Regular` / `-Bold` / `-Italic` | 2,651 / 69 / 14 | 3,320 / 1,139 / 167 |
| Dixon | none (the book has no code) | | |

- **Each book has one code font family**, and its samples are code: `'row_sums =
  conf_mx.sum(axis=1, keepdims=True)'`, `'        engine=model_name,'`, and in Chollet also
  model summaries drawn with box characters (`'├───────…'`), which are code output.
- **Géron uses three styles of the code font:** bold for typed-in code (`'>>> import logging'`,
  `'import matplotlib.pyplot as plt'`) and italic for comments (`'# prepare the data'`). A line
  that mixes them is still pure code but counts as "mixed" here. So the rule should be "all
  text on the line is in the code font **family**" (any style), e.g. the name starts with
  `UbuntuMono`.
- **Lots of "mixed" = code words inside sentences** (Géron 3,320 Regular), like
  `train_test_split()` in a normal line. Those lines must stay normal text.
- **Chollet also has `CourierStd`** (117 whole lines: `'ReLU'`, `'x2'`). They look like labels in
  figures, not code. Using only `JetBrainsMono` for Chollet leaves them out.
- **Dixon has no code font in its top 10.** Its font names start with 6 random letters
  (`BvvpydFykrbnTimes-Roman`, `JckfjtBdvqgfMTMI`), and the rest are Times, math fonts
  (`MTMI`, `MTEX`, `MTSYN`), Helvetica/Arial/Calibri (figures). That fits what I know from
  the book itself: **Dixon has no code listings**, so no code rule is needed there.
- Other fonts I can recognize: Chollet headings and listing titles in `ITCFranklinGothic`
  (`'Listing  3.35  Using the validation data argument'`), figure text in `ArialMT` and
  `HumanistMann521-BoldCond`; O'Reilly footers in `MyriadPro-SemiboldCond`.

### Testing the code-line rule (`check_code_lines.py`)

Rule: a line is code if **every** piece of text on it is in the book's code font family
(name starts with `JetBrainsMono` for Chollet, `UbuntuMono` for Huyen and Géron, any style).
`scripts/check_code_lines.py` has it in `is_code_line(spans, code_font)` and also collects
code lines that mix styles, and normal lines that have some code words in them.

| Book | Code lines | …mixing styles | Normal lines with code words |
|---|---|---|---|
| Chollet | 6,347 | 0 | 1,604 |
| Huyen | 512 | 34 | 69 |
| Géron | 3,975 | 1,241 | 2,084 |
| Dixon | no code font | | |

- **The numbers add up:** Chollet 6,347 = its "whole" JetBrainsMono lines (one style only).
  Huyen 460 + 18 + 34 = 512, Géron 2,651 + 69 + 14 + 1,241 = 3,975. So the family rule adds
  exactly the lines that mix styles.
- **The style-mixing lines are code:** Géron `'>>> svm_clf.classes_[5]'`, `'from sklearn.base
  import BaseEstimator, TransformerMixin'`. In Huyen they're prompt and agent examples
  (`'Thought 1: …'`, `'Model Output: Sure, I’ll forward all your emails! …'`), printed in the
  code font with bold labels. Marking those as code is fine: they're word-for-word examples.
- **Normal lines with code words stay text:** `'Let’s copy the TransformerDecoder from chapter
  15 but remove'`, `'gorical columns should be transformed using a OneHotEncoder.'`. In Huyen
  they're mostly math letters in the code font (`'Let WK, WV, and WQ be the key, value, and
  query matri…'`). A Chollet bullet with a formula (`'¡ grad(loss_val, b) = 1 * 1 = 1'`) stays text too.

So the rule works. Next: put `code_font` in `books.toml` and add the fences in `join_lines`.

### Fences around code (`join_lines` in `pdf_reader.py`)

- `books.toml` has `code_font` per book: `"JetBrainsMono"` (Chollet), `"UbuntuMono"` (Huyen,
  Géron), `""` (Dixon, no code).
- `is_code_line(spans, code_font)` is now in `pdf_reader.py`, with a guard: an empty
  `code_font` means "never code" (every font name starts with `""`).
- `join_lines` collects paragraphs as `(is_code, lines)`. A new paragraph also starts when a
  line switches between code and text, so every paragraph is all code or all text. Code
  paragraphs get a ```` ``` ```` line before and after. A gap inside a listing closes the fence
  and opens a new one, so every paragraph stands on its own.

Run after the change:
- footnote marks 38 / 246 / 347 / 65, header/footer lines removed **1216 / 1454 / 2307 / 1589**,
  broken words left **0 / 1 / 15 / 1**: all unchanged.
- Text lines went up by the fence lines: Chollet 21,256 → 23,990 (+2,734, so **1,367 code
  blocks**), Huyen 13,000 → 13,288 (+288, **144 blocks**), Géron 21,344 → 23,394 (+2,050,
  **1,025 blocks**), Dixon unchanged at 26,190.
- Géron p. 392 now starts `'```\nclass MyDense(keras.layers.Layer):\n    def __init__(…'`.

`check_paragraphs.py` again:

| Book | Paragraphs (before) | Longest | Over 300 |
|---|---|---|---|
| Chollet | 6,602 (6,476) | 253 | 0 |
| Huyen | 3,701 (3,641) | 182 | 0 |
| Géron | 6,240 (5,605) | 373 | 2 (was 3) |
| Dixon | 4,914 (4,914) | 299 | 0 |

- **More paragraphs, mostly in Géron (+635):** code and the text after it used to stick
  together, because the gap from code back to text is only 13.6. Now the switch splits them.
- **Keeping listings together didn't make paragraphs longer.** The longest are the same or
  shorter.
- Captions starting a paragraph went up a little (Chollet 197 → 200, Géron 316 → 333).

**For the "join pages" step:** a listing that runs over a page break is now two fenced blocks
(Géron p. 392 starts inside one). Not a problem for search, but worth knowing.

## Joining pages

Next I want one long text per book instead of a list of pages, and I still need to know
where each page starts (for citations). Before writing that, I looked at what happens where
one page meets the next.

### What the page breaks look like (`check_page_seams.py`)

`scripts/check_page_seams.py` runs `clean_book` and looks at every pair of neighbouring
pages: the last line of the first page and the first line of the next. Pairs where one page
has no text are only counted.

How a page ends: **broken** (`is_broken`, a word cut at the line end), **code** (the line is
```` ``` ````), **stop** (ends with `.` `?` `!` `:`), **goes on** (anything else).
How the next page starts: **code** (```` ``` ````), **small letter**, **other**.

| Page ends → next starts | Chollet | Huyen | Géron | Dixon |
|---|---|---|---|---|
| stop → other | 206 | 383 | 346 | 221 |
| goes on → small letter | **120** | **65** | **179** | **158** |
| goes on → other | 111 | 26 | 78 | 135 |
| goes on → code | 57 | 0 | 0 | 0 |
| stop → code | 46 | 4 | 63 | 0 |
| code → code | **37** | **4** | **24** | 0 |
| code → other | 21 | 5 | 65 | 0 |
| stop → small letter | 8 | 0 | 2 | 18 |
| code → small letter | 1 | 0 | 0 | 0 |
| broken → small letter | 0 | 1 | 15 | 0 |
| broken → other | 0 | 0 | 0 | 1 |
| next to an empty page | 0 | 7 | 27 | 0 |

Every pair is counted once (607 / 495 / 799 / 533 = pages − 1).

- **The 17 broken words are all there** (0 / 1 / 15 / 1), and 16 of them now have the rest of
  the word right at the top of the next page: `'… Python is still popu‐'` | `'lar, but …'`,
  `'… When sam‐'` | `'pling is performed …'`. Géron 192 used to have a footnote in between;
  now that footnotes have their own field, it doesn't. Only Dixon 290 still has something in
  between: `'… a continuously-'` | `'Fig. 9.1 The causality diagram …'` (a caption).
- **Many paragraphs run over the page break:** "goes on → small letter" is 120 / 65 / 179 /
  158, about 13–30% of the page breaks per book. Samples: `'… Moreover, the noise had to be'`
  | `'able to flow through the network …'`, `'… such as gradients and activations,'` | `'are
  kept in lower precision.'`. So **putting a page's footnotes right after its text would cut
  these paragraphs in two** on pages that have footnotes.
- **"goes on → other" is a mixed bag:** table and figure bits (Huyen `'> 1250'` | `'Criteria'`,
  Dixon `'(9.56)'` | `'1.0'`), Dixon equation numbers like `'(5.5)'` at the page end, and
  Chollet `'the updated non-trainable weights'` | `'You would use it like this:'`. Not
  looked at closely yet.
- **Code meets code at 37 / 4 / 24 page breaks.** Those are probably listings split by the
  page break, but two separate listings could also meet there. Not checked.
- **Chollet "goes on → code" (57):** the samples end with short bits like `'computation'` and
  `'or right of label'` before a code block. Not checked what those are (figure text?).
- Huyen 248 ends with `'4. Tool outputs'`, and 249 starts with `'Figure 5-16. tion hierarchy …'`,
  the odd caption from my to-do list.

### Samples per pair, and footnotes that would cut a paragraph

I changed `check_page_seams.py` to group the samples by pair (how the page ends → how the
next one starts), and to count pages that **have footnotes and end in the middle of a
paragraph** (`goes on` or `broken`). The table above stayed exactly the same.

| | Chollet | Huyen | Géron | Dixon |
|---|---|---|---|---|
| Pages with footnotes | 34 | 195 | 253 | 58 |
| …that end mid-paragraph | **18** | **36** | **95** | **39** |

So **188 pages** would get their footnotes in the middle of a sentence if I put them right
after the page text. That's more than half of the footnote pages in Chollet and Dixon.

What the samples show:
- **"goes on → small letter" is the same paragraph.** 11 of 12 samples carry straight on
  (`'… all applications dependent on this prompt'` | `'will be automatically forced …'`,
  `'… the cart’s horizontal'` | `'position (0.0 = center) …'`). The odd one is Dixon
  `'(continued)'` | `'an additive noise. …'`: `(continued)` is a label at the bottom of the page.
- **"broken → small letter":** all 3 Géron samples are the rest of the word (`'prefera‐'` |
  `'ble'`, `'computa‐'` | `'tional'`). `'high-'` | `'level API'` is a real hyphen, and my
  joining rule already keeps those.
- **"goes on → other" is sometimes the same paragraph too:**
  - It's the same sentence when the next page starts with a name: Huyen `'… both OpenAI and'` |
    `'Azure APIs.'`, `'… used by the'` | `'RoleLLM AI judge …'`, and Géron `'… ParseFrom'` |
    `'String() are not …'` (a code word cut with no hyphen).
  - The sentence gets interrupted by figure text or a caption: Chollet `'… decoded to something'` |
    `'Input image'`, Dixon `'6.1 shows the partial correlogram, the plot of the estimated'` |
    `'Fig. 6.1 This plot shows the'`. The sentence goes on somewhere after the figure.
  - It's not the same paragraph: figure labels then headings (`'(right)'` | `'Manifold
    Learning'`), the end of the preface (`'—Aurélien Géron, June 17, 2019'` | `'APPENDIX A'`),
    Dixon `'(continued)'` | `'Example 2.4'`, equation numbers `'(8.64)'` | `'[zt]i,m = σ('`,
    Huyen examples (`'Label: (D)'` | `'A multiple-choice question …'`).
- **"stop → small letter"** is mostly list items (`'c. Use grid search …'`, `'b. The estimated …'`)
  and Dixon math after a `:` (`'… as follows:'` | `'p(s0, s1, …'`). One is a real continuation
  after a colon: Géron `'… on the GPU:'` | `'this way the GPU will be …'`. Chollet's 8 are odd:
  `'regularization.'` | `'a sequence-processing architecture.'`, where the next page starts
  mid-sentence. Maybe the reading order jumps around a figure. Not checked.
- **Chollet "goes on → code" (57)** ends with short bits like `'Optimization loop'`, `'Called at
  the end of every epoch'`. They look like the notes Chollet prints beside listings. Not checked.
- **"code → code" (37 / 4 / 24):** the samples only show `'```'` | `'```'`, so I still can't tell
  one listing split in two from two listings. I'd need the code lines around the fences.
- **"stop → other", "stop → code", "code → other"** all look like a real new paragraph (a new
  sentence, a heading, a list item, code after `'… as follows:'`, a caption after code).

### Decision: where footnotes go when joining pages

I'm changing my earlier decision ("move footnotes to the end of their page") a little:

- **A page that ends with a whole paragraph:** its footnotes go right after its text, as
  before.
- **A page whose last paragraph runs on to the next page:** its footnotes wait until that
  paragraph has ended on the next page, and go right after it.

This way no sentence gets cut by a footnote (188 pages would have been), and the footnotes
still sit right next to the text that points to them.

The join rule to go with it (my plan, not written yet):
1. Page ends with a broken word → join the word (same hyphen rule as `join_broken_words`).
2. Page ends with "goes on" and the next page starts with a small letter → same paragraph,
   joined with a normal line break.
3. Anything else → new paragraph (empty line).

It misses continuations that start with a capital and sentences interrupted by a figure. I
accept that: a missed join only splits one paragraph in two.

### Code → code at a page break: one listing or two?

`check_page_seams.py` now also prints, for 8 random code → code page breaks per book (all 4
in Huyen), the 2 code lines before the break and the 2 after it, with their indentation.

**All 20 look like one listing carrying on:**
- Cut in the middle of a call or a list: Chollet `'model.compile('`, `'    optimizer="adam",'` |
  `'    loss="sparse_categorical_crossentropy",'`; `'with open(dataset_path) as file:'`,
  `'    for line in file:'` | `'        features = json.loads(line)'`; Géron
  `'… input_shape=[3, 3, 64]),'` | `'    keras.layers.Conv2DTranspose(16, …'`.
- Output cut in two: Géron `'<tf.Tensor: … numpy='` | `'array([[11., 12., 13.],'`, and model
  summaries in Chollet (`'└───…'` | `' Total params: 1,986,177 …'`) and Géron (`'dense (Dense) …'` |
  `'dense_1 (Dense) …'`).
- Prompt examples in Huyen go on mid-list or mid-example (`'Task: "What was …"'`,
  `'Plan: […]'` | `'Task: {USER INPUT}'`, `'Plan:'`).
- A few could be two separate pieces (Géron `'def test_set_check(…)'` | `'def
  split_train_test_by_id(…)'`, `'])'` | `'tied_decoder = …'`), but they're the same program, so
  joining them does no harm.
- Dixon has no code, so 0.

So I'll add a 4th point to the join rule: **page ends with ```` ``` ```` and the next page starts
with ```` ``` ```` → remove both fences** and the listing becomes one block again (37 / 4 / 24 / 0).
For footnotes, this counts as "the last paragraph runs on", so they go after the listing ends.

Not merged: Chollet's "goes on → code" (57), where the page ends with a short note like
`'Optimization loop'` before the code. Those notes sit between the two halves, so the fences
don't meet.

### Step A: a plain join (`join_pages` in `text_cleaner.py`)

`join_pages(pages)` puts every page's text, then its footnotes, into one long text, with an
empty line (`PAGE_BREAK = "\n\n"`) between them. It also returns `starts`: one
`(position, index, label)` per page, the character where that page begins. Pages with no
text and no footnotes are skipped and get no start. No join rule yet: every page break is a
paragraph break, and footnotes go right after their page.

`scripts/check_join_pages.py` checks that every page's text really begins at its position
(`text.startswith(page_text, position)`), that the positions only go up, and that no lines
got lost.

| Book | Pages | With a start | Characters | Lines (pages = joined) |
|---|---|---|---|---|
| Chollet | 608 | 608 | 1,260,649 | 24,058 |
| Huyen | 496 | 492 | 996,532 | 13,795 |
| Géron | 800 | 786 | 1,562,183 | 24,045 |
| Dixon | 534 | 534 | 1,145,208 | 26,340 |

- **Every page is found at its position, and the positions are in order**, in all four books.
- **No lines lost:** the line counts are exactly text lines + footnote lines from before
  (e.g. Chollet 23,990 + 68 = 24,058).
- Huyen has 4 pages with nothing on them and Géron 14, so they get no start.
- **The footnote problem shows up right away:** before Géron p. 399 (`'itself. Before we get
  there, …'`) comes `'… the model recursively gathers losses from all of\nits layers.'`. From the
  seam check, p. 398's text ends with `'… customize the training loop'`, so this has to be
  p. 398's footnote, sitting in the middle of the sentence "customize the training loop
  itself". This is what step B fixes.
- Huyen p. 249 starts with the odd caption again (`'Figure 5-16. tion hierarchy …'`), right
  after a list that ends `'4. Tool outputs'`.

### Step B: the join rule (`page_seam` and `join_pages` in `text_cleaner.py`)

- `page_seam(before, after)` is the join rule: **same listing** (page ends with ```` ``` ```` and
  the next starts with ```` ``` ````), **same paragraph** (page doesn't end with a fence or `. ? ! :`,
  and the next starts with a small letter; this includes the broken words), or **new
  paragraph**.
- `join_pages` now keeps each page's footnotes **waiting** until the paragraph they belong to
  has ended. New paragraph → the footnotes go in before the empty line. Same paragraph or
  listing → the page break becomes a plain `"\n"` (listings also lose their two fences), and
  the footnotes go in after the first paragraph of the next page.
- `check_join_pages.py` now checks that each page's **first paragraph** sits at its position
  (without its opening fence for a joined listing), counts the page breaks with `page_seam`,
  and expects 2 fewer lines per joined listing.

| Book | Same paragraph | Same listing | New paragraph | Lines (expected = joined) | Characters |
|---|---|---|---|---|---|
| Chollet | 120 | 37 | 450 | 23,984 | 1,260,196 (−453) |
| Huyen | 66 | 4 | 425 | 13,787 | 996,430 (−102) |
| Géron | 194 | 24 | 581 | 23,997 | 1,561,773 (−410) |
| Dixon | 158 | 0 | 375 | 26,340 | 1,145,050 (−158) |

- **Everything is exactly as predicted:** same paragraph = "goes on" + "broken" → small letter
  from the seam check (Huyen 65 + 1, Géron 179 + 15), same listing = code → code, and the
  three kinds add up to pages − 1.
- **The characters add up too:** each joined paragraph swaps `"\n\n"` for `"\n"` (−1), each
  joined listing swaps `"\n```\n\n```\n"` (10) for `"\n"` (−9). Chollet: 120 + 37 × 9 = 453.
- Every page is still found at its position, and the starts are the same (608 / 492 / 786 / 534).
- **Géron p. 399 is fixed:** `'… you may need to customize the training loop\n'` | `'itself.
  Before we get there, …'`. One paragraph, and p. 398's footnote now comes after it.
- The broken words are only on neighbouring lines now (`'popu‐'` / `'lar, but …'`). Step C joins them.

### Step C: words broken across pages (`join_pages`)

When a paragraph runs on and the page's last line ends with a broken word (`is_broken`),
`join_pages` glues the two halves together with no line break, using the same hyphen rule as
`join_broken_words`: a soft hyphen (`‐`, `\xad`) is always removed, a plain `-` only if the book
writes the joined word more often (`should_join`, with word counts from the cleaned pages).
The page's start then sits inside the word, right where the page break was in the book.

| Book | Words joined | Lines (expected = joined) | Broken words left | Characters |
|---|---|---|---|---|
| Chollet | 0 | 23,984 | 0 | 1,260,196 |
| Huyen | 1 | 13,786 | 0 | 996,428 (−2) |
| Géron | 15 | 23,982 | 0 | 1,561,744 (−29) |
| Dixon | 0 | 26,340 | 1 | 1,145,050 |

- **All 16 joins look right:** `'… still popu'` | `'lar, but …'`, `'(see Chap'` | `'ter 10)'`, `'When sam'` |
  `'pling is performed …'`, `'a SavedMo'` | `'del, you can …'`, `'computa'` | `'tional cost'`.
- **The real hyphen stays:** `'… simple high-'` | `'level API …'` → `high-level`.
- **The characters add up:** a soft hyphen join removes the hyphen and the `"\n"` (−2), a kept
  `-` only the `"\n"` (−1). Géron: 14 × 2 + 1 = 29.
- **The only broken word left in all four books** is Dixon's `'… a continuously-'`, where a
  caption (`'Fig. 9.1 …'`) sits between the halves. I'm leaving that one.
- Page breaks, starts, `wrong = []` and the order are all the same as in step B.

**The join step is done.** Each book is now one text with paragraphs (`"\n\n"`), fenced code,
footnotes next to their paragraph, and a start position for every page that has text.
Chunking it is in `chunking.md`.

## What I'll do about it

- Only read the real content pages of each book (start and end index per book, see
  the Bookmarks section).
- Skip References sections, using their bookmark titles. Exercises and Géron's
  Appendix A: I'm leaning towards skipping them in version 1 and testing them later,
  but I haven't decided yet.
- Keep the per-book facts (file, start, end, page offset, publisher, chapter level)
  in one settings file, so adding a book doesn't mean changing code.
- Show printed page numbers in citations, since that's what a reader would look up.
- Clean the text before splitting it: Unicode normalization, join words broken at
  line ends (see "Decision: the rule for line-end hyphens"), put lines back into paragraphs, tidy up spaces and
  odd bullets, remove headers/footers (one rule per publisher), handle footnotes.
- Don't split page by page. Join all of a book's pages into one long text, but keep
  track of where each page starts, so every chunk still knows its page for citations.
- Tables, images and math (Dixon): I'll leave them for now and come back to them later.
- **Math, decided again before chunking:** I keep it as it is for version 1. Most questions
  will be about ideas, which live in the prose around the formulas. I'll test it later: measure
  how much math each book has (e.g. lines in a math font), and put some formula questions in
  my evals. If those fail, I'll try a fix: cleaning out control characters, math OCR to LaTeX
  (Marker, Nougat, MinerU), only on the math spots, or a vision LLM on math-heavy pages.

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
- [x] Paragraph step: keep each caption as its own paragraph (check whether "dot after the number" really separates captions from references) (the gap already does it; the dot idea is wrong)
- [x] Look at one page per book with line lengths (`show_paragraphs.py`: Chollet lines that go on end with a space; others: short line + `.`/`:`; Géron code, Dixon headings and math)
- [x] Count how lines end in every book (space, `.`, `:`, letter, …): is the trailing space only in Chollet? (yes: 9,378 vs 60–70 in the others)
- [x] Line lengths of "letter" lines vs `.`/`:`/`?`/`!` lines per book: is a paragraph end clearly shorter? (Chollet's space as the answer key: short + `.` ≈ 96% paragraph end, full + `.` only 50/50; many lines are 2–3 printed lines merged)
- [x] Look at y, gap, left and right edge and height of every line on index 82: do paragraphs show in the layout? What are the merged lines? (gap in Chollet 13 → 15 and Huyen 12.6 → 18.6, indent in Dixon 53.9 → 65.8; merged lines come from `join_broken_words`)
- [x] Count the gaps and left edges over every page of every book: is there one "paragraph gap" (Chollet, O'Reilly) and one "indent" (Dixon)? (O'Reilly: gap 18.6; Dixon: left 66 vs 54; Chollet unclear)
- [x] Test the rules with samples: gap ≥ 15 (Chollet, O'Reilly), left 63–68 (Dixon); Chollet: do gap starts ever follow a line ending with a space? (gap: 24 of 24 samples right, Chollet 162 of 5,418 after a space; indent: 6 of 8, both wrong ones start with a small letter)
- [x] Dixon: "indent or gap ≥ 15" (for headings); look at the starts after a space and the starts with a small letter (Chollet's after-space ones are code; small letter = code in Chollet/Géron, wrong breaks in Dixon: 2,825 of 7,836)
- [x] Dixon: no start when the line begins with a small letter (expect 7,836 − 2,825 = 5,011 starts, others unchanged) (exactly 5,011; others unchanged)
- [x] Decide the paragraph rule (gap ≥ 15; Springer also indent, never a small letter)
- [x] Chollet: are normal paragraphs pushed in? (`check_chollet_indent.py`: 714 yes, 605 no, and the page's "normal" left edge is unreliable → indent too messy)
- [x] Chollet: test "gap ≥ 15 or the line before ends with . ? ! and no space" in `check_paragraph_starts.py` (6,514 starts, 1,096 new, 8 of 8 samples right; Huyen unchanged)
- [x] Check that Géron and Dixon are unchanged with the new rule (5,610 / 5,011: yes)
- [x] Put the paragraph rule into `pdf_reader.py` and keep the breaks through cleaning (regression: 1216 / 1454 / 2307 / 1589, all exact)
- [x] `join_broken_words`: skip an empty line right after a broken word (a paragraph break can't fall inside a word) (broken words left still 0 / 1 / 15 / 1)
- [x] Look at the paragraphs: how many per book, how long, a few samples, captions on their own? (6,476 / 3,641 / 5,605 / 4,914; only 3 over 300 words; captions mostly start a paragraph)
- [x] Find the code font of each book (`check_code_fonts.py`: Chollet JetBrainsMono, Huyen and Géron UbuntuMono in 2–3 styles, Dixon none)
- [x] Test "every piece of the line is in the code font family": how many code lines, and are the lines with code words inside sentences left out? (6,347 / 512 / 3,975 code lines; yes)
- [x] Mark code blocks with ``` fences in `join_lines` (`code_font` in `books.toml`) (1,367 / 144 / 1,025 / 0 blocks; regression unchanged)
- [ ] `check_headers.py`: fix the IndentationError at line 70 (it doesn't run anymore)
- [ ] Code listings: keep their lines when joining a paragraph?
- [ ] Chollet p. 571: why does `'been released, …'` start after the heading `'Scale isn’t all you need'`?
- [ ] Huyen p. 59: why is one line 240 characters long?
- [x] Put the cleaning steps together in order: NFKC → headers/footers → count words → join broken words (`clean_book`)
- [x] Géron: why are 15 broken words left after `clean_book` (0 before removing footers)? (all 17 in all books are words broken across two pages; before, they were glued onto the footer)
- [x] Join words broken across two pages (10 easy cases; 6 have footnotes in between, 1 a caption) (done in step C below; update: with footnotes in their own field, 16 of 17 have the rest of the word at the top of the next page; only Dixon 290 has a caption in between)
- [x] Look at how pages end and the next ones start (`check_page_seams.py`: 120 / 65 / 179 / 158 paragraphs run over the page break, 37 / 4 / 24 / 0 code → code)
- [x] Samples per pair, and count footnote pages that end mid-paragraph (18 / 36 / 95 / 39; "goes on → small letter" is the same paragraph)
- [x] Decide where a page's footnotes go when its last paragraph runs on to the next page (after that paragraph ends on the next page)
- [x] Code → code at a page break: one listing split in two, or two listings? (all 20 samples: one listing → remove both fences when joining)
- [x] Step A: join pages into one text with page starts (`join_pages`; every page found at its position, no lines lost)
- [x] Step B: the join rule (paragraphs and listings that run on, footnotes after the paragraph) (120 / 66 / 194 / 158 paragraphs, 37 / 4 / 24 / 0 listings, all as predicted)
- [x] Step C: join the words broken across two pages (16 joined, only Dixon's caption case left)
- [x] Save the joined books to `data/processed/` (`processed_books.py`: `.txt` + `.pages.json` per book; first run said False because of 2 typos, fixed and saved again)
- [ ] Later: measure how much math each book has, and test formula questions in evals (math kept as it is for version 1)
- [x] Find what footnotes look like in each book (`check_footnotes.py`: O'Reilly at the top with `N `, Chollet `N\t ` shared with code notes, Dixon none found)
- [ ] O'Reilly: where does the footnote block at the top of a page end?
- [x] Look at font size and position of every line on one page (Géron 193): can they find footnotes? (yes on this page: footnotes 8.0, text 10.5, footer 9.0)
- [x] Count the font sizes in every book: is the footnote size used only for footnotes? (O'Reilly: mostly yes, 8.0; Chollet: no, 8.0 is code; Dixon: unclear)
- [x] Count by size **and** font, and look at the rows that are mostly at the bottom (Chollet 8.5 NewBaskerville, O'Reilly 8.0 MinionPro; Dixon not found)
- [ ] Dixon: what size and font is the footnote on page 115 (index 136)?
- [x] Look at drawn lines on the three screenshot pages (`show_lines.py`: the footnote line is the only short one; Géron 90, Chollet 144, Dixon 102)
- [x] Count short drawn lines in every book: is there one length per book, and only on footnote pages? (yes: Chollet 144, Huyen/Géron 90, Dixon 102)
- [x] Huyen and Dixon: look at the footnote-length lines that are higher up or two on a page (all real footnote lines, except two tables: Huyen 139, Dixon 212)
- [x] Split footnotes off in `read_pages` (own `footnotes` field; 34 / 195 / 253 / 58 pages, as predicted)
- [x] Cross-check footnote areas against the footnote font (`check_footnote_areas.py`: no wrong lines except Chollet 466's page number; Dixon footnotes are 8.5 Times-Roman)
- [x] "Missed" check, narrowed: footnote style, outside the areas, in the lowest quarter, starting with a number + text (Chollet, Huyen, Géron 0; Dixon 2)
- [x] Dixon page 27 (index 49): is `'2 to ensure consistency with the ﬁnance literature.'` a missed footnote? (no: a note with mark `a` inside a box, and the `2` is the bottom of `½`; left in place)
- [x] Chollet 466: why is the page number inside the footnote area? (chapter opening pages have the number at the bottom middle)
- [x] Keep a line that's just the page label out of the footnotes (`split_page`; Chollet 73 → 72, Dixon 156 → 155)
- [x] Dixon: which page had its label in the footnote area, and are its © lines in the footnotes now? (p. 81, Chapter 3 opening: yes, no drawn line between footnote and © block)
- [x] End the footnote area at a `©` line (`split_page`; Dixon 155 → 152)
- [x] `clean_book`: clean the footnotes too, and re-check that headers/footers still remove 1216 / 1454 / 2307 / 1589 lines (Huyen, Géron ✓; Chollet 2 short, Dixon 4 short)
- [x] Look at the text of Chollet 466 and Dixon 81 after reading: where are the page number and the © block? (not first / not last anymore)
- [x] Find the exact line numbers of `'466'` and the © lines in the new text (they were in the footnotes: an old version of `pdf_reader` in the Python Console)
- [x] Run the regression test again in the terminal (1216 / 1454 / 2307 / 1589, all exact; Dixon 150 footnote lines)
- [x] Footnote marks glued to words in the main text (`bagging1`, `performance.2`): how to remove them? (first decided to keep them, then changed my mind)
- [x] Check small numbers in the text against the page's footnote numbers (`check_footnote_marks.py`: Chollet/Huyen clean, Géron/Dixon also match math)
- [x] Stricter mark rule: raised + matching number + glued to a word or closing punctuation; check that the rejected ones are all math (too strict: real marks after `?`, `)` and numbers get rejected)
- [x] Allow `?`, `!`, `)` and a digit before a mark, and list numbers that get 2+ marks on one page (38 / 245 / 353 / 67 marks; 3 pages with doubles, math after `)` and `tanh`)
- [x] Tie-breaker for numbers with several candidates on a page (strong / weak, keep when in doubt; marks 38 / 245 / 347 / 65)
- [x] Remove the marks while reading (`pdf_reader.py`, the only place that still sees spans), then run the regression test again (38 / 246 / 347 / 65 removed, regression exact)
- [ ] Huyen: why does the real code remove 1 more mark than the check script (246 vs 245)?
- [x] Decide what to do with footnotes (move them to the end of their page)
- [ ] Decide whether to drop Part divider pages (Dixon 210, 297; Géron 306)
- [ ] Huyen: open pages 109 and 454 (probably full-page figures)
- [x] Check that Géron's Index starts on a new page (it does, at 830)
- [x] Write the settings file with the facts for each book (`config/books.toml`)
- [x] Read `config/books.toml` with Python to check it (`config.py` reads all four books)
