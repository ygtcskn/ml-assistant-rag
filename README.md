# ML Assistant RAG

<p align="center">
  <img src="docs/images/books.png" alt="The five books in the assistant" width="49%">
  <img src="docs/images/papers.png" alt="Some of the 20 research papers in the assistant" width="49%">
</p>

<!-- Space for a screenshot or GIF of the app, to be added later. -->

My previous project, [Fantezi Analiz](https://github.com/ygtcskn/fantasy-analysis-project), has an
AI assistant for Süper Lig statistics. It answers by calling tools: for a question like "Who led the
league in goals in 2023/24?" the model asks for a leaderboard, I check the request against the tool's
schema, run a read-only SQL query on a SQLite database built from Sportmonks data, and the model writes
its answer from the table it gets back. It also keeps the matchweek for follow-up questions and says
when the data is incomplete.

That works well when the answer sits in a database. My machine learning questions are different: the
answers are in the books and papers I've read, as plain text. So I wanted to build my own machine
learning assistant. I gave it those books and papers, so it can help me think them through and
always show me where an answer comes from. To get there, I finished DeepLearning.AI's
RAG course and combined its material with what I already knew about deep learning. This is my first
retrieval-augmented generation (RAG) project.

<p align="center">
  <img src="docs/images/demo.gif" alt="Asking the assistant a question and getting an answer with its sources" width="100%">
</p>

## The problem

A chat model on its own can explain a lot, but it can't tell me which page of my books it got
something from, and sometimes it just makes things up. I wanted every answer to come from my own
sources, with page numbers I can open and check. Getting there took a few steps:

1. **Data handling:** getting the books and papers and turning them into clean text with page numbers.
2. **Chunking:** cutting that text into passages that make sense on their own.
3. **Embedding:** turning every passage into a vector, on my own GPU.
4. **Search:** finding the 5 passages that best match a question.
5. **Generation:** writing an answer from those passages, with a citation after every sentence.
6. **Evaluation:** testing search on its own, then grading the answers with a judge model.

Each step has its own page below.

## Project structure

```text
ml-assistant-rag/
├── config/            books.toml and papers.toml: the sources and their settings
├── data/              books, papers, clean text, passages and vectors (git-ignored)
├── docs/
│   ├── pages/         the "How it's built" pages, also shown in the app
│   └── images/        pictures for this README
├── eval/              test questions and answer checklists
├── src/ml_assistant_rag/
│   ├── pdf_reader.py, text_cleaner.py, processed_books.py    books: PDF to clean text
│   ├── download_papers.py, tex_reader.py, tex_cleaner.py,
│   │   paper_pages.py, papers.py                              papers: LaTeX to clean text
│   ├── chunker.py, headings.py                                passages
│   ├── embedder.py, search.py                                 vectors and search
│   ├── generator.py                                           answers with citations
│   ├── evaluate.py, evaluate_answers.py, judge_answers.py     evaluation
│   ├── api/api.py                                             FastAPI backend
│   └── ui/                                                    Streamlit app
└── PROJECT_JOURNEY.md the whole project, step by step
```

## Additional documents

| Page | What it covers |
|---|---|
| [Data handling](docs/pages/data_handling.md) | Cleaning the book PDFs and the paper LaTeX into text with page numbers |
| [Chunking](docs/pages/chunking.md) | Packing paragraphs into passages of at most 512 tokens |
| [Embedding](docs/pages/embedding.md) | Comparing three embedding models and why I use Qwen3-Embedding-4B |
| [Search](docs/pages/search.md) | Dense, keyword, hybrid and reranked search, and why dense won |
| [Generation](docs/pages/generation.md) | The prompt, the citations and the local Qwen3.5 9B model |
| [Retrieval evaluation](docs/pages/retrieval_evaluation.md) | Testing search with Hit@5 and MRR |
| [LLM as judge](docs/pages/llm_as_judge.md) | Grading the answers against a checklist with Claude Opus 5.5 |
| [Project journey](PROJECT_JOURNEY.md) | Everything above in one long story, with the mistakes included |

## LaTeX pipeline flow

The papers don't go through the PDF cleaning at all. I use their LaTeX source and only go back to
the PDF to find the page of each passage.

```mermaid
flowchart TD
    A["config/papers.toml<br>20 papers: arXiv id and SHA-256"] --> B["download_papers.py<br>download the LaTeX source and check its SHA-256"]
    B --> C["tex_reader.py<br>follow the included files in order, in memory"]
    C --> D["tex_cleaner.py<br>keep abstract, sections and math<br>drop formatting and bibliography"]
    D --> E["chunker.py<br>512-token passages, a new one at every section"]
    E --> F["paper_pages.py<br>find each passage's PDF page<br>with four-word runs found on only one page"]
    F --> G["embedder.py<br>Qwen3-Embedding-4B vectors"]
    G --> H[("data/embeddings<br>searched together with the books")]
```

## Copyright

The books are copyrighted, so none of their text or PDFs are in this repository. Everything under
`data/` is git-ignored, and to run the pipeline you need your own copies of the books. The app only
shows short passages with their page numbers, and it has no download button for books. The papers
come from arXiv: the download script fetches each paper's source from arXiv, and every paper stays
under its authors' license. The book covers and paper pages in the pictures above belong to their
publishers and authors.
