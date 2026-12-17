# NEXUS AI - Intelligent Document Workspace

An AI-powered document assistant built with Python, Streamlit, FAISS, Sentence Transformers, and Google Gemini.

## Features

- PDF and DOCX document uploads
- Document text extraction and chunking
- Semantic search using FAISS
- Gemini-powered question answering
- Source references
- Conversational chat history
- Multi-query retrieval
- Document deletion
- Document summaries and key points
- Document insights and individual document Q&A

## Technology Stack

| Component | Technology |
|---|---|
| Programming | Python |
| Interface | Streamlit |
| AI Model | Google Gemini |
| Embeddings | Sentence Transformers |
| Vector Database | FAISS |
| PDF Processing | pypdf |
| DOCX Processing | python-docx |
| Numerical Computing | NumPy |

## Architecture

1. Upload PDF or DOCX documents.
2. Extract and divide text into overlapping chunks.
3. Generate embeddings using Sentence Transformers.
4. Store document vectors in FAISS.
5. Retrieve relevant chunks using semantic search.
6. Send retrieved context to Gemini.
7. Generate grounded answers with source references.

## Installation

Clone the repository:

```bash
git clone YOUR_GITHUB_REPOSITORY_URL
cd NEXUS_AI
```

Install dependencies:

```bash
pip install -r requirements.txt
```

## API Configuration

Set your Gemini API key as an environment variable.

Windows PowerShell:

```powershell
$env:GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
```

Linux or macOS:

```bash
export GEMINI_API_KEY="YOUR_GEMINI_API_KEY"
```

Never commit API keys to GitHub.

## Run Application

```bash
streamlit run app.py
```

## Phase 5 Evaluation

The prototype was evaluated using two sample documents and a 25-question retrieval dataset.

- Retrieval precision: 88.10%
- Retrieval recall: 88.10%
- Unanswerable-question handling: 4/4 controlled tests passed.
- Claim verification: 8/8 controlled tests passed.
- Contradiction checks: 4/4 controlled tests passed.
- Independent cross-document evidence checks: 14/14 passed.

These are small-scale controlled results, not production-level guarantees. Cross-document answer generation showed a retrieval limitation.

## Current Limitations

- Requires an existing FAISS database.
- Evaluation uses a small dataset.
- Gemini availability and latency depend on the external service.
- Production deployment and larger-scale testing remain future work.

## Future Improvements

- Configurable database paths.
- Automatic first-run database initialization.
- Improved cross-document retrieval.
- Authentication and user-specific document storage.
- Larger automated evaluation datasets.

## Security

- Use environment variables for API keys.
- Do not commit credentials or private documents.
- Vector databases are excluded from this repository.

## Project

**NEXUS AI - Intelligent Document Workspace**

Built with Python, Streamlit, FAISS, Sentence Transformers, and Google Gemini.