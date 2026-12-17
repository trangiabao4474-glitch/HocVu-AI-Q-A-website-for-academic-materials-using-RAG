# Migration record

The original working folder had no Git metadata. The migration started with a byte-checked local backup of 39 files. The local backup, legacy working tree and private environment are excluded by .gitignore. Neither the old backend nor the recovery copy is a runtime dependency.

## Original application

Express handled HTTP and multipart uploads with Multer. PDF.js returned page text. The old splitter grouped clauses near 560 characters and used page-local IDs. The keyword index used a custom BM25 implementation with positive IDF and a special rule for small corpora. Transformers.js served a quantized Xenova E5 ONNX model. Its first semantic query could build missing passage embeddings. Vector ranking used dot products over normalized arrays.

Sessions were in memory for six idle hours. The server preferred the session header, then a body or query ID, then a common default ID. A sample activation could replace the existing corpus. Uploading a private PDF replaced sample data, and later files with the same name replaced previous uploads. The UI held eight history items for the current page lifetime.

The old client called Ollama's tags and chat endpoints, allowed another installed tag when the configured model was absent and requested generic JSON. It kept IDs present among the candidates. The workspace also contained a separate Ollama patch. The live TypeScript sources still had the original tag fallback. The new implementation requires an exact configured tag, a valid structured response and valid IDs throughout.

The original five regression tests passed. [The rerun](../data/baseline/baseline-ts.json) used 23 chunks, 32 labeled questions and eight negative questions. BM25 matched all 32 pages in the first five chunks, while ONNX E5 matched 31 and missed Q21. Both rejected 8/8 negatives. This was a retrieval benchmark with no generation step.

## API compatibility

The React client keeps the original camelCase wire format and the `embedding` method key. The new dashboard additionally reads `hybrid`, per-page metrics, timing and rank-one errors. See [the API table](../README.md#api-documentation). Successful operations return 200. Empty questions and missing files return 400, expired or empty corpora return 409 with `EMPTY_SESSION`, oversized files return 413 and unreadable PDFs return 422. Unknown methods and malformed request bodies now fail validation with 422. A concurrent evaluation returns 409. Unexpected server failures return 500 without an internal stack trace in the response.

A missing client ID now gets a random cookie-backed identity. IDs are validated instead of being silently truncated. Session state is isolated per process for one idle hour by default. Writes are serialized per ID. A complete new corpus replaces the old snapshot only after successful construction. Retrieving the old immutable snapshot during an upload cannot mix rows from different indexes. Repeating a sample activation reuses the active sample corpus. Vector rows for previously indexed text are reused on mutations.

## Reproduction

Run the Python test suite and compare the legacy chunk fixture with current PDF extraction using the commands in the README. The 40 evaluation questions and three benchmark PDFs were retained byte for byte. The separate development file only supports threshold selection. The new CSV endpoint exports the last completed evaluation from disk. No legacy results are substituted when a method is unavailable.
