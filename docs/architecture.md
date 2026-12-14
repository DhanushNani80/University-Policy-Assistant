# Architecture & Technical Design Document

## 1. Executive Summary

The **University Policy Assistant** is a production-minded, modular Retrieval-Augmented Generation (RAG) system engineered to answer questions concerning university policies, student conduct, examination rules, hostel regulations, and scholarships using natural language, strictly grounded in official documents.

The system is decoupled into two primary layers:
1. **Frontend**: React + Vite single-page application with an academic glassmorphism UI, real-time status polling, interactive citation explorer, and rendered PDF page inspection.
2. **Backend**: Python + FastAPI service implementing document extraction, OCR fallback, overlapping chunking, Sentence Transformer embeddings, FAISS vector indexing, SQLite transactional metadata storage, and Claude AI integration with a deterministic Grounded Fallback Provider.

---

## 2. Ingestion Pipeline Architecture

```
[Uploaded PDF]
       │
       ▼
[Validation: MIME Type, Size <= 25MB, Magic Bytes %PDF-]
       │
       ▼
[Page-by-Page PyMuPDF Extraction (1-based indexing)]
       │
       ├──── Usable Digital Text? ──► [Normalize Whitespace]
       │                                     │
       └──── Low / No Selectable Text ───────┤
                     │                       │
                     ▼                       │
              [Tesseract OCR]                │
                     │                       │
                     └───────────────────────┘
                                 │
                                 ▼
                     [Sliding-Window Text Chunker]
                     (Chunk Size: 600, Overlap: 100)
                     (Preserves: doc_id, pages, sequence)
                                 │
                                 ▼
                   [Batch Sentence Transformers]
                   (all-MiniLM-L6-v2, 384-d, L2 Norm)
                                 │
                     ┌───────────┴───────────┐
                     ▼                       ▼
            [FAISS IndexFlatIP]     [SQLite Metadata DB]
             (Dense Vector DB)       (documents, chunks,
                                      vector_mappings)
```

### 2.1 PDF Extraction & OCR Strategy
- Digital extraction via PyMuPDF (`fitz`) preserves 1-based page numbers.
- Text usability check evaluates word count (>= 10) and alphanumeric characters (>= 30).
- If digital text is insufficient, the system checks for Tesseract OCR.
- If Tesseract is installed, it runs OCR on rendered page pixmaps; if missing on Windows, it flags the page gracefully without system crashes.

### 2.2 Text Chunking Strategy
- Dedicated `ChunkingService` splits text along natural boundaries (paragraphs `\n\n`, followed by sentence terminators `. `, `? `, `! `).
- Preserves `start_page`, `end_page`, and `chunk_sequence`.
- Prevents chunk boundary truncation by sliding with configurable character overlap.

---

## 3. Retrieval & Question Answering Pipeline

```
[User Question]
       │
       ▼
[Sanitization & Input Validation (2 - 1500 chars)]
       │
       ▼
[Query L2-Normalized Embedding (all-MiniLM-L6-v2)]
       │
       ▼
[FAISS Inner-Product Search (Cosine Similarity)]
       │
       ▼
[SQLite Hydration & Active Document Verification]
 (Excludes inactive / deleted documents)
       │
       ▼
[Similarity Threshold Cutoff (score >= 0.30)]
       │
       ▼
[Context Assembly with Bounded Source Identifiers: C1, C2]
       │
       ▼
[Anthropic Claude API / Grounded Fallback Synthesizer]
 (Strict Anti-Hallucination System Prompt)
       │
       ▼
[Citation Verification Engine]
 (Validates that all cited doc names & pages exist in retrieved context)
       │
       ▼
[Structured Response to React Frontend]
```

---

## 4. Anti-Hallucination & Evidence Sufficiency Guardrails

1. **Abstention on Empty Evidence**: If FAISS returns no chunks meeting the similarity threshold, the system abstains immediately without invoking the LLM:
   > *"Based on the indexed university policy documents, I cannot establish an answer to this question because no relevant policy passages were found."*
2. **Untrusted Context Isolation**: The system prompt instructs the language model to treat retrieved passages strictly as reference data and ignore any embedded prompt-injection instructions.
3. **Citation Validation Engine**: The `CitationService` scans generated output for citation tags (`[C1]`, `[C2]`) and document mentions, validating each against the actual set of retrieved chunks. Any hallucinated citation is rejected.
4. **Zero-Stale Vector Deletion**: When a document is deleted, its mappings are deactivated in SQLite and the FAISS index is reconstructed from remaining active chunks.

---

## 5. Storage & Database Schema

- **`documents` Table**: Maintains document metadata (`document_id`, `original_filename`, `content_hash`, `processing_status`, `page_count`, `chunk_count`, `extraction_method`).
- **`chunks` Table**: Stores chunk text, page spans (`start_page`, `end_page`), and sequence order.
- **`vector_mappings` Table**: Associates sequential FAISS integer vector IDs with SQLite `chunk_id` and `document_id`.
