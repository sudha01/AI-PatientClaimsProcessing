# Patient Claims Processing

![Python](https://img.shields.io/badge/Python-3.13-3776AB?logo=python&logoColor=white)
![FastAPI](https://img.shields.io/badge/FastAPI-009688?logo=fastapi&logoColor=white)
![LangGraph](https://img.shields.io/badge/LangGraph-1C3C3C)
![React](https://img.shields.io/badge/React-TypeScript-61DAFB?logo=react&logoColor=black)
![Vite](https://img.shields.io/badge/Vite-646CFF?logo=vite&logoColor=white)
![Tailwind](https://img.shields.io/badge/Tailwind_CSS-06B6D4?logo=tailwindcss&logoColor=white)
![Ollama](https://img.shields.io/badge/Ollama-llama3.2-000000)
![Chroma](https://img.shields.io/badge/Chroma-vector_store-FF6446)
![Docker](https://img.shields.io/badge/Docker-2496ED?logo=docker&logoColor=white)

A local-first demo that ingests patient claim PDFs, extracts structured data with an LLM, checks it against policy
rules (RAG) and business validations, and lets a reviewer approve or correct the result in a web console.
**Synthetic data only; no real PHI.**

## Architecture

![High-level architecture](docs/architecture.png)

### Component view
```mermaid
flowchart LR
    subgraph Client
        UI["React + Vite + TypeScript<br/>Claims console :5173"]
    end

    subgraph API["FastAPI :8000"]
        EP["REST endpoints<br/>/claims, /result, /logs, /pdf, /health"]
    end

    subgraph Floci["Docker: floci-az Azure emulator :4577"]
        BLOB[("Blob<br/>claims-inbound<br/>PDFs + state logs")]
        TABLE[("Table<br/>claims<br/>status + result")]
        QUEUE[["Queue<br/>claim-jobs"]]
    end

    FUI["Docker: floci-az-ui<br/>storage browser"]

    subgraph Worker["LangGraph worker"]
        direction TB
        N1["download"] --> N2["extract_text<br/>(PDF text + OCR)"]
        N2 --> N3["llm_extract"]
        N3 --> N4["retrieve_rules"]
        N4 --> N5["validate"]
        N5 --> N6["save"]
        N6 --> N7["index"]
    end

    OLLAMA["Ollama :11434<br/>llama3.2 + nomic-embed-text"]
    CHROMA[("Chroma<br/>policy rules + claim chunks")]

    UI -- "upload PDF / review" --> EP
    EP -- "PDF + UPLOADED row + job" --> BLOB
    EP --> TABLE
    EP --> QUEUE
    EP -. "202 document_id" .-> UI
    QUEUE -- "poll job" --> N1
    BLOB -- "PDF" --> N1
    N3 <--> OLLAMA
    N4 <--> CHROMA
    N7 --> CHROMA
    N6 -- "SUCCEEDED / NEEDS_REVIEW / FAILED" --> TABLE
    Worker -- "step logs" --> BLOB
    UI -- "poll status, result, logs" --> EP
    FUI -.-> Floci
```

**Flow:** `POST /claims` stores the PDF in Blob `claims-inbound`, writes a Table row (`UPLOADED`), enqueues a job in
`claim-jobs` and returns `202`. The LangGraph worker downloads the PDF, extracts text (OCR fallback for scanned pages),
asks Ollama (`llama3.2`) for schema-validated JSON, retrieves policy rules from Chroma, validates (including
`gross - insurance paid - discount == patient responsibility`) and sets the status to `SUCCEEDED`, `NEEDS_REVIEW` or
`FAILED`. Every step is also written to a per-claim log blob shown in the UI.

The LLM client and vector store sit behind small protocols, so Ollama and Chroma can later be swapped for
Azure OpenAI/Bedrock and Azure AI Search by configuration.

## Technology stack

| Technology | Purpose |
|---|---|
| React + TypeScript | Claims console UI: upload, review, dashboard, logs |
| Vite | Frontend build tool and dev server |
| Tailwind CSS + shadcn-style components | Styling and reusable UI components |
| Python 3.13 | Backend language |
| FastAPI + Uvicorn | REST API for upload, list, review, delete, PDF, result, logs and health |
| Pydantic | Strict JSON schema validation of extracted claim fields |
| LangGraph | Worker pipeline: download, extract_text, llm_extract, retrieve_rules, validate, save, index |
| Ollama (`llama3.2`) | Local LLM that extracts structured claim data |
| Ollama (`nomic-embed-text`) | Embeddings for policy rules and claim search |
| Chroma | Vector store for policy-rule RAG and claim document search |
| pypdfium2 + RapidOCR | PDF text and local OCR for scanned pages and image text |
| Docker | Runs the local cloud emulator containers |
| `floci-az` (Azure emulator, `:4577`) | Local Azure Blob (PDFs, state logs), Table (status, results) and Queue (`claim-jobs`) |
| `floci-az-ui` | Web UI to browse the emulated Blob, Table and Queue data |
| Python Protocols | Swap Ollama/Chroma for Azure OpenAI/Bedrock and Azure AI Search by config |
| pytest (fake store and LLM) | Unit tests with no network needed |
| reportlab | Generates synthetic sample PDFs |
| PowerShell (`scripts/start.ps1`) | Starts the Floci check, policy seeding, worker and API |

### Production mapping (Azure)
| Local | Azure |
|---|---|
| Vite build | Static Web Apps |
| FastAPI and worker | Container Apps (+ Container Registry) |
| floci-az Blob / Table / Queue | Blob Storage / Table Storage / Queue Storage |
| Ollama | Azure OpenAI |
| Chroma | Azure AI Search |
| Local OCR | Document Intelligence |

## Prerequisites
- Python 3.11+ and `pip install -r requirements.txt`
- Floci Azure emulator (`floci-az`, optionally `floci-az-ui`) running in Docker, listening on `:4577`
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

## Email notifications (optional)

The worker emails on `NEEDS_REVIEW`/`FAILED`; the API also emails when a reviewer approves a claim (`PUT /claims/{id}/result` ends `SUCCEEDED`). **Set the variables in both the API and worker terminals** (they are read from environment variables; there is no UI setting yet). It is off unless configured. Gmail needs 2-step verification and an [App Password](https://myaccount.google.com/apppasswords).

```powershell
$env:NOTIFY_TO="you@gmail.com"; $env:SMTP_USER="you@gmail.com"; $env:SMTP_PASSWORD="<app password>"
# optional: $env:NOTIFY_ON="SUCCEEDED,NEEDS_REVIEW,FAILED"; $env:SMTP_HOST="smtp.gmail.com"; $env:SMTP_PORT="587"
```

Send failures are logged on the claim and never change its status. Floci's Communication Services Email only emulates; it does not deliver to Gmail.

## OCR
Floci has no OCR/Document Intelligence service, so OCR runs locally (pypdfium2 + RapidOCR, models ship with the pip
package, no extra binaries). The worker (and `/index`) use each page's text layer and OCR only the pages that have none,
so mixed text/scanned PDFs work. `OCR_MODE=auto|always|off` (default `auto`), `OCR_MAX_PAGES` (default 30).

Multipage: long documents are split into ~8,000-char page chunks, each extracted by the LLM and merged (first patient
name/DOB, union of codes, last amounts, lowest confidence). `GET /claims/{id}/result` also returns `page_count` and
`text_source` (`pdf-text`, `ocr`, `mixed`). Limit: one PDF is treated as one claim (several claims in one PDF are not split).

## Tests
`python -m pytest` (uses fakes, no network needed).
