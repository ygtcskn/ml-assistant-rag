# Papers in v0.3.0

## Searching the collection

**Books** is the default. **Papers** restricts retrieval to the research papers. **All** ranks
books and papers together for the same five places. The app starts a new conversation when
the selection changes, and restores the original selection when a saved chat is reopened.
Chats from earlier versions open in Books.

Both `POST /ask` and `POST /ask/stream` accept an optional `scope` field. For example, this
request uses the local model by default.

```json
{"scope": "papers", "question": "Why does scaled dot-product attention divide by the square root of the key dimension?"}
```

Source numbers refer to the passages sent with that answer. The API keeps the existing
`book` display field for both kinds of source. Each new citation also carries `source_type`
and a paper citation includes `arxiv_id`. Click its PDF page link to check the cited revision.
For papers, page 1 always means the first physical page of the PDF.

## Building the paper index

The five-book index is a prerequisite for the app. No book preprocessing or embedding
command needs to run again when adding papers. Keep the 20 matching PDFs in `../data/papers`
with the filenames in [the catalog](../config/papers.toml). The PDFs, source archives,
chunk text and vectors are local, Git-ignored data.

Run from the project root. On a 12 GB GPU, stop the API while building embeddings to
avoid loading two copies of Qwen3-Embedding-4B.

```powershell
uv run python -m ml_assistant_rag.download_papers
uv run python -m ml_assistant_rag.papers
uv run uvicorn ml_assistant_rag.api.api:app --port 8000
```

Start the UI in a second terminal with `uv run streamlit run src/ml_assistant_rag/ui/app.py`.
Use `/health`, `/health?scope=papers` and `/health?scope=all` to check the three indexes.
If the paper artifacts are missing or stale, paper requests return 503 and Books remains
available. Restart the API after changing a cached index.

The downloader verifies SHA-256 for each versioned source package and skips valid copies.
A checksum mismatch stops the download. Check the source revision before replacing a file.
The reader follows TeX includes in memory, without executing TeX or extracting archives
onto disk. No LaTeX installation is required.

The paper command accepts `--process-only` and `--embed-only` for separate runs and
`--model` for an explicitly selected embedding model. It uses the file stem as the
document ID and reuses the book pipeline's chunk and vector storage formats. Each
document has its own files. Matching vector fingerprints allow a rerun to skip embedding.

## Text and page alignment

The reader extracts the abstract and section bodies, keeps math as TeX and removes the
bibliography. The 512-token chunker starts new chunks at headings. A final token split
handles oversized equations and tables. Complex macros and table formatting can lose
detail, and figures are not interpreted.

The PDF matcher excludes bibliography lines using the catalog's reference and restart
anchors. Sixteen PDFs have material after the references. The matcher uses consecutive
four-word sequences unique to one page of a paper, including decimal values in tables.
It chooses the strongest page and adds neighboring pages with enough matching text.
A display equation between passages in the same section can inherit a page if both sides
agree. Four chunks have this `inferred_page` flag. Fourteen fragments lacked enough
evidence for a page citation and were excluded. These matches are estimates, so check the
linked PDF for equations, tables and exact wording.

## Release checks

The comparison uses Qwen3-Embedding-4B, dense top five, the existing 512-token policy and
no reranker. The book baseline is the **pre-v0.3.0 4B configuration**. The original v0.2.0
tag had 0.6B as its default. Each hit requires the expected document and an overlapping
labeled page. MRR@5 rewards a match nearer the top. These scores measure retrieval only.

| Questions | Search in | Chunks | Hit@5 | MRR@5 |
|---|---|---:|---:|---:|
| Original books | Books | 3,087 | 71/72 (98.6%) | 0.871 |
| Original books | All | 4,223 | 69/72 (95.8%) | 0.850 |
| New paper checks | Papers | 1,136 | 38/40 (95.0%) | 0.812 |
| New paper checks | All | 4,223 | 38/40 (95.0%) | 0.770 |

- For all 72 labeled book questions, the five source IDs in order matched the previous
  4B run after accounting for the cookbook filename change. The 50 original book files
  (PDFs, processed data, vectors and metadata) had identical checksums.
- All changed the top five for 17 of 72 labeled book questions. The two additional
  misses were h07 (16-bit weight memory) and h12 (Chollet and Huyen on RAG). The
  existing miss g09 remained. A relevant paper cannot satisfy a book-only label.
- The 18 supplemental cookbook checks from the earlier evaluation kept the same ranks
  in both modes, with 18/18 hits. These used the previously saved query vectors.
- The 40 paper checks include two questions per PDF. The misses in both modes were
  p22 (Segment Anything mask stability) and p28 (Chameleon program modules).
  The expected passages are indexed. All changed the top five for 21/40 paper questions.
- Four original unlabeled questions were excluded from Hit@5 and MRR@5. Recheck
  whether they are answerable before using them to judge refusals on the expanded corpus.

To repeat the main checks, run the following commands. The retrieval check loads the
embedding model locally and makes no generation or grading calls.

```powershell
uv run python -m unittest discover -s tests -v
uv run python scripts/check_paper_retrieval.py
```

The optional `--output` argument saves ranks and passage IDs as JSON. The separate
[paper questions](../eval/paper_questions.jsonl) leave the book labels intact.
