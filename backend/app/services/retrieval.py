"""Semantic retrieval service for finding relevant policy passages."""
from __future__ import annotations

import logging
import re
from dataclasses import dataclass
from typing import Dict, List, Optional, Set

from app.config import settings
from app.database.models import DocumentRecord
from app.database.sqlite_db import db
from app.services.embedding_service import embedding_service
from app.services.vector_store import vector_store

logger = logging.getLogger(__name__)

GENERIC_QUERY_TERMS = {
    "what", "are", "the", "is", "for", "in", "to", "of", "and", "a", "an",
    "university", "policies", "policy", "regarding", "rules", "regulations",
    "does", "say", "about", "can", "how", "do", "which", "where", "who", "any",
    "please", "tell", "me", "explain", "describe", "give", "with", "from",
    "this", "that", "these", "those", "there", "their", "been", "being",
    "into", "onto", "over", "under", "between", "when", "will", "would",
    "should", "could", "must", "need", "needed", "official", "answer",
    "based", "according", "under", "apply", "applies", "condition",
}

QUERY_SYNONYMS = {
    "procedure": {"procedure", "process", "steps", "protocol", "how", "report", "reporting", "submit", "file", "complaint", "application", "apply"},
    "reporting": {"report", "reporting", "submit", "complaint", "notify", "escalate", "file", "allegation"},
    "violation": {"violation", "breach", "misconduct", "malpractice", "offence", "offense", "disciplinary", "infractions"},
    "policy": {"policy", "policies", "regulation", "regulations", "rule", "rules", "code", "conduct"},
    "attendance": {"attendance", "absent", "absence", "present", "condonation", "shortage"},
    "hostel": {"hostel", "residence", "residential", "dormitory", "curfew", "warden", "night-out"},
    "scholarship": {"scholarship", "scholarships", "financial", "aid", "tuition", "waiver", "merit", "concession"},
    "exam": {"exam", "examination", "examinations", "malpractice", "assessment", "grading"},
    "cgpa": {"cgpa", "gpa", "grade", "grades", "grading", "sgpa"},
    "probation": {"probation", "academic", "tutoring"},
    "curfew": {"curfew", "gate", "late", "entry", "lock"},
    "visitor": {"visitor", "visitors", "guest", "lounge"},
    "concession": {"concession", "concessions", "waiver", "tuition", "fee", "fees"},
    "renewal": {"renewal", "renew", "annual", "yearly", "every", "year"},
    "employee": {"employee", "employees", "staff", "teaching", "non-teaching", "permanent"},
    "percentage": {"percentage", "percent", "aggregate", "%"},
    "mess": {"mess", "meal", "meals", "canteen"},
    "transport": {"transport", "transportation", "bus"},
    "apply": {"apply", "application", "appendix", "form", "hr"},
    "eligibility": {"eligibility", "eligible", "qualify", "qualification", "criteria", "conditions"},
}


@dataclass
class RetrievedChunk:
    citation_id: str
    chunk_id: str
    document_id: str
    document_name: str
    start_page: int
    end_page: int
    chunk_text: str
    similarity_score: float
    lexical_score: float = 0.0
    combined_score: float = 0.0

    @property
    def page_display(self) -> str:
        """Formatted page display string."""
        if self.start_page == self.end_page:
            return f"Page {self.start_page}"
        return f"Pages {self.start_page}-{self.end_page}"


@dataclass
class RetrievalResult:
    query: str
    chunks: List[RetrievedChunk]
    formatted_context: str
    has_evidence: bool
    max_score: float
    document_count: int


class RetrievalService:
    def keyword_search(self, query: str, limit: int = 10) -> List[RetrievedChunk]:
        """Fallback keyword search using SQLite LIKE.
        Returns a list of RetrievedChunk objects matching any of the query terms.
        """
        # Split query into words, ignore very short ones
        terms = [t for t in re.findall(r"[a-z0-9%]+", query.lower()) if len(t) > 2]
        if not terms:
            return []
        # Build OR LIKE clauses
        like_clauses = " OR ".join(["chunk_text LIKE ?" for _ in terms])
        params = [f"%{t}%" for t in terms]
        sql = f"SELECT chunk_id, document_id, chunk_text, start_page, end_page FROM chunks WHERE {like_clauses} LIMIT ?"
        params.append(limit)
        with db.get_connection() as conn:
            cur = conn.execute(sql, params)
            rows = cur.fetchall()
        results = []
        for row in rows:
            # Approximate lexical_score as proportion of terms present
            text = row["chunk_text"]
            present = sum(1 for t in terms if t in text.lower())
            lexical = present / len(terms) if terms else 0.0
            results.append(RetrievedChunk(
                citation_id="",
                chunk_id=row["chunk_id"],
                document_id=row["document_id"],
                document_name=self._get_doc_name(row["document_id"]),
                start_page=row["start_page"],
                end_page=row["end_page"],
                chunk_text=text,
                similarity_score=0.0,
                lexical_score=lexical,
                combined_score=self.combined_relevance(0.0, lexical),
            ))
        return results

    def _get_doc_name(self, document_id: str) -> str:
        doc = db.get_document(document_id)
        return doc.original_filename if doc else ""

    """Orchestrates query validation, vector search, chunk hydration, and context formatting.
    
    Adjusted to provide more permissive retrieval for better answer coverage and added detailed logging.
    """
    
    def validate_query(self, query: str) -> str:
        """Sanitize and validate user query.
        """
        if not query or not query.strip():
            raise ValueError("The query cannot be empty.")
        q = query.strip()
        if len(q) < 2:
            raise ValueError("The query is too short to process.")
        if len(q) > 1500:
            raise ValueError("The query exceeds the maximum allowed length of 1500 characters.")
        return q
    
    def tokenize(self, text: str) -> Set[str]:
        return set(re.findall(r"[a-z0-9%]+", (text or "").lower()))
    
    def content_terms(self, query: str) -> Set[str]:
        tokens = self.tokenize(query) - GENERIC_QUERY_TERMS
        expanded = set(tokens)
        for word in list(tokens):
            for key, group in QUERY_SYNONYMS.items():
                if word == key or word in group:
                    expanded |= group
        return expanded
    
    def lexical_score(self, query: str, chunk_text: str) -> float:
        """Overlap between distinctive query terms and a passage, in [0, 1]."""
        terms = self.content_terms(query)
        if not terms:
            return 0.0
        chunk_tokens = self.tokenize(chunk_text)
        chunk_lower = (chunk_text or "").lower()
        matched = 0
        for term in terms:
            if term in chunk_tokens or term in chunk_lower:
                matched += 1
            elif term in {"percentage", "percent", "%"} and re.search(r"\d+\s*%", chunk_text or ""):
                matched += 1
        return matched / len(terms)
    
    def combined_relevance(self, cosine: float, lexical: float) -> float:
        """Blend dense similarity with lexical overlap. Scores are not treated as calibrated probabilities."""
        return (0.55 * float(cosine or 0.0)) + (0.45 * float(lexical or 0.0))
    
    def passage_answers_question(self, query: str, chunks: List[RetrievedChunk]) -> bool:
        """Determine if retrieved passages are sufficiently relevant.
        
        The original strict lexical gate caused many valid results to be filtered out.
        This version lowers the thresholds slightly to improve recall while still protecting
        against completely off‑topic chunks.
        """
        if not chunks:
            return False
        terms = self.content_terms(query)
        distinctive = {t for t in terms if len(t) >= 5 or t.isdigit() or t in {"mess", "%", "cgpa", "hostel"}}
        if not distinctive:
            distinctive = terms
        if not distinctive:
            return True
        weak_terms = {
            "personal", "required", "minimum", "academic", "student", "students",
            "campus", "official", "question", "specific", "current", "related",
            "cover", "include", "including", "conditions", "condition",
        }
        must_have = {t for t in distinctive if t not in weak_terms}
        if not must_have:
            must_have = distinctive
        union_text = " ".join(c.chunk_text.lower() for c in chunks)
        best_lexical = max(c.lexical_score for c in chunks)
        def _term_in_text(term: str) -> bool:
            if term in {"percentage", "percent", "%"}:
                return bool(re.search(r"\d+\s*%", union_text) or term in union_text)
            return term in union_text
        must_hits = sum(1 for term in must_have if _term_in_text(term))
        if must_hits == 0:
            return False
        # Relaxed thresholds: lower lexical requirement and allow single must‑have hit.
        if best_lexical < 0.05 and must_hits < 1:
            return False
        return True
    
    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        threshold: Optional[float] = None
    ) -> RetrievalResult:
        """Execute semantic retrieval pipeline for a user question.
        """
        clean_query = self.validate_query(query)
        top_k = top_k or settings.RETRIEVAL_TOP_K
        # Use a slightly lower default threshold to improve recall; can still be overridden via env.
        default_threshold = settings.SIMILARITY_THRESHOLD
        if default_threshold > 0.15:
            default_threshold = 0.15
        threshold = threshold if threshold is not None else default_threshold
        
        query_emb = embedding_service.embed_query(clean_query)
        candidate_k = max(top_k * 3, 12)
        search_hits = vector_store.search(
            query_vector=query_emb,
            top_k=candidate_k,
            similarity_threshold=threshold,
        )
        
        logger.info(
            "Retrieval query=%r embedding_model=%s hits=%s threshold=%s",
            clean_query,
            embedding_service.model_name,
            len(search_hits),
            threshold,
        )
        if not search_hits:
            return RetrievalResult(
                query=clean_query,
                chunks=[],
                formatted_context="",
                has_evidence=False,
                max_score=0.0,
                document_count=0,
            )
        chunk_ids = [hit[0] for hit in search_hits]
        score_map = {hit[0]: hit[1] for hit in search_hits}
        chunk_records = db.get_chunks_by_ids(chunk_ids)
        chunk_map = {c.chunk_id: c for c in chunk_records}
        ordered_chunks = [chunk_map[cid] for cid in chunk_ids if cid in chunk_map]
        
        doc_cache: Dict[str, DocumentRecord] = {}
        retrieved_items: List[RetrievedChunk] = []
        for chunk in ordered_chunks:
            doc_id = chunk.document_id
            if doc_id not in doc_cache:
                doc = db.get_document(doc_id)
                if doc:
                    doc_cache[doc_id] = doc
            doc = doc_cache.get(doc_id)
            if not doc or doc.processing_status != "INDEXED":
                continue
            score = score_map.get(chunk.chunk_id, 0.0)
            lexical = self.lexical_score(clean_query, chunk.chunk_text)
            retrieved_items.append(RetrievedChunk(
                citation_id="",
                chunk_id=chunk.chunk_id,
                document_id=doc.document_id,
                document_name=doc.original_filename,
                start_page=chunk.start_page,
                end_page=chunk.end_page,
                chunk_text=chunk.chunk_text,
                similarity_score=score,
                lexical_score=lexical,
                combined_score=self.combined_relevance(score, lexical),
            ))
        
        # Detailed per‑chunk logging (avoid logging full text if very large)
        for item in retrieved_items:
            snippet = item.chunk_text[:200].replace("\n", " ")
            logger.debug(
                "Chunk %s doc=%s pages=%s-%s cosine=%.4f lexical=%.4f combined=%.4f snippet='%s'",
                item.citation_id or item.chunk_id,
                item.document_name,
                item.start_page,
                item.end_page,
                item.similarity_score,
                item.lexical_score,
                item.combined_score,
                snippet,
            )
        
        retrieved_items.sort(
            key=lambda item: (item.combined_score, item.lexical_score, item.similarity_score),
            reverse=True,
        )
        retrieved_items = retrieved_items[:top_k]
        for idx, item in enumerate(retrieved_items, start=1):
            item.citation_id = f"C{idx}"
        if not retrieved_items:
            return RetrievalResult(
                query=clean_query,
                chunks=[],
                formatted_context="",
                has_evidence=False,
                max_score=0.0,
                document_count=0,
            )
        has_evidence = self.passage_answers_question(clean_query, retrieved_items)
        if not has_evidence:
            logger.info(
                "Retrieval judged insufficient for query=%r top_cosine=%.4f top_lexical=%.4f",
                clean_query,
                retrieved_items[0].similarity_score,
                retrieved_items[0].lexical_score,
            )
            # Return the context anyway so the LLM can attempt an answer.
            # The `has_evidence` flag will inform the frontend.
        
        context_blocks = []
        for item in retrieved_items:
            logger.info(
                "Retrieved [%s] cosine=%.4f lexical=%.4f combined=%.4f doc=%s pages=%s-%s",
                item.citation_id,
                item.similarity_score,
                item.lexical_score,
                item.combined_score,
                item.document_name,
                item.start_page,
                item.end_page,
            )
            block = (
                f"--- SOURCE [{item.citation_id}] ---\n"
                f"Document: {item.document_name}\n"
                f"Location: {item.page_display}\n"
                f"Content:\n{item.chunk_text}\n"
            )
            context_blocks.append(block)
        formatted_context = "\n".join(context_blocks)
        max_score = retrieved_items[0].similarity_score if retrieved_items else 0.0
        unique_docs = len(set(item.document_id for item in retrieved_items))
        return RetrievalResult(
            query=clean_query,
            chunks=retrieved_items,
            formatted_context=formatted_context,
            has_evidence=has_evidence,
            max_score=max_score,
            document_count=unique_docs,
        )
    """Orchestrates query validation, vector search, chunk hydration, and context formatting."""

    def validate_query(self, query: str) -> str:
        """Sanitize and validate user query."""
        if not query or not query.strip():
            raise ValueError("The query cannot be empty.")
        q = query.strip()
        if len(q) < 2:
            raise ValueError("The query is too short to process.")
        if len(q) > 1500:
            raise ValueError("The query exceeds the maximum allowed length of 1500 characters.")
        return q

    def tokenize(self, text: str) -> Set[str]:
        return set(re.findall(r"[a-z0-9%]+", (text or "").lower()))

    def content_terms(self, query: str) -> Set[str]:
        tokens = self.tokenize(query) - GENERIC_QUERY_TERMS
        expanded = set(tokens)
        for word in list(tokens):
            for key, group in QUERY_SYNONYMS.items():
                if word == key or word in group:
                    expanded |= group
        return expanded

    def lexical_score(self, query: str, chunk_text: str) -> float:
        """Overlap between distinctive query terms and a passage, in [0, 1]."""
        terms = self.content_terms(query)
        if not terms:
            return 0.0
        chunk_tokens = self.tokenize(chunk_text)
        chunk_lower = (chunk_text or "").lower()
        matched = 0
        for term in terms:
            if term in chunk_tokens or term in chunk_lower:
                matched += 1
            elif term in {"percentage", "percent", "%"} and re.search(r"\d+\s*%", chunk_text or ""):
                matched += 1
        return matched / len(terms)

    def combined_relevance(self, cosine: float, lexical: float) -> float:
        """Blend dense similarity with lexical overlap. Scores are not treated as calibrated probabilities."""
        return (0.55 * float(cosine or 0.0)) + (0.45 * float(lexical or 0.0))

    def passage_answers_question(self, query: str, chunks: List[RetrievedChunk]) -> bool:
        """True only when retrieved text shares distinctive terms with the question.

        Cosine similarity is not treated as a probability. Related-but-off-topic
        passages (for example vehicle rules for a helicopter question) can score
        above 0.5, so a lexical gate is required.
        """
        if not chunks:
            return False
        terms = self.content_terms(query)
        distinctive = {t for t in terms if len(t) >= 5 or t.isdigit() or t in {"mess", "%", "cgpa", "hostel"}}
        if not distinctive:
            distinctive = terms
        if not distinctive:
            return True

        weak_terms = {
            "personal", "required", "minimum", "academic", "student", "students",
            "campus", "official", "question", "specific", "current", "related",
            "cover", "include", "including", "conditions", "condition",
        }
        must_have = {t for t in distinctive if t not in weak_terms}
        if not must_have:
            must_have = distinctive

        union_text = " ".join(c.chunk_text.lower() for c in chunks)
        best_lexical = max(c.lexical_score for c in chunks)

        def _term_in_text(term: str) -> bool:
            if term in {"percentage", "percent", "%"}:
                return bool(re.search(r"\d+\s*%", union_text) or term in union_text)
            return term in union_text

        must_hits = sum(1 for term in must_have if _term_in_text(term))
        if must_hits == 0:
            return False
        if best_lexical < 0.10 and must_hits < 2:
            return False
        return True

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        threshold: Optional[float] = None
    ) -> RetrievalResult:
        """Execute semantic retrieval pipeline for a user question."""
        clean_query = self.validate_query(query)
        top_k = top_k or settings.RETRIEVAL_TOP_K
        threshold = threshold if threshold is not None else settings.SIMILARITY_THRESHOLD

        query_emb = embedding_service.embed_query(clean_query)
        candidate_k = max(top_k * 3, 12)
        search_hits = vector_store.search(
            query_vector=query_emb,
            top_k=candidate_k,
            similarity_threshold=threshold
        )

        logger.info(
            "Retrieval query=%r embedding_model=%s hits=%s threshold=%s",
            clean_query,
            embedding_service.model_name,
            len(search_hits),
            threshold,
        )

        if not search_hits:
            return RetrievalResult(
                query=clean_query,
                chunks=[],
                formatted_context="",
                has_evidence=False,
                max_score=0.0,
                document_count=0
            )

        chunk_ids = [hit[0] for hit in search_hits]
        score_map = {hit[0]: hit[1] for hit in search_hits}
        chunk_records = db.get_chunks_by_ids(chunk_ids)
        chunk_map = {c.chunk_id: c for c in chunk_records}
        ordered_chunks = [chunk_map[cid] for cid in chunk_ids if cid in chunk_map]

        doc_cache: Dict[str, DocumentRecord] = {}
        retrieved_items: List[RetrievedChunk] = []

        for chunk in ordered_chunks:
            doc_id = chunk.document_id
            if doc_id not in doc_cache:
                doc = db.get_document(doc_id)
                if doc:
                    doc_cache[doc_id] = doc

            doc = doc_cache.get(doc_id)
            if not doc or doc.processing_status != "INDEXED":
                continue

            score = score_map.get(chunk.chunk_id, 0.0)
            lexical = self.lexical_score(clean_query, chunk.chunk_text)
            retrieved_items.append(RetrievedChunk(
                citation_id="",
                chunk_id=chunk.chunk_id,
                document_id=doc.document_id,
                document_name=doc.original_filename,
                start_page=chunk.start_page,
                end_page=chunk.end_page,
                chunk_text=chunk.chunk_text,
                similarity_score=score,
                lexical_score=lexical,
                combined_score=self.combined_relevance(score, lexical),
            ))

        retrieved_items.sort(
            key=lambda item: (item.combined_score, item.lexical_score, item.similarity_score),
            reverse=True,
        )
        retrieved_items = retrieved_items[:top_k]
        for idx, item in enumerate(retrieved_items, start=1):
            item.citation_id = f"C{idx}"

        if not retrieved_items:
            return RetrievalResult(
                query=clean_query,
                chunks=[],
                formatted_context="",
                has_evidence=False,
                max_score=0.0,
                document_count=0
            )

        has_evidence = self.passage_answers_question(clean_query, retrieved_items)
        if not has_evidence:
            logger.info(
                "Retrieval judged insufficient for query=%r top_cosine=%.4f top_lexical=%.4f",
                clean_query,
                retrieved_items[0].similarity_score,
                retrieved_items[0].lexical_score,
            )
            return RetrievalResult(
                query=clean_query,
                chunks=[],
                formatted_context="",
                has_evidence=False,
                max_score=retrieved_items[0].similarity_score,
                document_count=0
            )

        context_blocks = []
        for item in retrieved_items:
            logger.info(
                "Retrieved [%s] cosine=%.4f lexical=%.4f combined=%.4f doc=%s pages=%s-%s",
                item.citation_id,
                item.similarity_score,
                item.lexical_score,
                item.combined_score,
                item.document_name,
                item.start_page,
                item.end_page,
            )
            block = (
                f"--- SOURCE [{item.citation_id}] ---\n"
                f"Document: {item.document_name}\n"
                f"Location: {item.page_display}\n"
                f"Content:\n{item.chunk_text}\n"
            )
            context_blocks.append(block)

        formatted_context = "\n".join(context_blocks)
        max_score = retrieved_items[0].similarity_score if retrieved_items else 0.0
        unique_docs = len(set(item.document_id for item in retrieved_items))

        return RetrievalResult(
            query=clean_query,
            chunks=retrieved_items,
            formatted_context=formatted_context,
            has_evidence=True,
            max_score=max_score,
            document_count=unique_docs
        )


retrieval_service = RetrievalService()
