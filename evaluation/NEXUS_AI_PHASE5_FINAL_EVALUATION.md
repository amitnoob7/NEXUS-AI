# NEXUS AI
# Phase 5 — Final Evaluation Report

**Evaluation date:** 17 December 2026  
**Project:** NEXUS AI — Intelligent Document Workspace  
**Evaluation scope:** Retrieval, answer quality, source verification,
contradiction detection, and cross-document evidence handling.

---

## 1. Project Overview

NEXUS AI is a document-grounded question-answering application
built using Python, Streamlit, Sentence Transformers, FAISS,
and Google's Gemini API.

It supports PDF and DOCX document ingestion, semantic retrieval,
question answering, source references, document summaries,
key-point extraction, insights, and document deletion.

## 2. Retrieval Evaluation

A 25-question evaluation dataset was used across two indexed documents.

| Metric | Baseline result |
|---|---:|
| Questions | 25 |
| Answerable questions | 21 |
| Unanswerable questions | 4 |
| Average document-level precision | 88.10% |
| Average document-level recall | 88.10% |
| Average retrieval time | 0.0465 seconds |

These are document-level retrieval measurements, not claim-level
evidence precision or recall.

### Retrieval threshold experiment

A threshold of 0.30 improved answerable-document recall to 100%
in the tested dataset. However, it also retrieved excessive chunks
for some questions, including unanswerable and cross-document queries.

The application threshold of 0.35 was therefore retained.
No application code was changed as part of this experiment.

## 3. Answer Quality Evaluation

Five selected questions were evaluated qualitatively.

- Four answers were judged successful.
- One cross-document comparison exposed a retrieval limitation.
- Improved prompting and a larger retrieval context improved
  several earlier answers.
- Four unanswerable questions correctly returned the expected
  unavailable-information response in the controlled test.

The sample is too small to establish general answer accuracy.

## 4. Phase 5.2 — Claim-Level Source Verification

A controlled test used Project Atlas evidence.

- Four supported claims were correctly identified as supported.
- Four unsupported claims were correctly identified as not supported.

**Observed result: 8/8 classifications correct.**

This test verifies a small set of claims against one document.
It does not establish general factual verification reliability.

## 5. Phase 5.3 — Contradiction Detection

Four controlled claims were tested against Project Atlas.

The claims explicitly contradicted the documented technology stack.

- Four claims classified as contradicted.
- Evidence was identified from the document's technology-stack section.

**Observed result: 4/4 classifications correct.**

Unmentioned technologies should not automatically be classified
as contradictions. The source must provide actual conflicting evidence.

## 6. Phase 5.4 — Cross-Document Evidence Verification

Two documents were checked independently:

**BANKING DASHBOARD.docx**
- Windows 11
- Microsoft Power BI Desktop
- CSV and Microsoft Excel data sources
- MySQL or SQL Server database options

**PROJECT_ATLAS_TEST.docx**
- Python
- FastAPI
- PostgreSQL
- Docker

Fourteen independent checks were performed:

- 10 source-fact presence checks passed.
- 4 cross-document separation checks passed.
- Zero checks failed.

**Observed result: 14/14 checks passed.**

These checks validate evidence presence and separation.
They do not test the accuracy of a Gemini-generated comparison.

The Gemini comparison request could not be completed because
the API returned HTTP 503 UNAVAILABLE. That test remains pending.

## 7. Performance Observations

An earlier five-question performance run recorded:

- Average retrieval time: approximately 0.1486 seconds.
- Average answer-generation time: approximately 2.2987 seconds.
- Average total time: approximately 2.4474 seconds.

These are small-sample observations, not production benchmarks.
Gemini response time can vary with service availability and demand.

## 8. Overall Findings

The evaluation demonstrates that:

1. Semantic retrieval works on the tested document collection.
2. The application can retrieve relevant information from two
   different document sources.
3. Controlled unsupported-claim and contradiction tests passed.
4. The tested source facts remained separated by document.
5. Lowering the similarity threshold can increase recall while
   introducing excessive context.
6. Cross-document answer generation still needs further testing.

## 9. Known Limitations

- Only two documents were indexed during this evaluation.
- The evaluation dataset contains 25 questions.
- Some verification tests use small, manually selected claim sets.
- Document-level retrieval metrics do not establish claim-level support.
- Gemini's cross-document generation test remains pending.
- API availability and response latency can vary.
- Production-scale reliability, security, and concurrent-user
  performance have not been established.

## 10. Recommended Next Steps

1. Expand the evaluation dataset to at least 100 questions.
2. Add more PDFs and DOCX files with varied structures.
3. Test multi-document answers using Gemini when the API is available.
4. Measure claim-level citation correctness.
5. Evaluate retrieval precision and recall across larger collections.
6. Test malformed files, duplicate uploads, and empty documents.
7. Test application recovery, security, and concurrent usage.
8. Record latency across repeated runs.

## 11. Final Assessment

NEXUS AI has completed a substantial prototype and controlled
evaluation cycle. Its document ingestion, retrieval, answering,
document intelligence, and deletion workflows have been tested.

The Phase 5 results provide encouraging evidence of functionality,
but they do not establish production readiness or universal AI accuracy.

**Assessment: Portfolio-ready prototype, subject to further
evaluation and hardening before production deployment.**
