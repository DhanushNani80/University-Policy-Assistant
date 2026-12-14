# Testing & Verification Guide

This document details the test strategy, suite structure, and instructions for verifying the **University Policy Assistant**.

---

## 1. Test Architecture Overview

The test suite covers:
- **Unit Testing**: Isolated verification of individual components with isolated databases and mock inputs.
- **Integration Testing**: End-to-end ingestion and question retrieval flows using synthetic policy PDF fixtures.
- **API Contract Testing**: FastAPI endpoints tested via `TestClient`.
- **Frontend Build Validation**: Vite compiler verification.

---

## 2. Test File Breakdown

| Test File | Focus Area | Key Assertions |
| :--- | :--- | :--- |
| `test_pdf_processor.py` | PyMuPDF extraction & page rendering | Preserves 1-based page indexing, handles whitespace normalization, renders valid PNG byte streams, detects out-of-bounds page requests. |
| `test_chunking.py` | Text Chunking Service | Respects chunk size and overlap, preserves document ID, page spans, and chunk sequence numbers without dropping text. |
| `test_sqlite_db.py` | SQLite Database Layer | Validates parameterized CRUD queries, content hash deduplication, transaction handling, and CASCADE foreign key deletions. |
| `test_vector_store.py` | FAISS Vector Store | Verifies L2-normalized Inner Product similarity, search ranking, persistence, and zero-stale vector rebuild. |
| `test_retrieval.py` | Semantic Retrieval Pipeline | Tests input validation, similarity score filtering, and active document verification. |
| `test_citation_service.py` | Citation Verification Engine | Ensures citations link to real retrieved passages and detects/rejects fabricated or hallucinated references. |
| `test_api_endpoints.py` | FastAPI Endpoints | Verifies `/api/health`, `/api/documents`, and `/api/chat/ask` input/output contracts. |
| `test_rag_pipeline.py` | End-to-End RAG Integration | End-to-end ingestion of `academic_regulations_2025.pdf`, retrieval of attendance clauses, answer grounding, and abstention on out-of-domain queries. |

---

## 3. Running Backend Tests

Run the complete test suite using PowerShell:

```powershell
python -m pytest backend/tests -v
```

To run a specific test module:

```powershell
python -m pytest backend/tests/test_pdf_processor.py -v
```

---

## 4. Running Frontend Verification

To verify frontend JSX syntax and production bundling:

```powershell
cd frontend
npm run build
```
