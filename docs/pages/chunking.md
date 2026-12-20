# Chunking

| Book passages | Paper passages | Most tokens in one passage |
|---:|---:|---:|
| 3,087 | 1,136 | 512 |

Search doesn't return whole books, it returns passages (also called chunks). A whole chapter covers
too many topics for one result, and a single sentence usually misses its context, so I cut each clean
text into passages that can be read on their own.

## Books

I went with paragraph packing, since my paragraphs were already clean after the data handling step.
My first version allowed 300 words per passage. Later I had to change it in a few steps, which are
described below.

### Packing paragraphs

The chunker goes through the book and keeps adding whole paragraphs to a passage until the next one
wouldn't fit. Then it starts a new passage. Because it only cuts between paragraphs, a passage almost
never stops in the middle of a sentence.

<details open>
<summary>Code: <code>chunk_book</code> in <code>chunker.py</code></summary>

```python
def chunk_book(text, starts, headings):   # CHANGED: takes headings
    """Pack the book's paragraphs into chunks of at most MAX_TOKENS tokens.
    A chapter or section heading always starts a new chunk.

    headings: a list of (position, kind, title), from chunk_headings in headings.py.
    Returns a list of {text, start, end, words, tokens, first_page, last_page, chapter, section}.
    """
    start_positions = [position for position, index, label in starts]
    heading_starts = {position for position, kind, title in headings}   # NEW
    chunks = []
    current = []   # the pieces of the chunk we're filling
    for piece in glue_listing_titles(text, pieces_of(text)):  # CHANGED: was pieces_of(text)
        new_heading = piece[0] in heading_starts   # NEW: does this piece start with a heading?
        if current and (new_heading or token_count(chunk_text(text, current + [piece])) > MAX_TOKENS):   # CHANGED
            chunks.append(make_chunk(text, current, starts, start_positions, headings))   # CHANGED
            current = []
        current.append(piece)
    if current:   # the last chunk of the book
        chunks.append(make_chunk(text, current, starts, start_positions, headings))   # CHANGED
    return chunks
```

From [`chunker.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/chunker.py)

</details>

### Tokens instead of words

My first embedding model reads at most 512 tokens (pieces of words) and silently ignores the rest.
Words turned out to be the wrong unit for that. Code uses many more tokens per word, and one passage
with only 298 words was 961 tokens. When I counted, 404 of my first 2,988 passages were over the
limit, so I changed the limit to 512 tokens instead of 300 words.

<details>
<summary>Code: <code>TOKENIZER</code>, <code>MAX_TOKENS</code>, <code>token_count</code> in <code>chunker.py</code></summary>

```python
TOKENIZER = "BAAI/bge-small-en-v1.5"
MAX_TOKENS = 512 # instead of MAX_WORDS, I used most tokens isn one chunk to keep 512 limit of smallest model

def token_count(text):
    """How many bge-small tokens is this text, [CLS] and [SEP] included"""
    return len(tokenizer(text, verbose=False)["input_ids"])
```

From [`chunker.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/chunker.py)

</details>

### Paragraphs that are too long on their own

A few paragraphs are over 512 tokens even on their own. Normal text is cut at the end of a sentence
and code is cut at a line break. If a code block gets cut, both parts get their own fences.

<details>
<summary>Code: <code>chunk_text</code> in <code>chunker.py</code></summary>

```python
def chunk_text(text, pieces):
    """The text of a chunk made of these pieces. If it starts or ends in the middle of a
    code block, a fence is added there, so its code is still a proper code block."""
    chunk = text[pieces[0][0]:pieces[-1][1]]
    if pieces[0][2] and not chunk.startswith(FENCE):
        chunk = FENCE + "\n" + chunk
    if pieces[-1][2] and not chunk.endswith(FENCE):
        chunk = chunk + "\n" + FENCE
    return chunk
```

From [`chunker.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/chunker.py)

</details>

### Headings start a new passage

Before this change, a passage could end with a heading while the text under it went into the next
passage. Now every chapter and section heading starts a new passage. Each passage also keeps the name
of its chapter and section, which I use in the citations.

<details>
<summary>Code: <code>heading_at</code> in <code>chunker.py</code></summary>

```python
def heading_at(position, headings):   # NEW
    """The chapter and section that this position is in."""
    chapter = section = None
    for heading_position, kind, title in headings:
        if heading_position > position:
            break
        if kind == "chapter":
            chapter, section = title, None   # a new chapter has no section yet
        else:
            section = title
    return chapter, section
```

From [`chunker.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/chunker.py)

</details>

### Listing titles stay with their code

Chollet gives every code listing a title, and 43 of these titles ended up in a different passage
than their code. Now a listing title and the code block right after it are packed together as one
piece. After that, no title was separated from its code anymore.

<details>
<summary>Code: <code>glue_listing_titles</code> in <code>chunker.py</code></summary>

```python
def glue_listing_titles(text, pieces):   # NEW
    """Glue each listing title to the code block right after it, so they become one piece.
    Only when the code block is whole and the two together fit in MAX_TOKENS."""
    glued = []
    for piece in pieces:
        if glued:
            title_start, title_end, title_in_code = glued[-1]   # the piece before this one
            code = text[piece[0]:piece[1]]
            if (not title_in_code
                    and LISTING_TITLE.match(text[title_start:title_end])
                    and code.startswith(FENCE) and code.endswith(FENCE)
                    and token_count(text[title_start:piece[1]]) <= MAX_TOKENS):
                glued[-1] = (title_start, piece[1], False)   # one piece: title + code
                continue
        glued.append(piece)
    return glued
```

From [`chunker.py`](https://github.com/ygtcskn/ml-assistant-rag/blob/master/src/ml_assistant_rag/chunker.py)

</details>

### Before and after

| | First version | Final version |
|---|---:|---:|
| Limit | 300 words | 512 tokens |
| Passages (first four books) | 2,988 | 2,835 |
| Passages over 512 tokens | 404 | 0 |

## Papers

The papers go through the same chunker. Each LaTeX section is treated as a heading, and if a single
equation or table is too long on its own, it gets cut close to the limit.

## The final output

Each book's passages are saved to `data/processed/<book>.chunks.jsonl`, one passage per line. Here
is one from Huyen (I shortened the text):

<details open>
<summary>Output: one line of <code>huyen_ai-engineering_1e.chunks.jsonl</code></summary>

```json
{
 "id": "huyen_ai-engineering_1e-0247",
 "book": "huyen_ai-engineering_1e",
 "text": "RAG\n\nRAG is a technique that enhances a model’s generation by retrieving the relevant\ninfo ...",
 "start": 511812,
 "end": 514215,
 "words": 367,
 "tokens": 511,
 "first_page": "253",
 "last_page": "255",
 "chapter": "Chapter 6. RAG and Agents",
 "section": "RAG"
}
```

</details>

It has 367 words, more than my old limit of 300, but at 511 tokens it still fits. The pages, chapter
and section are what an answer cites, so for this one it would be *AI Engineering*, pp. 253–255.
