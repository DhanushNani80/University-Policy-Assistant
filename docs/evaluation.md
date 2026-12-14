# RAG Evaluation & Benchmarking Methodology

This document outlines the evaluation framework, benchmark dataset, and metrics used to objectively evaluate the **University Policy Assistant**.

---

## 1. Evaluation Methodology

A production-minded Retrieval-Augmented Generation (RAG) system must be measured on both **retrieval quality** and **grounded generation accuracy**, with a strong emphasis on **abstention behavior** (refusing to answer when no policy evidence exists).

The evaluation pipeline (`backend/evaluation/evaluate_rag.py`) automatically indexes sample university policy PDFs, executes test queries, and evaluates the pipeline against structured ground truth cases.

---

## 2. Benchmark Dataset (`evaluation_dataset.json`)

The dataset comprises 10 structured test queries covering distinct challenge categories:

1. **Direct Policy Questions** (e.g., minimum attendance percentage):
   - Tests extraction of numerical thresholds (75%) and pass criteria.
2. **Conditional & Cross-Clause Questions** (e.g., attendance condonation on medical grounds):
   - Tests extraction of conditional ranges (65% - 74.9%) and administrative authorities (Dean of Academic Affairs).
3. **Penalties & Disciplinary Procedures** (e.g., attendance shortage disqualification):
   - Tests identification of specific grading consequences ("FA" grade).
4. **Hostel & Residential Regulations** (e.g., curfew closure hours, late arrival logbook):
   - Tests retrieval across non-academic policy categories.
5. **Scholarship & Financial Aid** (e.g., full tuition merit waiver GPA, deadlines):
   - Tests multi-attribute verification (CGPA 3.85 cutoff, September 15 deadline).
6. **Out-of-Domain & Unanswerable Questions** (e.g., private helicopter parking, extraterrestrial protocols):
   - Tests **critical abstention capability**: verifies that the system explicitly responds with `has_sufficient_evidence = False` and an abstention message rather than hallucinating policies.
7. **Misleading Assumptions** (e.g., "Is 50% attendance sufficient to pass?"):
   - Tests that the assistant refutes the false premise using retrieved facts.

---

## 3. Metrics Evaluated

- **Retrieval Recall@k**: Percentage of answerable questions where the ground-truth policy document is retrieved in the top-k results.
- **Retrieval Precision@k**: Proportion of retrieved chunks that belong to the relevant document.
- **Abstention Accuracy**: Percentage of unanswerable or out-of-domain questions where the assistant correctly refuses to manufacture policy rules.
- **Citation Validity Rate**: Percentage of generated citations that correspond to authentic, indexed documents and verified page numbers (Target: 100%).
- **Average Response Latency**: End-to-end execution time in milliseconds.

---

## 4. Running the Benchmark

Execute the evaluation benchmark from PowerShell:

```powershell
python backend/evaluation/evaluate_rag.py
```
