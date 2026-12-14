"""Tests for question-aware extractive fallback and lexical reranking."""
from app.services.claude_service import ClaudeService
from app.services.retrieval import RetrievedChunk, RetrievalResult, retrieval_service


def _chunk(cid, text, page, score, name="Fee-Concession-Policy-for-Employees-Ward.pdf"):
    return RetrievedChunk(
        citation_id=cid,
        chunk_id=f"id-{cid}",
        document_id="fee-doc",
        document_name=name,
        start_page=page,
        end_page=page,
        chunk_text=text,
        similarity_score=score,
        lexical_score=retrieval_service.lexical_score("placeholder", text),
    )


def test_lexical_score_prefers_matching_passage():
    query = "Does the fee concession cover hostel, mess, and transport fees?"
    hostel = (
        "No Concession: Admission Fee, Application Fee, Placement & Training Fee, "
        "Hostel Fee, Mess Fee, and Transport Fees."
    )
    apply = (
        "Employees who wish to apply for fee concession should do so in the form "
        "Appendix-1 from the HR department."
    )
    assert retrieval_service.lexical_score(query, hostel) > retrieval_service.lexical_score(query, apply)


def test_fallback_uses_question_relevant_chunk_not_first_hit():
    query = "Does the fee concession cover hostel, mess, and transport fees?"
    first = RetrievedChunk(
        citation_id="C1",
        chunk_id="c1",
        document_id="fee-doc",
        document_name="Fee-Concession-Policy-for-Employees-Ward.pdf",
        start_page=3,
        end_page=3,
        chunk_text="Employees who wish to apply for fee concession should do so in Appendix-1 from HR.",
        similarity_score=0.62,
        lexical_score=retrieval_service.lexical_score(query, "Employees who wish to apply for fee concession should do so in Appendix-1 from HR."),
    )
    second = RetrievedChunk(
        citation_id="C2",
        chunk_id="c2",
        document_id="fee-doc",
        document_name="Fee-Concession-Policy-for-Employees-Ward.pdf",
        start_page=2,
        end_page=2,
        chunk_text="No Concession: Admission Fee, Application Fee, Hostel Fee, Mess Fee, and Transport Fees.",
        similarity_score=0.51,
        lexical_score=retrieval_service.lexical_score(
            query,
            "No Concession: Admission Fee, Application Fee, Hostel Fee, Mess Fee, and Transport Fees.",
        ),
    )
    retrieval = RetrievalResult(
        query=query,
        chunks=[first, second],
        formatted_context="",
        has_evidence=True,
        max_score=0.62,
        document_count=1,
    )
    service = ClaudeService()
    answer, sufficient = service._generate_fallback_answer(query, retrieval)
    assert sufficient is True
    assert "Hostel Fee" in answer
    assert "This policy clause addresses the question" not in answer
    assert "Appendix-1" not in answer or "Hostel Fee" in answer


def test_fallback_answers_differ_across_questions():
    service = ClaudeService()
    academic = (
        "Students applying for concession must have secured minimum aggregate of 65% in PCM / PCB "
        "in the last Examination of the Board / University."
    )
    hostel = "No Concession: Admission Fee, Hostel Fee, Mess Fee, and Transport Fees."
    renewal = (
        "Fee Renewal: If the employee is in the service, he/she must apply every year. "
        "Student should maintain a minimum of CGPA > 8."
    )
    apply = "Employees who wish to apply for fee concession should do so in Appendix-1 from the HR department."

    def run(question, texts):
        chunks = []
        for i, text in enumerate(texts, start=1):
            chunks.append(
                RetrievedChunk(
                    citation_id=f"C{i}",
                    chunk_id=f"id{i}",
                    document_id="fee-doc",
                    document_name="Fee-Concession-Policy-for-Employees-Ward.pdf",
                    start_page=i,
                    end_page=i,
                    chunk_text=text,
                    similarity_score=0.5,
                    lexical_score=retrieval_service.lexical_score(question, text),
                )
            )
        retrieval = RetrievalResult(question, chunks, "", True, 0.5, 1)
        answer, _ok = service._generate_fallback_answer(question, retrieval)
        return answer

    texts = [apply, academic, hostel, renewal]
    a = run("What is the minimum academic percentage required for a student to qualify for the fee concession?", texts)
    b = run("Does the fee concession cover hostel, mess, and transport fees?", texts)
    c = run("What are the annual renewal requirements for the fee concession?", texts)
    assert "65%" in a
    assert "Hostel Fee" in b
    assert "CGPA" in c or "every year" in c
    assert a != b != c
    assert "This policy clause addresses the question" not in a


def test_helicopter_question_is_not_supported_by_vehicle_rules():
    query = "What is the university policy on personal helicopter parking?"
    chunk = RetrievedChunk(
        citation_id="C1",
        chunk_id="c1",
        document_id="code",
        document_name="Student-Code-of-Conduct-Policy-of-SRM-University-AP.pdf",
        start_page=18,
        end_page=18,
        chunk_text="Negligent or reckless driving of vehicles on the University premises is prohibited.",
        similarity_score=0.56,
        lexical_score=retrieval_service.lexical_score(
            query,
            "Negligent or reckless driving of vehicles on the University premises is prohibited.",
        ),
    )
    assert retrieval_service.passage_answers_question(query, [chunk]) is False
