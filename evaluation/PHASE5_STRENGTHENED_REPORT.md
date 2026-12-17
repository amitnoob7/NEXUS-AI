
# NEXUS AI — Phase 5 Strengthened Evaluation

**Evaluation date:** 17 December 2026

## 1. Baseline Retrieval Evaluation

| Metric | Result |
|---|---:|
| Total questions | 25 |
| Answerable questions | 21 |
| Unanswerable questions | 4 |
| Average precision | 88.10% |
| Average recall | 88.10% |
| Unanswerable retrieval rate | 100% |
| Average retrieval time | 0.0465 seconds |

Precision and recall are document-level metrics.

## 2. Retrieval Threshold Experiment

The experimental threshold of 0.30 recovered all expected
documents for the answerable evaluation questions.

However, lowering the threshold also increased irrelevant
retrieved content. Some unanswerable questions retrieved many
chunks despite the requested facts being absent.

The experiment does not justify changing the frozen Phase 4
application's threshold automatically.

## 3. Unanswerable Question Tests

All four tested unanswerable questions received the expected
response:

"Information not available in the provided documents."

Result: 4 out of 4 passed.

This is a limited test, not proof that hallucinations are
eliminated.

## 4. Representative Answer Quality

Four of five selected answer tests passed.

The failed test was a cross-document technology comparison.
The retrieval process selected an overview chunk for the
Banking Dashboard instead of the technical-details chunk.

## 5. Cross-Document Retrieval

Project Atlas technologies identified:
- Python
- FastAPI
- PostgreSQL
- Docker

Banking Dashboard technical details confirmed in the source:
- Microsoft Power BI Desktop
- CSV and Excel data sources
- MySQL or SQL Server
- Windows 11

The comparison was incomplete because the correct Banking
Dashboard evidence was not selected.

## 6. Limitations

- Only 25 evaluation questions were used.
- Only two documents were indexed.
- The cross-document category contains three questions.
- Project Atlas is a small test document with two chunks.
- Document-level retrieval metrics do not verify every factual
  claim in generated answers.
- Performance measurements are based on a small evaluation.

## 7. Next Improvements

1. Improve evidence selection for cross-document questions.
2. Evaluate source support at the individual claim level.
3. Expand the evaluation dataset and document collection.
4. Repeat latency tests across multiple runs.
5. Re-test answerability safeguards on a larger dataset.

## Conclusion

Phase 5 identified measurable retrieval strengths and
limitations in NEXUS AI. The results support further
experimentation, but do not establish production-level
reliability.

The Phase 4 application and its existing backups remain
unchanged by this evaluation report.
