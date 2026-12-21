# Answer quality on the combined collection

The offline benchmark uses all five books and 20 papers. The v0.3.0 app still defaults to Books and five passages. This experiment keeps the 3,087 book passages and packs papers across section boundaries at 512 tokens, producing 892 paper passages. It uses Qwen3-Embedding-4B, dense search without reranking, seven passages and the app's combined-source prompt. Qwen3.5 9B answers each question independently at temperature zero with thinking off, an 8,192-token context and a 500-token response limit.

## Results

The 30 new questions found their labeled pages within five passages. The extra slots recovered g09 at rank six and p24 and p28 at rank seven. Both paper answers cited passage seven and earned full credit. Only top seven was tested for generation. The original 112 labels informed the choice of settings. The 30 new questions were written against the corpus before ranking them.

| Group | Labeled page in top 5 | Labeled page in top 7 | Required points covered | All required points covered |
|---|---:|---:|---:|---:|
| Original books | 71/72 | 72/72 | 46/59 | 8/17 |
| Original papers | 38/40 | 40/40 | 20/22 | 9/10 |
| New general ML | 10/10 | 10/10 | 27/29 | 8/10 |
| New deep learning | 10/10 | 10/10 | 28/31 | 7/10 |
| New Python | 10/10 | 10/10 | 33/33 | 10/10 |
| **Total** | **139/142** | **142/142** | **154/174** | **42/57** |

Claude Opus 5.5 graded 57 answerable questions with rubrics and four expected refusals. The remaining 85 questions only have retrieval labels. The new questions earned 88/93 required points (94.6%). The judge separately flagged factual issues in 5 of the 57 answers, unsupported claims in 4, citation issues in 9 and programming issues in 2. These groups overlap. A full point score can coexist with errors.

- **Evidence.** A page match requires a passage overlapping a labeled page. For p15, rank two reached page four of the LoRA paper, yet the initialization sentence was in the preceding chunk. Qwen missed the distinction between random Gaussian A and zero B. For ml08, the right page included a figure caption but the retrieved text missed the procedure for advancing the forecast window.
- **Citations.** 53/57 answers cited a labeled page. The response to ml04 used [9] even though there were seven sources. Three coding responses had no numbered citation. Page overlap alone cannot verify a claim.
- **Abstention.** Qwen declined 3/4 controls. For h19 it explained the target distribution in label smoothing without sufficient evidence, then appended the refusal phrase. The semantic check caught a case a substring rule would accept.
- **Usage.** Median local generation time was 3.12 seconds, excluding retrieval. No answer hit 500 tokens. The 61 paid grades used 412,982 input tokens and 22,728 output tokens as reported by Anthropic.

## Code execution checks

All ten Python examples compiled. After reviewing the snippets, we ran the exact blocks on small synthetic inputs, with variables supplied as requested. Six passed unchanged. The four below passed after the stated corrections. These checks are specific to this run and separate from the judge and the automatic syntax check.

| ID | Observed behavior | Tested correction |
|---|---|---|
| code01 | The pipeline was constructed, but the fitting and transform calls were comments. | Uncomment the fit on X_train and both transforms. |
| code03 | The grid search ran but discarded the supplied forest's settings. | Remove the line that creates a replacement estimator. |
| code06 | The loss arguments were reversed. CrossEntropyLoss with integer class labels failed. | Use `loss_fn(predictions, y)` before backpropagation. |
| code09 | The snippet referenced an undefined DataFrame called data. | Use `weather.resample('D').agg(stat_by_variable)`. |

The other cases checked fold-wise RMSE, PCA variance, an autograd derivative, restoring the best Keras checkpoint, freezing a convolutional base and both forecast lags. The checks used scikit-learn 1.10.0, PyTorch 2.15.0, pandas 3.1.2 and Keras 3.16.0 with the PyTorch backend. Keras was loaded from a separate test directory.

## Reproducing the benchmark

Run from the project root using the existing book index, matching paper PDFs and verified TeX archives. Use a fresh output directory for changed inputs. On a constrained GPU, leave the API stopped while preparing retrieval and running local generation. The preparation step builds the alternative paper index in memory. The recorded run reused the previous retrieval sweep's paper vectors after checking the IDs, page ranges, texts and vector dimensions. Omitting `--cache` embeds them again.

```powershell
$python = '.\.venv\Scripts\python.exe'
$run = 'data/evaluations/top7-repeat'
& $python -B scripts/evaluate_combined.py prepare --out $run
& $python -B scripts/evaluate_combined.py answers --out $run
```

The next command is **paid** and sends the question, seven numbered passages, rubric and answer to Anthropic. It requires a configured API credential. Repeating the grading step resumes unfinished IDs. Run the report after generation and grading have both finished.

```powershell
& $python -B scripts/evaluate_combined.py judge --out $run --allow-paid
& $python -B scripts/evaluate_combined.py report --out $run
```

The original run is in `../data/evaluations/v030-top7`. The Git-ignored folder contains `retrieval.jsonl` with private passages, `answers.jsonl`, `judge.jsonl` and `report.md` with individual answers and grader feedback. The report compiles fenced Python without executing it.

The combined runner loads the original book and paper retrieval files, joins their answer rubrics by ID and includes the three new self-contained files in `../eval`. Each new row includes a question, one or more acceptable document and page ranges, required key points and optional details. The original evaluation commands and datasets remain available for historical comparisons.
