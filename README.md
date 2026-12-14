# University Policy Assistant

> **An AI-Powered University Policy Question Answering System Using Retrieval-Augmented Generation (RAG)**

---

## 1. Project Overview

The **University Policy Assistant** is a React and FastAPI application for asking natural-language questions about policy PDFs. It extracts and indexes documents locally, retrieves relevant passages, and uses a configurable language model to generate answers with source references. The repository intentionally excludes the local policy-document corpus, database, indexes, and credentials; users provide documents through the application.

---

## 2. Problem Statement

University regulations—covering examination eligibility, attendance criteria, hostel curfews, academic probation, and scholarships—are traditionally buried inside lengthy, disparate PDF documents. Finding answers to specific questions requires manual scanning through dozens of pages, leading to administrative overhead, confusion, and misinterpretation.

Existing generic chatbots frequently hallucinate institutional rules, invent GPA cutoffs, or fabricate dates. The **University Policy Assistant** addresses this challenge through a strict **Retrieval-Augmented Generation (RAG)** architecture with built-in hallucination prevention, evidence sufficiency verification, and traceable source citations.

---

## 3. Project Objectives

- **Policy chat**: Ask questions about indexed PDFs; the frontend displays answers, evidence status, and source references.
- **Document library**: Upload PDFs, track indexing status, reprocess documents, and delete them from the library.
- **Citation inspection**: Open the cited PDF page in the page preview and download the stored PDF.
- **PDF ingestion**: Extract digital text with PyMuPDF and use Tesseract OCR when available for scanned pages.
- **Hybrid retrieval**: Combine normalized Sentence Transformer embeddings and FAISS vector search with lexical keyword search.
- **Local or hosted generation**: Select Ollama, Groq, Gemini, or Anthropic through backend configuration. The Claude service has an extractive fallback when Claude is unavailable.
- **Health reporting**: View API, model/provider, database, vector-store, and OCR status.

---

## 4. Key Features

- **Academic Glassmorphism UI**: High-contrast, clean, responsive design built with React, Vite, and Lucide icons.
- **PyMuPDF Extraction with OCR Fallback**: Digital PDF extraction with page-level tracking, seamlessly falling back to Tesseract OCR for scanned or image-based pages.
- **Sentence Transformer Embeddings**: Pretrained dense vector representation (`all-MiniLM-L6-v2`) with L2 normalization.
- **FAISS Vector Search**: Fast inner-product similarity search corresponding directly to cosine similarity.
- **SQLite Metadata Store**: ACID-compliant, parameterized relational storage with foreign key constraints and WAL mode.
- **Configurable LLM Providers**: Ollama (local), Groq, Google Gemini, or Anthropic Claude can be selected in backend configuration. Claude has an extractive fallback when its API is unavailable.
- **Document Lifecycle**: Upload, process, reprocess, preview, download, and delete policy PDFs through the frontend and API.
- **Citation Validation**: Return source references drawn from retrieved chunks and show the referenced document page.
- **Evaluation Script**: A local script computes retrieval, evidence, citation, and timing measures for its evaluation cases.

---

## 5. System Architecture

```
                                  USER BROWSER
                         ┌─────────────────────────────┐
                         │   React + Vite Frontend     │
                         │ (Chat, Citations, Doc List) │
                         └──────────────┬──────────────┘
                                        │ REST API (JSON / Multipart)
                                        ▼
                         ┌─────────────────────────────┐
                         │    FastAPI Python Backend   │
                         │    (Modular Architecture)   │
                         └──────┬───────────────┬──────┘
                                │               │
                Document Ingestion              Question Answering
                                │               │
          ┌─────────────────────┴───────┐       ├──────────────────────────────┐
          ▼                             ▼       ▼                              ▼
  [PDF Processor]               [Chunking]  [Query Embedding]          [RAG Pipeline]
  - PyMuPDF text                - 600 chars - all-MiniLM-L6-v2         - Top-k Retrieval
  - Tesseract OCR fallback      - 100 overlap (384 dimensions)         - Evidence Threshold
  - PNG Page Renderer           - Page spans                           - Context Formatting
          │                             │                                      │
          └──────────────┬──────────────┘                                      ▼
                         ▼                                     [Configured LLM Provider]
          ┌─────────────────────────────┐                       Ollama / Groq / Gemini / Claude
          │      Storage & Indexing     │◄─────────────────────────────────────┤
          │  - FAISS (Vector Index)     │                                      ▼
          │  - SQLite (Metadata & Maps) │                            [Citation Validator]
          └─────────────────────────────┘
```

---

## 6. Technology Stack & Rationale

| Layer | Technology | Rationale |
| :--- | :--- | :--- |
| **Frontend** | React 18, Vite | Blazing fast build tooling, component-driven UI, modern reactive state management. |
| **Styling** | Vanilla CSS Tokens | Zero runtime overhead, clean responsive layout, custom academic glassmorphism theme. |
| **Backend API** | FastAPI, Uvicorn | High-performance asynchronous REST API with automatic OpenAPI documentation and Pydantic validation. |
| **PDF Extraction** | PyMuPDF (`fitz`) | Fast, accurate digital text extraction and high-resolution page-to-image rendering. |
| **OCR Fallback** | Tesseract OCR (`pytesseract`) | Industry-standard optical character recognition for scanned or flattened PDF pages. |
| **Embeddings** | Sentence Transformers (`all-MiniLM-L6-v2`) | Balanced 384-dimensional dense vectors optimized for semantic similarity. |
| **Vector Search** | FAISS (`faiss-cpu`) | High-performance inner-product vector indexing with persistent storage. |
| **Metadata DB** | SQLite 3 | Embedded, zero-configuration relational database with WAL mode and foreign key enforcement. |
| **LLM Providers** | Ollama, Groq, Google Gemini, Anthropic Claude | Selectable through backend environment settings; Ollama supports local inference. |
| **Test Suite** | Pytest, TestClient | Automated unit and integration testing. |

---

## 7. Prerequisites

Before installing, ensure the following software is present:
- **Python**: 3.10 or newer
- **Node.js**: 18 or newer (includes `npm`)
- **Git**: Installed and available in PATH
- **Ollama** (for local-model inference), with the configured model downloaded
- **Tesseract OCR** (optional; required to OCR scanned/image-only PDFs): [UB-Mannheim Windows Installer](https://github.com/UB-Mannheim/tesseract/wiki)

---

## 8. Windows Installation Instructions

Open **PowerShell** and navigate to your project directory:

```powershell
cd C:\path\to\UROP_GPT_PROJECT
```

### 8.1 Backend Virtual Environment & Dependencies

```powershell
# Create and activate a virtual environment
python -m venv .venv
.\.venv\Scripts\Activate.ps1

# Install backend dependencies
pip install -r backend\requirements.txt
```

### 8.2 Frontend Dependencies

```powershell
# Install frontend dependencies
Set-Location frontend
npm install
Set-Location ..
```

### 8.3 Environment Configuration

Copy the example configuration to `.env`:

```powershell
Copy-Item backend\.env.example backend\.env
```

Open `backend/.env` in your text editor. Key configuration settings:

```ini
# Anthropic API Key (used when LLM_PROVIDER=anthropic)
ANTHROPIC_API_KEY=your_anthropic_api_key_here
ANTHROPIC_MODEL=claude-3-5-sonnet-20241022

# Groq API Key and model (used when LLM_PROVIDER=groq)
GROQ_API_KEY=your_groq_api_key_here
GROQ_MODEL=openai/gpt-oss-120b
LLM_PROVIDER=ollama
OLLAMA_BASE_URL=http://127.0.0.1:11434
OLLAMA_MODEL=qwen2.5:3b

# Server & CORS
HOST=127.0.0.1
PORT=8002
FRONTEND_ORIGIN=http://localhost:5173

# Storage Paths (Created automatically)
DATABASE_PATH=storage/policy_assistant.db
DOCUMENT_STORAGE_DIR=data/documents
FAISS_INDEX_DIR=storage/faiss_index

# Model Parameters
EMBEDDING_MODEL_NAME=sentence-transformers/all-MiniLM-L6-v2
CHUNK_SIZE=600
CHUNK_OVERLAP=100
RETRIEVAL_TOP_K=4
SIMILARITY_THRESHOLD=0.30
```

The example file includes storage, embedding, chunking, and retrieval settings. To use a hosted provider, set `LLM_PROVIDER` to `groq`, `gemini`, or `anthropic` and configure its API key in `backend\.env`. Never put keys in frontend files or commit `.env`.

For Ollama, download the configured model once before starting the backend:

```powershell
ollama pull qwen2.5:3b
```

### 8.4 Tesseract OCR Setup (Windows)

If you plan to ingest scanned PDF pages without digital text:
1. Download the Tesseract installer from UB-Mannheim: `tesseract-ocr-w64-setup-v5.x.x.exe`.
2. Install to default path: `C:\Program Files\Tesseract-OCR\tesseract.exe`.
3. If installed to a non-standard location, set `TESSERACT_CMD` in `backend\.env`:
   ```ini
   TESSERACT_CMD=C:\Program Files\Tesseract-OCR\tesseract.exe
   ```
*Note: If Tesseract is not installed, digital PDFs process normally; scanned pages report a missing OCR dependency.*

---

## 9. Starting the Application

### 9.1 Start the FastAPI Backend

In your first PowerShell terminal:

```powershell
python backend\run_backend.py
```

The backend starts at:
- **API Base**: `http://127.0.0.1:8002`
- **Interactive Swagger Docs**: `http://127.0.0.1:8002/docs`
- **Health Diagnostics**: `http://127.0.0.1:8002/api/health`

### 9.2 Start the React Frontend

In a second PowerShell terminal:

```powershell
Set-Location frontend
npm run dev
```

Open your browser at:
`http://localhost:5173`

---

## 10. Sample University Policy Documents

The project includes a generator for synthetic demonstration policies. The backend generates missing sample files during startup and seeds them into its local database. These are sample content only, not official university rules:

```powershell
python backend\data\generate_sample_pdfs.py
```

This generates four synthetic PDFs in `backend\data\sample_policies\`: academic regulations, hostel conduct, scholarship guidelines, and student conduct. The numeric policy examples in those generated files are fictional and must not be treated as official university policy.

Generated sample PDFs and uploaded documents are local runtime data and are intentionally excluded from Git.

---

## 11. How the RAG Pipeline Works

1. **Document Ingestion**:
   - The user uploads a PDF via the drag-and-drop zone.
   - The file is validated (format `%PDF-`, size <= 25MB) and saved with a unique UUID.
   - PyMuPDF extracts text page-by-page, preserving 1-based page numbers.
   - If selectable text is missing, OCR is triggered automatically.
   - Text is split into sliding-window chunks (600 characters with 100 character overlap) while preserving sentence and page boundaries.
   - Chunks are embedded with `all-MiniLM-L6-v2` into 384-dimensional L2-normalized vectors and inserted into FAISS.
   - Chunk records and vector mappings are stored transactionally in SQLite.
2. **Question Answering**:
   - The user asks a question in the chat interface.
   - The question embedding is generated using the identical model and preprocessing.
   - FAISS searches the index for nearest vectors via Inner Product (Cosine Similarity).
   - Candidate chunks are hydrated from SQLite; deleted or non-indexed documents are filtered out.
   - Bounded context is formatted with explicit source identifiers (`[C1]`, `[C2]`).
   - The configured provider (Ollama, Groq, Gemini, or Claude) receives the retrieved context.
   - The backend checks evidence sufficiency and validates returned source references against retrieved chunks.

---

## 12. Running Tests & Benchmarks

### 12.1 Automated Pytest Suite

Run the backend unit and integration tests:

```powershell
python -m pytest backend\tests -v
```

### 12.2 RAG Evaluation Benchmark

Execute the quantitative benchmark across 10 test cases:

```powershell
python backend\evaluation\evaluate_rag.py
```

The script reports its measured results when run; results depend on the local model, documents, and environment.

---

## 13. REST API Reference

| Method | Endpoint | Description |
| :--- | :--- | :--- |
| `GET` | `/api/health` | System health, indexed document count, vector count, model status. |
| `POST` | `/api/documents/upload` | Upload PDF file; validates, registers, and triggers ingestion. |
| `GET` | `/api/documents` | List all documents and processing statuses. |
| `GET` | `/api/documents/{id}` | Retrieve metadata for a specific document. |
| `GET` | `/api/documents/{id}/status` | Status polling endpoint for background ingestion. |
| `POST` | `/api/documents/{id}/reprocess` | Reprocess and re-index an existing document. |
| `DELETE` | `/api/documents/{id}` | Delete document and rebuild FAISS index to purge stale vectors. |
| `GET` | `/api/documents/{id}/pages/{page}` | Render high-res PNG image of specified PDF page or download file. |
| `POST` | `/api/chat/ask` | Submit policy question; returns grounded answer with validated citations. |

---

## 14. Troubleshooting & Known Limitations

- **Tesseract Not in PATH**: If scanned PDF pages show warnings, verify that Tesseract is installed and specify `TESSERACT_CMD` in `backend\.env`.
- **HuggingFace Symlinks Warning**: On Windows without Developer Mode, `huggingface_hub` displays a warning regarding symlinks; model weights are downloaded and cached normally in regular copy mode.
- **Ollama Not Available**: For `LLM_PROVIDER=ollama`, start Ollama and ensure the configured model is installed. Other providers require their own API keys.
- **Private Data and Credentials**: Local `.env` files, databases, FAISS indexes, uploaded university policies, and generated sample PDFs are excluded from Git. Check the staged file list before publishing, and only upload documents you have permission to share.
