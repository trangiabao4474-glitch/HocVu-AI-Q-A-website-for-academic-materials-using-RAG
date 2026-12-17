# HocVu AI - Vietnamese Academic Regulations Question Answering System using RAG

## Project overview

HocVu AI helps Vietnamese students find the academic rule behind an answer. It reads text-based PDFs, ranks passages, and shows the original document, page and excerpt. The full pipeline runs locally on a CPU. No paid API key is required.

**Example from the included fictional regulations**

> Mẫu đơn xin bảo lưu kết quả học tập có mã gì?

The local Qwen model returned **HV-BL01** and cited page 2 of *Quy định Bảo lưu kết quả học tập*. A weather question about Đà Nẵng returned **“Mình chưa tìm thấy thông tin này trong tài liệu.”** with no sources. These cases were verified through the Vite proxy with all three retrieval methods.

![Vietnamese Q&A workspace with three sample PDFs](docs/images/qa.png)

[Compact layout](docs/images/mobile.png) · [Evaluation dashboard](docs/images/evaluation.png) · [Migration record](docs/migration.md) · [Raw evaluation report](data/eval-results.json)

## Problem statement

A form code, deadline or credit limit can be easy to miss in a long PDF. A plausible answer is hard to check without its source. This project makes the evidence inspectable and measures how often the retriever actually ranks the correct page first.

## Key features

- Upload one or several PDFs, manage a private session corpus, and switch to sample documents.
- Compare keyword, semantic and hybrid rankings from the same Vietnamese interface.
- Inspect source text, page numbers, chunk IDs and scores. Reopen up to eight answers in the current browser tab.
- Use local structured generation when available. Read original excerpts when generation fails.
- Rerun an independent benchmark, examine ranking errors and download a CSV report.

## Technology stack

| Component | Implementation |
| --- | --- |
| UI | React, TypeScript, Vite, Tailwind CSS, Lucide |
| API | Python 3.11, FastAPI, Uvicorn, Pydantic Settings, HTTPX, python-multipart |
| Documents and search | PyMuPDF, Unicode NFC, rank-bm25, NumPy, FAISS CPU |
| Encoder | intfloat/multilingual-e5-small, Sentence Transformers, Transformers, PyTorch |
| Generation | Ollama REST API with qwen2.5:3b-instruct |
| Evaluation and checks | NumPy, Pandas, pytest, pytest-asyncio, HTTPX, Ruff |

## System architecture

```mermaid
flowchart LR
    UI[React and Vite] -->|HTTP via /api| API[FastAPI]
    API --> Sessions[In-memory session snapshots]
    API --> Worker[PDF and indexing workers]
    Worker --> Sessions
    Sessions --> B[BM25 index]
    Sessions --> F[FAISS index]
    Encoder[Shared E5 encoder] --> F
    API --> RAG[Question answering]
    B --> RAG
    F --> RAG
    RAG <-->|HTTPX| LLM[Ollama on localhost]
    API --> Eval[Isolated sample evaluation]
    Eval --> Files[JSON and CSV]
```

A single Uvicorn process owns the model, HTTP connection pool and sessions. PDF parsing, indexing, inference and evaluation run outside the event loop. A lock serializes PyMuPDF access. Each session has its own writer lock and index snapshot. Refreshing a document rebuilds the mapping from FAISS rows to chunks while reusing existing vectors for unchanged text. Failed updates leave the old snapshot available.

## RAG pipeline

```mermaid
flowchart TD
    Q[Vietnamese question] --> N[NFC and whitespace normalization]
    N --> B[BM25]
    N --> E[E5 query vector and FAISS]
    B --> H[Reciprocal rank fusion]
    E --> H
    B --> G{Selected ranking has evidence?}
    E --> G
    H --> G
    G -->|No| A[Abstain with no sources]
    G -->|Yes| P[Build context from retrieved chunks]
    P --> O{Exact model available?}
    O -->|No| X[Show original excerpt]
    O -->|Yes| J[Structured Ollama response]
    J --> V{Valid JSON and allowed IDs?}
    V -->|No| X
    V -->|Yes| C[Attach original page metadata or abstain]
```

### Document processing

The server validates the PDF extension, signature and size (15 MiB per file by default), then reads page blocks in reading order. It rejects encrypted, malformed and image-only documents. It removes repeated margin text, normalizes whitespace and preserves accents and one-based page numbers.

The E5 tokenizer provides offsets into the original text. The splitter prefers clauses and sentence boundaries within a **350-token** window with **50 tokens of overlap**, splitting long passages without joining pages. It falls back to regex offsets if the tokenizer is missing. A chunk ID contains the document ID, page and local sequence number. Uploads receive unique document IDs.

### BM25 retrieval

The lexical path lowercases Vietnamese text, removes punctuation and stopwords, and deduplicates query terms. It uses BM25Okapi with k1 = 1.5 and b = 0.75. The IDF table uses `log(1 + (N - df + 0.5) / (df + 0.5))` so a tiny corpus still produces positive matches. A separate IDF-weighted coverage score checks the top passage. A keyword miss returns no candidates.

### Semantic search and FAISS vector search

The encoder loads once, chooses CUDA if available and otherwise uses CPU. The verified run used CPU. Model files live under the configured cache. E5 encodes batches with `passage: ` and questions with `query: `. FAISS IndexFlatIP searches L2-normalized float32 vectors. The inner product then equals cosine similarity. The dimension comes from the loaded model (384 in the recorded run). Index construction happens on document changes, or once on first semantic use if the model was still loading when the documents arrived.

### Hybrid search

For each unique chunk ID, reciprocal rank fusion sums **1 / (60 + rank)** across the two rankings, starting at rank one. The default fusion pool uses five candidates per retriever. Fusion avoids adding incompatible raw BM25 and cosine scores. The API returns both the requested method and the method actually used. Semantic and hybrid requests fall back to BM25 if E5 or FAISS is unavailable.

### Ollama integration

The service checks `/api/version` and `/api/tags` for the exact configured tag. It calls `/api/chat` with streaming off, temperature 0.1 and a JSON Schema that restricts `usedChunkIds` to retrieved IDs. The prompt treats PDF text as untrusted evidence. The server validates the structure, rejects unknown IDs and recovers metadata from the original candidates. This confirms source identity. It cannot prove that every generated claim follows from that source.

Connection failure, a missing model, a timeout, malformed output or invalid citations trigger an extractive response. Weak retrieval and valid model abstentions produce the fixed Vietnamese refusal. The UI displays the actual mode and the reason.

## Dataset description

The [three synthetic PDFs](data/samples) cover registration, study leave and scholarships across nine pages. They are for demonstration only. The [fixed evaluation file](data/eval-questions.json) contains **18 direct questions, 14 paraphrases and 8 out-of-scope questions**. Each of the 32 answerable questions has one target document and one target page.

The [development file](data/dev-questions.json) contains 16 separate questions, balanced between answerable and unrelated cases. The selected gates use weighted coverage ≥ 0.50 for BM25, cosine ≥ 0.845 for semantic retrieval, and cosine ≥ 0.84 or fused top-passage coverage ≥ 0.90 for hybrid retrieval. They made 13/16, 16/16 and 16/16 correct accept/reject decisions on development data, respectively. The held-out results below show why a larger development set matters.

## Evaluation methodology

All three retrievers use the same extracted corpus, fixed question order and labels. Each gets a warm-up query. For evaluation the retriever returns the full available ranking. Hybrid preserves the online fused pool first, then appends unseen results from full-list fusion. The first occurrence of each **(document ID, page number)** determines its page rank.

| Metric | Definition |
| --- | --- |
| Recall@1, @3, @5 | Mean fraction of a question's labeled pages found among the first K distinct pages, over 32 answerable questions |
| Hit Rate@5 | Fraction of answerable questions with at least one correct page in the first five |
| MRR | Mean reciprocal rank of the first correct page, zero for a missing page |
| Legacy page Recall@5 | Fraction with a correct document and page in the first five raw chunks, before page deduplication |
| Document Recall@5 | Fraction with the correct document in the first five raw chunks |
| Mean and P95 latency | Arithmetic mean and 95th percentile of 40 individual retrieval timings, including query encoding where applicable |
| Out-of-scope rejection | Correct rejections divided by the eight unrelated questions |
| False rejection | Answerable questions rejected divided by 32 |

Ranking metrics are measured before the relevance gate. Latency excludes startup, indexing, HTTP transport and generation. These measurements evaluate retrieval. They do not measure factual accuracy of the LLM. The evaluator never credits fallback BM25 results to another method.

## Experimental results

The [recorded CPU run](data/eval-results.json) used nine chunks and took 4.639 seconds including sample preparation. Download the [CSV snapshot](docs/evaluation.csv) for the same run. Each question has one relevant page, so Recall@5 and Hit Rate@5 coincide.

| Method | Recall@1 | Recall@3 | Recall@5 | MRR | Mean | P95 | Correct rejection | False rejection |
| --- | ---: | ---: | ---: | ---: | ---: | ---: | ---: | ---: |
| BM25 | 81.25% | 100% | 100% | 0.9063 | 0.57 ms | 0.78 ms | 7/8 | 6/32 |
| Semantic | 75% | 93.75% | 100% | 0.8542 | 44.76 ms | 55.50 ms | 5/8 | 2/32 |
| Hybrid | 75% | 100% | 100% | 0.8750 | 37.25 ms | 42.66 ms | 3/8 | 2/32 |

![Live retrieval report](docs/images/evaluation.png)

All three methods also scored 32/32 on the legacy raw-chunk page metric. The [original TypeScript rerun](data/baseline/baseline-ts.json) scored 32/32 for BM25 and 31/32 for quantized ONNX E5. That comparison changes both the encoder runtime and the document pipeline.

### Chunk comparison

Using the same Python retrievers with the [23 original text chunks](data/baseline/ts-chunks.json) and the 9 new chunks isolates the change in extracted passage boundaries and text from the change of retriever.

| Method | Old chunks Recall@1 | New chunks Recall@1 | Old chunks MRR | New chunks MRR |
| --- | ---: | ---: | ---: | ---: |
| BM25 | 81.25% | 81.25% | 0.9063 | 0.9063 |
| Semantic | 87.50% | 75.00% | 0.9297 | 0.8542 |
| Hybrid | 84.38% | 75.00% | 0.9167 | 0.8750 |

### Error analysis

BM25 ranked the correct page first most often and had the lowest latency. It also rejected six answerable questions. Semantic and hybrid retrieval each rejected only two answerable questions, but hybrid accepted five unrelated questions. The development thresholds did not generalize equally well.

For Q10, semantic retrieval ranked study leave eligibility on page 1 just above the required paperwork on page 2 (0.90494 vs 0.90419). Longer passages preserve context but can blur distinctions between related clauses. Q23 and Q29 first matched at rank four for semantic retrieval and rank two for hybrid. Five-page recall alone hides these errors. Timing varies with hardware, warm-up and other processes.

## Installation guide

Use Windows x64 with Python 3.11, Node.js 20+ and npm. The verified setup used Python 3.11.9, Node.js 26.14.0, npm 11.21.3, PyTorch 2.9.1 CPU, FAISS CPU 1.12.0 and Ollama 0.40.22. The dependency list pins the versions used here. A first-time installation needs internet access for packages and model files.

Open PowerShell in the repository root.

```powershell
py -3.11 --version
node --version
npm.cmd --version
.\scripts\setup.ps1
.\scripts\start.ps1
```

Setup creates or reuses `backend/.venv`, installs packages using its Python executable, checks the frontend dependencies, creates a missing .env from the example, and probes the model services. It keeps existing .env values. In VS Code, select `backend\.venv\Scripts\python.exe` as the Python interpreter. This workspace can also use a local Python 3.11 runtime under `.cache/cpython311/tools`. Keep that directory while the virtual environment depends on it. A fresh clone uses an installed Python 3.11.

Open [the React app](http://localhost:5173), [the evaluation dashboard](http://localhost:5173/#evaluation), [API health](http://127.0.0.1:8000/api/health) or [Swagger UI](http://127.0.0.1:8000/docs). The start script checks both ports before launching processes. Ctrl+C stops its own server processes. Logs are under .cache.

If the local script policy is Restricted, the following commands apply RemoteSigned only to each new PowerShell process. They leave the machine and user policies unchanged. The manual commands below also work without activating the environment.

```powershell
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\setup.ps1
powershell.exe -NoProfile -ExecutionPolicy RemoteSigned -File .\scripts\start.ps1
```

### Optional local generation

Start Ollama on the backend machine. With Ollama on PATH, run the following commands.

```powershell
ollama pull qwen2.5:3b-instruct
ollama list
Invoke-RestMethod http://127.0.0.1:11434/api/version
```

The default generation timeout is 120 seconds. The service also accepts a legacy `OLLAMA_TIMEOUT_MS` when seconds are absent. For example, 60000 becomes 60 seconds. The old Express `PORT` value is ignored. Set `BACKEND_PORT` to change the FastAPI port. [All settings](.env.example) resolve from the repository root regardless of the launching directory.

### Manual setup and launch

On a fresh clone, run these commands once from the root. Skip environment creation when using an existing Python 3.11 virtual environment.

```powershell
py -3.11 -m venv backend\.venv
.\backend\.venv\Scripts\python.exe -m pip install -r backend\requirements-dev.txt
npm.cmd --prefix frontend ci
if (-not (Test-Path -LiteralPath .env)) { Copy-Item -LiteralPath .env.example -Destination .env }
```

In the first terminal, start FastAPI.

```powershell
Set-Location backend
.\.venv\Scripts\python.exe -m app.main
```

In a second terminal at the root, start Vite.

```powershell
npm.cmd --prefix frontend run dev
```

For a single local server, run `npm.cmd --prefix frontend run build` before starting FastAPI. It serves the resulting React bundle at [127.0.0.1:8000](http://127.0.0.1:8000).

## API documentation

The client sends `x-session-id`. Session and query endpoints also accept `sessionId` in the query string or supported JSON bodies. A client with no ID receives a new cookie-backed session. Successful requests return HTTP 200.

| Method and path | Input | Output |
| --- | --- | --- |
| GET /api/health | None | API health, E5 runtime status, exact Ollama model and version |
| GET /api/session | Session identity | Documents, chunk count, service status, limits |
| POST /api/session/sample | Optional `onlyIfEmpty` boolean | Session with the three samples |
| DELETE /api/session | Session identity | Empty session |
| DELETE /api/session/documents/{doc_id} | Document ID | Updated documents and index count |
| POST /api/upload | Multipart `file`, repeated for a batch | `addedDocument`, `addedDocuments`, `session` |
| POST /api/query | `question`, `method` set to `bm25`, `embedding` or `hybrid` | Answer, reason, mode, actual method, verified sources and latency |
| GET /api/eval | None | Last compatible report or an unevaluated state |
| POST /api/eval/run | Optional `mode` set to `all` or a method | Fresh report from the fixed samples |
| GET /api/eval/csv | None | UTF-8 CSV with a row per method |

A request with several file parts commits atomically. The React UI groups files with the same name in one request to keep each copy distinct. Other names upload independently so a failure does not roll back unrelated files. Uploading the same name in a later selection replaces the previous copies after confirmation. The first successful private upload replaces the samples.

```powershell
$headers = @{ 'x-session-id' = [guid]::NewGuid().ToString() }
$api = 'http://127.0.0.1:8000/api'
Invoke-RestMethod -Method Post -Uri "$api/session/sample" -Headers $headers
$body = @{ question = 'Mẫu đơn xin bảo lưu kết quả học tập có mã gì?'; method = 'hybrid' } | ConvertTo-Json
Invoke-RestMethod -Method Post -Uri "$api/query" -Headers $headers -ContentType 'application/json; charset=utf-8' -Body ([Text.Encoding]::UTF8.GetBytes($body))
```

Errors include an `error` message. Empty questions or missing uploads use 400, empty sessions use 409 with `EMPTY_SESSION`, oversized files use 413 and invalid PDFs or schema violations use 422. See the [generated API schema](http://127.0.0.1:8000/openapi.json) for response fields and types.

## Project structure

```text
backend/
  app/
    api/          HTTP routes and dependency injection
    schemas/      Pydantic request and response contracts
    services/     PDF extraction, indexes, session store, RAG and Ollama
    evaluation/   Page metrics, benchmark runner and CSV export
    config.py     Repository-relative settings
    main.py       FastAPI lifespan and routers
  tests/          Unit and integration tests
frontend/
  public/         Original logo and campus artwork
  src/            React screens, API client and styles
  shared/         TypeScript contracts
data/
  samples/        Three fictional academic PDFs
  baseline/       Frozen TypeScript report and text chunks
  dev-questions.json
  eval-questions.json
  eval-results.json
docs/             Screenshots and migration record
scripts/          Windows setup, launch, evaluation and PDF utilities
```

## Testing guide

From the repository root, run the deterministic tests, style checks and frontend build.

```powershell
$python = '.\backend\.venv\Scripts\python.exe'
& $python -m pytest backend/tests -q
& $python -m ruff check backend/app backend/tests scripts
& $python -m ruff format --check backend/app backend/tests scripts
npm.cmd --prefix frontend run build
```

The default suite uses HTTPX ASGI transport. Ollama connection failures, timeouts, missing tags, malformed JSON and invented IDs use MockTransport. The vector mapping test uses synthetic vectors with a real FAISS index. A simulated indexing failure checks rollback. Live tests are opt-in. With both servers running, E5 ready and Qwen installed, run the full suite.

```powershell
$env:HOCVU_LIVE = '1'
$env:HOCVU_WEB = '1'
& $python -m pytest backend/tests -q
```

The full run passed **31 tests**. The website integration test fetches the React entry point, sends requests through the Vite proxy, verifies both Vietnamese examples for all three methods, uploads three PDFs, clears its own session and reads the report and CSV.

A separate hands-on check in Microsoft Edge covered loading samples, submitting both example questions with Hybrid and Semantic, expanding the study leave citation, reloading the report and switching the chart to Recall@5. The screenshots in this README were rendered with headless Chrome.

### Repeat the experiments

```powershell
& $python scripts/evaluate.py --csv .cache/metrics.csv
& $python scripts/compare_chunks.py
& $python scripts/generate_samples.py
```

The evaluation command replaces `data/eval-results.json` with measured results. Use `--mode bm25`, `--mode embedding` or `--mode hybrid` for an isolated run. Unavailable or skipped methods are labeled explicitly. The comparison command reads the frozen chunks without modifying the report. The optional PDF generator reads the original sample content, uses Windows Arial or a supplied `--font`, and writes copies under `.cache/generated`. It refuses to overwrite existing files.

## Limitations

- Nine pages and eight negative questions give coarse estimates. Each negative example changes the rejection rate by 12.5 percentage points.
- A local session ID is not authentication. Sessions expire after one idle hour by default and disappear on restart. Use one worker. The benchmark report is shared.
- Scanned PDFs require OCR before upload. Multi-column layouts and repeated margins can affect extraction.
- The CPU path was exercised. CUDA was not tested. Generation quality still needs human assessment beyond the verified examples.

## Future improvements

- Label a larger collection across institutions, including multiple relevant pages and difficult negative questions.
- Compare shorter clause-aware windows and a reranker on a fresh development split before collecting another held-out benchmark.
- Measure answer faithfulness and citation completeness with human reviewers.
- Add OCR and authenticated persistent storage before a multi-user deployment.
