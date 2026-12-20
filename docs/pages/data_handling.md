# Data handling

| Books | Papers | Searchable passages |
|---:|---:|---:|
| 5 | 20 | 4,223 |

I have two kinds of sources: books as PDF files and research papers as LaTeX source. Neither of them
can go into search as it is. Search needs plain text, and I also need to know which page every piece
of text came from, because I want the answers to cite a page you can actually open and check. So the
first step was turning every source into a clean text file that keeps its page numbers.

## Books

| Book | Publisher | Pages |
|---|---|---:|
| Chollet, *Deep Learning with Python*, 3rd ed. | Manning | 650 |
| Huyen, *AI Engineering* | O'Reilly | 535 |
| Géron, *Hands-On Machine Learning*, 2nd ed. | O'Reilly | 851 |
| Dixon, *Machine Learning in Finance* | Springer | 565 |
| Cerqueira and Roque, *Deep Learning for Time Series Cookbook* | Packt | 274 |

I started by pulling the text out of the PDFs with PyMuPDF and reading what came out. It was messy.
Words were cut in half at line ends, page headers and footers ended up in the middle of sentences,
paragraphs fell apart into single lines, code was mixed into the text and footnotes were in the wrong
place. I fixed these one at a time. PyMuPDF gives the font, size and position of every piece of a
line, and most of the fixes below use that. I only kept the pages from chapter 1 up to the index,
which is 2,680 of the 2,875 pages.

### Words broken at line ends

Books split long words at the end of a line, like `distribu-` and then `tion` on the next line. I
couldn't just delete every hyphen at a line end, because real hyphenated words like `high-level`
would break too. Instead I use each book as its own dictionary. The two halves are joined only if the
book uses the joined word more often than the hyphenated one. That brought the line-end hyphens down
from about 5,700 to 1.

<details open>
<summary>Code: <code>is_broken</code>, <code>should_join</code> in <code>text_cleaner.py</code></summary>

```python
def is_broken(line):
    """Does this line end with a hyphen right after a letter?"""
    return len(line) >= 2 and line[-1] in ALL_HYPHENS and line[-2].isalpha()

def should_join(left, right, words):
    """For a normal '-': join only if the book writes the whole word more often."""
    left_word = left.split()[-1].strip(PUNCTUATION)
    right_word = right.split()[0].strip(PUNCTUATION)
    joined = (left_word + right_word).lower()
    hyphenated = (left_word + "-" + right_word).lower()
    return words[joined] > words[hyphenated]
```

From [`text_cleaner.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/text_cleaner.py)

</details>

### Headers and footers

Every page repeats its page number and some title text. If I leave them in, they end up in the
middle of sentences. Each publisher puts them in a different place (Manning at the top, O'Reilly in a
footer with a vertical bar, Springer in running headers plus a copyright block), so I wrote one small
rule per publisher. Together these removed 6,566 lines from the first four books.

<details>
<summary>Code: <code>oreilly_footer_size</code>, <code>manning_header_size</code> in <code>text_cleaner.py</code></summary>

```python
def oreilly_footer_size(lines, label):
    """How many of the last lines are the OReilly footer? 3, 1, or 0."""
    if len(lines) >=3:
        first, middle, last = [line.strip() for line in lines[-3:]]
        if middle == "|" and (first == label or last == label):
            return 3
    if lines and lines[-1].strip() == label:
        return 1
    return 0

def manning_header_size(lines, label):
    """How many of the first lins are the Manning header? 2, or 0."""
    if len(lines) >= 2 and lines[0].strip() == label:
        return 2
    return 0
```

From [`text_cleaner.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/text_cleaner.py)

</details>

### Paragraphs

A PDF gives you the text line by line, not paragraph by paragraph, so I had to rebuild the
paragraphs from the layout. If the gap between two lines is 15 points or more, a new paragraph
starts. For Springer I also look at the indent of the first line, and for Manning I added one more
check: the line before has to end a sentence.

<details>
<summary>Code: <code>PARAGRAPH_GAP</code>, <code>INDENT</code>, <code>is_paragraph_start</code> in <code>pdf_reader.py</code></summary>

```python
PARAGRAPH_GAP = 15  # more space than between normal lines (12.5-13.6)
INDENT = (63, 68)   # Springer: the first line is pushed in from 54 to about 66

def is_paragraph_start(gap, left, text, before, publisher):
    """Does this line start a new paragraph? (rule tested in check_paragraph_starts.py)"""
    if publisher == "springer":
        pushed_in = INDENT[0] <= left <= INDENT[1]
        return (gap >= PARAGRAPH_GAP or pushed_in) and not text[:1].islower()
    if publisher == "manning":
        return gap >= PARAGRAPH_GAP or before.endswith((".", "?", "!"))
    return gap >= PARAGRAPH_GAP
```

From [`pdf_reader.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/pdf_reader.py)

</details>

### Code

I wanted code listings to stay code. Each book prints its code in one font (JetBrains Mono in
Chollet, Ubuntu Mono in Huyen and Géron), so a line counts as code only if the whole line is in that
font. Otherwise a sentence that mentions `predict()` would be treated as code too. The code blocks
then get Markdown fences around them, so the later steps know where code starts and ends.

<details>
<summary>Code: <code>is_code_line</code> in <code>pdf_reader.py</code></summary>

```python
def is_code_line(spans, code_font):
    """Is every piece of text on this line in the book's code font (any style)? (rule tested in check_code_lines.py)"""
    if not code_font:
        return False  # this book has no code (and every font name "starts with" "")
    fonts = {span["font"] for span in spans if span["text"].strip()}
    return bool(fonts) and all(font.startswith(code_font) for font in fonts)
```

From [`pdf_reader.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/pdf_reader.py)

</details>

### Footnotes

On some pages the footnotes come before the main text in the PDF, so I couldn't rely on the
reading order. What worked was the short line printed above the footnotes. Its length is fixed for
each publisher: 90 points for O'Reilly, 144 for Manning and 102 for Springer, and everything below it
is a footnote. I also remove the small footnote marks in the text, but only when the number matches
a footnote on the same page. Otherwise raised numbers in math formulas would disappear too.

<details>
<summary>Code: <code>footnote_area</code> in <code>pdf_reader.py</code></summary>

```python
def footnote_area(page, footnote_line):
    """Where the footnotes are, as (top, bottom), or none if the page has none."""
    drawn = flat_lines(page)
    rules = [y for y, length in drawn if length == footnote_line]
    if len(rules) != 1 or rules[0] < page.rect.height / 2:
        return None
    top = rules[0]
    longer_below = [y for y, length in drawn if y > top and length > footnote_line]
    bottom = min(longer_below) if longer_below else page.rect.height
    return top, bottom
```

From [`pdf_reader.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/pdf_reader.py)

</details>

### Normalizing and finishing

Each book goes through the fixes in this order:

1. Normalize the characters. NFKC turns special characters like the `ﬁ` ligature into normal
   letters (`fi`).
2. Remove the headers and footers.
3. Count the words of the whole book. This is the dictionary for the next step.
4. Join the broken words.

The order matters. When I joined the broken words before removing the footers, some of them got
glued onto the footer text.

<details>
<summary>Code: <code>clean_pages</code> in <code>text_cleaner.py</code></summary>

```python
def clean_pages(pages, publisher):
    """Clean pages from read_pages. Returns a list of {index, label, text, footnotes}."""
    texts = []
    notes = []
    for page in pages:
        text = normalize_unicode(page["text"])
        texts.append(remove_headers_footers(text, page["label"], publisher))
        notes.append(normalize_unicode(page["footnotes"]))

    words = count_words(texts + notes)
    # ... then join_broken_words(text, words) on every page
```

</details>

At the end, all pages of a book are joined into one long text. At every page break I check whether
the next page continues the same paragraph, continues a code listing or starts something new. This
put 538 paragraphs and 65 code listings back together that a page break had split. A page's
footnotes are added only after its last paragraph has finished, so they don't cut into it.

<details>
<summary>Code: <code>page_seam</code> in <code>text_cleaner.py</code></summary>

```python
def page_seam(before, after):
    """How does a page go on from the page before it?
    'same listing', 'same paragraph', or 'new paragraph'."""
    before_lines = [line.strip() for line in before.split("\n") if line.strip()]
    after_lines = [line.strip() for line in after.split("\n") if line.strip()]
    if not before_lines or not after_lines:
        return "new paragraph"
    last, first = before_lines[-1], after_lines[0]
    if last == FENCE and first == FENCE:
        return "same listing"
    if last != FENCE and not last.endswith(SENTENCE_ENDS) and first[:1].islower():
        return "same paragraph"
    return "new paragraph"
```

From [`text_cleaner.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/text_cleaner.py)

</details>

## Papers

For the 20 papers I skipped the PDF text completely and used the LaTeX source from arXiv instead:
the exact revision of each paper, checked with a SHA-256 checksum. The source already has the right
reading order and the math as the authors wrote it, and there is no two-column layout to deal with.
I go through the included files in order, keep the abstract, the sections and the math, and drop the
formatting commands and the bibliography (the appendices after it stay). LaTeX has no page numbers,
though. To get them back, I match each passage to its PDF page by looking for runs of four words that
appear on only one page. That gave 1,136 paper passages with a page, from 526 PDF pages.

## The final output

Each book ends up as two files in `data/processed/`. The `.txt` file is the clean text, with an
empty line between paragraphs and code inside fences. Here is a short piece of Chollet's book:

<details open>
<summary>Output: part of <code>chollet_deep-learning-with-python_3e.txt</code></summary>

````text
The MNIST dataset comes preloaded in Keras, in the form of a set of four NumPy
arrays.

Listing 2.1  Loading the MNIST dataset in Keras

```
from keras.datasets import mnist
```

```
(train_images, train_labels), (test_images, test_labels) = mnist.load_data()
```
````

</details>

The `.pages.json` file says where each page starts in that text. `position` is the character where
the page begins, `index` is the page in the PDF (counting from 0) and `label` is the number printed
on the page, which is the one I use in citations. The piece above starts at character 43,512, so it
is on printed page 18. Three entries from the file:

<details open>
<summary>Output: part of <code>chollet_deep-learning-with-python_3e.pages.json</code></summary>

```json
[
 {"position": 40436, "index": 40, "label": "17"},
 {"position": 43331, "index": 41, "label": "18"},
 {"position": 45016, "index": 42, "label": "19"}
]
```

</details>

Chunking, the next step, starts from these two files.
