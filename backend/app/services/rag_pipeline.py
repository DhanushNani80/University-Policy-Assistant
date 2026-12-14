"""End-to-End RAG Pipeline for Document Ingestion and Question Answering."""
import hashlib
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Optional

from app.config import settings
from app.database.models import DocumentRecord
from app.database.sqlite_db import db
from app.schemas.chat import ChatResponse
from app.services.chunking import chunking_service
from app.services.claude_service import claude_service
from app.services.embedding_service import embedding_service
from app.services.gemini_service import gemini_service
from app.services.groq_service import groq_service
from app.services.ollama_service import ollama_service
from app.services.citation_service import citation_service
from app.services.pdf_processor import pdf_processor
from app.services.retrieval import RetrievalResult, retrieval_service
from app.services.vector_store import vector_store

logger = logging.getLogger(__name__)


class RAGPipeline:
    """Coordinates document ingestion and grounded question answering workflows."""

    def ingest_document(
        self,
        pdf_path: Path,
        document_id: str,
        original_filename: str,
    ) -> bool:
        """Run the PDF-to-index ingestion pipeline."""
        logger.info("Starting ingestion for document %s ('%s')...", document_id, original_filename)
        existing = db.get_document(document_id)
        if not existing:
            raw_bytes = pdf_path.read_bytes() if pdf_path.exists() else b""
            now_str = datetime.now(timezone.utc).isoformat()
            db.create_document(
                DocumentRecord(
                    document_id=document_id,
                    original_filename=original_filename,
                    stored_filename=pdf_path.name,
                    content_hash=hashlib.sha256(raw_bytes).hexdigest() if raw_bytes else "empty_hash",
                    file_path=str(pdf_path),
                    file_size_bytes=len(raw_bytes),
                    upload_timestamp=now_str,
                    processing_status="PROCESSING",
                    updated_timestamp=now_str,
                )
            )
        else:
            db.update_document_status(document_id, status="PROCESSING")

        try:
            extracted_doc = pdf_processor.process_pdf(
                pdf_path=pdf_path,
                document_id=document_id,
                original_filename=original_filename,
            )
            chunks = chunking_service.chunk_document(extracted_doc)
            if not chunks:
                ocr_hint = ""
                warning_blob = " ".join(extracted_doc.warnings or [])
                if "Tesseract" in warning_blob or extracted_doc.primary_method == "none":
                    ocr_hint = (
                        " This looks like a scanned/image-only PDF. "
                        "Install Tesseract OCR, set TESSERACT_CMD in backend/.env if needed, "
                        "then click Reprocess."
                    )
                err_msg = (
                    "No readable text content could be extracted from this PDF document."
                    + ocr_hint
                )
                db.update_document_status(
                    document_id,
                    status="FAILED",
                    page_count=extracted_doc.total_pages,
                    chunk_count=0,
                    extraction_method=extracted_doc.primary_method,
                    error_message=err_msg,
                )
                logger.error("Ingestion failed for %s: %s", document_id, err_msg)
                return False

            chunk_records = [chunk.to_record() for chunk in chunks]
            db.deactivate_vectors_for_document(document_id)
            db.clear_chunks_for_document(document_id)
            db.insert_chunks(chunk_records)

            texts = [chunk.chunk_text for chunk in chunks]
            embeddings = embedding_service.embed_texts(texts)
            vector_store.add_document_vectors(
                document_id=document_id,
                chunks=chunk_records,
                embeddings=embeddings,
            )
            db.update_document_status(
                document_id=document_id,
                status="INDEXED",
                page_count=extracted_doc.total_pages,
                chunk_count=len(chunks),
                extraction_method=extracted_doc.primary_method,
                indexing_config=settings.EMBEDDING_MODEL_NAME,
                error_message="",
            )
            logger.info(
                "Document %s ('%s') successfully INDEXED (%s pages, %s chunks, method: %s).",
                document_id,
                original_filename,
                extracted_doc.total_pages,
                len(chunks),
                extracted_doc.primary_method,
            )
            return True
        except Exception as exc:
            err_msg = f"Document processing failed: {exc}"
            logger.exception(err_msg)
            db.update_document_status(
                document_id=document_id,
                status="FAILED",
                error_message=err_msg,
            )
            return False

    def answer_question(
        self,
        question: str,
        session_id: Optional[str] = None,
        top_k: Optional[int] = None,
    ) -> ChatResponse:
        """Retrieve policy passages and generate a grounded answer."""
        request_id = str(uuid.uuid4())
        logger.info("RAG request_id=%s question=%s", request_id, question)

        semantic_retrieval = retrieval_service.retrieve(question, top_k=top_k)
        keyword_chunks = retrieval_service.keyword_search(
            question,
            limit=top_k or settings.RETRIEVAL_TOP_K,
        )

        combined_chunks = {chunk.chunk_id: chunk for chunk in semantic_retrieval.chunks}
        for chunk in keyword_chunks:
            if chunk.chunk_id in combined_chunks:
                existing = combined_chunks[chunk.chunk_id]
                if chunk.combined_score > existing.combined_score:
                    existing.lexical_score = chunk.lexical_score
                    existing.combined_score = chunk.combined_score
            else:
                combined_chunks[chunk.chunk_id] = chunk

        merged_chunks = list(combined_chunks.values())
        merged_chunks.sort(
            key=lambda chunk: (
                chunk.combined_score,
                chunk.lexical_score,
                chunk.similarity_score,
            ),
            reverse=True,
        )
        merged_chunks = merged_chunks[: (top_k or settings.RETRIEVAL_TOP_K)]
        for index, chunk in enumerate(merged_chunks, start=1):
            chunk.citation_id = f"C{index}"

        retrieval = RetrievalResult(
            query=semantic_retrieval.query,
            chunks=merged_chunks,
            formatted_context=semantic_retrieval.formatted_context,
            has_evidence=retrieval_service.passage_answers_question(question, merged_chunks),
            max_score=max((chunk.similarity_score for chunk in merged_chunks), default=0.0),
            document_count=len({chunk.document_id for chunk in merged_chunks}),
        )

        if not retrieval.has_evidence:
            model_used = (
                settings.ANTHROPIC_MODEL
                if settings.is_claude_available
                else (
                    settings.OLLAMA_MODEL
                    if settings.LLM_PROVIDER.lower() == "ollama"
                    else "No relevant retrieved evidence"
                )
            )
            return ChatResponse(
                request_id=request_id,
                answer=(
                    "Based on the indexed university policy documents, I cannot establish an answer "
                    "to this question because no relevant policy passages were found."
                ),
                has_sufficient_evidence=False,
                sources=[],
                model_used=model_used,
                retrieval_count=0,
            )

        provider = settings.LLM_PROVIDER.lower()
        if provider == "gemini":
            answer_text, has_sufficient, model_name = gemini_service.generate_grounded_answer(
                query=question,
                retrieval=retrieval,
            )
        elif provider == "groq":
            answer_text, has_sufficient, model_name = groq_service.generate_grounded_answer(
                query=question,
                retrieval=retrieval,
            )
        elif provider == "ollama":
            answer_text, has_sufficient, model_name = ollama_service.generate_grounded_answer(
                query=question,
                retrieval=retrieval,
            )
        else:
            answer_text, has_sufficient, model_name = claude_service.generate_grounded_answer(
                query=question,
                retrieval=retrieval,
            )

        valid_sources = (
            citation_service.validate_citations(answer_text, retrieval.chunks)
            if has_sufficient
            else []
        )
        return ChatResponse(
            request_id=request_id,
            answer=answer_text,
            has_sufficient_evidence=has_sufficient,
            sources=valid_sources,
            model_used=model_name,
            retrieval_count=len(retrieval.chunks),
        )


rag_pipeline = RAGPipeline()
