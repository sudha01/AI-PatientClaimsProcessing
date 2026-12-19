# Patient Claims Processing (backend)

Flow: `POST /claims` (PDF) -> Blob `claims-inbound` + Table `claims` (UPLOADED) + Queue `claim-jobs` -> 202.
A LangGraph worker downloads the PDF, extracts text, asks Ollama (`llama3.2`) for structured JSON, retrieves
policy rules from Chroma, validates, and sets the status to `SUCCEEDED`, `NEEDS_REVIEW` or `FAILED`.
Synthetic data only.

## Prerequisites
- Python 3.11+ and `pip install -r requirements.txt`
- Floci Azure emulator listening on `:4577`
- Ollama running, then:
  ```
  ollama pull llama3.2
  ollama pull nomic-embed-text
  ```

## Run
```powershell
powershell -ExecutionPolicy Bypass -File scripts\start.ps1   # checks Floci/Ollama, seeds policies, starts worker + API on :8000
```
Or manually (from the repo root, with `PYTHONPATH=src`):
```
python -m claims.seed_policies
python -m claims.worker
python -m uvicorn claims.app:create_app --factory --port 8000
```
Try it: `curl -F "file=@samples/synthetic-claim.pdf" http://127.0.0.1:8000/claims`

## UI
React + Vite + TypeScript + Tailwind console in `ui/` (needs Node 20+; backend must be running):
```
cd ui
npm install
npm run dev      # http://localhost:5173 (set VITE_API_URL to change the API address)
```
Pages: At a glance (KPIs, donuts, confidence bars), Upload, Documents (review/edit/save/remove), Milestones
(date filters), Risks, Admin (service health).

## API
| Endpoint | Purpose |
|---|---|
| `POST /claims` | Upload a PDF, returns 202 `{document_id, status}` |
| `GET /claims` | List claims, newest first |
| `GET /claims/{id}` | Status and metadata (`error`, `reasons` included) |
| `GET /claims/{id}/result` | Extracted JSON, findings, review reasons |
| `GET /claims/{id}/logs` | Per-step processing log (stored in blob as `{id}.log.jsonl`) |
| `GET /claims/{id}/pdf` | The PDF, inline |
| `PUT /claims/{id}/result` | Save reviewer corrections; re-validates and updates status |
| `DELETE /claims/{id}` | Remove the claim, its PDF and search chunks |
| `GET /health` | `ok`/`degraded` with Floci, Ollama and Chroma checks |

Statuses: `UPLOADED -> PROCESSING -> SUCCEEDED | NEEDS_REVIEW | FAILED`. Invalid model JSON, low confidence
(< 0.7), missing fields or amount mismatches give `NEEDS_REVIEW`. Infrastructure errors are retried via the queue
(`WORKER_MAX_ATTEMPTS`, default 3), then `FAILED` with the reason.

## Configuration
`AZURE_STORAGE_CONNECTION_STRING`, `OLLAMA_URL`, `OLLAMA_CHAT_MODEL`, `OLLAMA_EMBED_MODEL`, `CHROMA_PATH`,
`CORS_ORIGINS`, `LLM_PROVIDER` / `VECTOR_PROVIDER` (`LLMClient` and `VectorStore` protocols in
`claims/interfaces.py`; add an Azure OpenAI/Bedrock or Azure AI Search implementation and register it in
`llm.py` / `vectorstore.py`).

## OCR
Floci has no OCR/Document Intelligence service, so OCR runs locally (pypdfium2 + RapidOCR, models ship with the pip
package, no extra binaries). The worker (and `/index`) use each page's text layer and OCR only the pages that have none,
so mixed text/scanned PDFs work. `OCR_MODE=auto|always|off` (default `auto`), `OCR_MAX_PAGES` (default 30).

Multipage: long documents are split into ~8,000-char page chunks, each extracted by the LLM and merged (first patient
name/DOB, union of codes, last amounts, lowest confidence). `GET /claims/{id}/result` also returns `page_count` and
`text_source` (`pdf-text`, `ocr`, `mixed`). Limit: one PDF is treated as one claim (several claims in one PDF are not split).

## Tests
`python -m pytest` (uses fakes, no network needed).
