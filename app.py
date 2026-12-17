import os
import io
import json
import re
import numpy as np
import faiss
import streamlit as st

from pathlib import Path
from pypdf import PdfReader
from docx import Document
from sentence_transformers import SentenceTransformer
from google import genai


# ==========================================
# 1. CONFIGURATION
# ==========================================

st.set_page_config(
    page_title="NEXUS AI | Intelligent Document Workspace",
    page_icon="🌌",
    layout="wide"
)

BASE_DIR = Path("/content/AI_Document_Assistant")
DB_DIR = BASE_DIR / "vector_database"

INDEX_PATH = DB_DIR / "real_document_index.faiss"
METADATA_PATH = DB_DIR / "real_document_metadata.json"

EMBEDDING_MODEL = "sentence-transformers/all-MiniLM-L6-v2"
GEMINI_MODEL = "gemini-3.5-flash-lite"

API_KEY = os.getenv("GEMINI_API_KEY")

if not API_KEY:
    st.error("GEMINI_API_KEY is not configured.")
    st.stop()


# ==========================================
# 2. LOAD BACKEND
# ==========================================

@st.cache_resource
def load_backend():

    model = SentenceTransformer(EMBEDDING_MODEL)

    index = faiss.read_index(str(INDEX_PATH))

    with open(METADATA_PATH, "r") as f:
        metadata = json.load(f)

    client = genai.Client(api_key=API_KEY)

    if index.ntotal != len(metadata):
        raise ValueError("FAISS and metadata counts do not match.")

    if index.d != 384:
        raise ValueError("Unexpected embedding dimensions.")

    return model, index, metadata, client


try:
    model, index, metadata, client = load_backend()
except Exception as e:
    st.error(f"Backend loading failed: {e}")
    st.stop()


# ==========================================
# 3. DOCUMENT CHUNKING
# ==========================================

def create_document_chunks(text, chunk_size=500, overlap=100):

    text = text.strip()

    if not text:
        return []

    chunks = []
    start = 0

    while start < len(text):

        end = start + chunk_size

        chunk = text[start:end].strip()

        if chunk:
            chunks.append(chunk)

        if end >= len(text):
            break

        start = end - overlap

    return chunks


# ==========================================
# 4. DOCUMENT EXTRACTION
# ==========================================

def extract_document(file):

    filename = file.name
    extension = Path(filename).suffix.lower()

    pages = []

    if extension == ".pdf":

        reader = PdfReader(io.BytesIO(file.getvalue()))

        for page_number, page in enumerate(reader.pages, start=1):

            text = page.extract_text() or ""

            if text.strip():
                pages.append((page_number, text))

    elif extension == ".docx":

        document = Document(io.BytesIO(file.getvalue()))

        text = "\n".join(
            paragraph.text
            for paragraph in document.paragraphs
            if paragraph.text.strip()
        )

        if text.strip():
            pages.append(("N/A", text))

    else:
        raise ValueError("Only PDF and DOCX files are supported.")

    return pages


# ==========================================
# 5. ADD NEW DOCUMENTS TO FAISS
# ==========================================

def index_uploaded_document(file):

    filename = file.name

    if any(
        item["document_name"] == filename
        for item in metadata
    ):
        raise ValueError(
            f"{filename} is already indexed. "
            "Use a different filename for a new version."
        )

    pages = extract_document(file)

    if not pages:
        raise ValueError("No readable text found in this document.")

    new_records = []

    for page_number, text in pages:

        chunks = create_document_chunks(text)

        for chunk in chunks:

            chunk_id = len(metadata) + len(new_records) + 1

            new_records.append({
                "document_name": filename,
                "page_number": page_number,
                "chunk_id": chunk_id,
                "source": filename,
                "content": chunk
            })

    if not new_records:
        raise ValueError("No document chunks were generated.")

    texts = [item["content"] for item in new_records]

    embeddings = model.encode(
        texts,
        convert_to_numpy=True
    )

    embeddings = np.asarray(embeddings, dtype=np.float32)

    faiss.normalize_L2(embeddings)

    index.add(embeddings)

    metadata.extend(new_records)

    faiss.write_index(index, str(INDEX_PATH))

    with open(METADATA_PATH, "w") as f:
        json.dump(metadata, f, indent=2)

    return len(new_records)



# ==========================================
# DOCUMENT DELETION
# ==========================================

def delete_document(document_name):

    global index, metadata

    keep_indices = np.array(
        [
            i for i, item in enumerate(metadata)
            if item["document_name"] != document_name
        ],
        dtype=np.int64
    )

    if len(keep_indices) == len(metadata):
        raise ValueError("Document not found.")

    if len(keep_indices) == 0:
        raise ValueError("Cannot delete the last document.")

    vectors = index.reconstruct_n(0, index.ntotal)

    remaining_vectors = np.ascontiguousarray(
        vectors[keep_indices],
        dtype=np.float32
    )

    remaining_metadata = [
        metadata[i] for i in keep_indices
    ]

    new_index = faiss.IndexFlatIP(index.d)

    new_index.add(remaining_vectors)

    if new_index.ntotal != len(remaining_metadata):
        raise ValueError("Updated FAISS and metadata counts do not match.")

    index_temp = str(INDEX_PATH) + ".tmp"
    metadata_temp = str(METADATA_PATH) + ".tmp"

    faiss.write_index(new_index, index_temp)

    with open(metadata_temp, "w") as f:
        json.dump(remaining_metadata, f, indent=2)

    os.replace(index_temp, INDEX_PATH)
    os.replace(metadata_temp, METADATA_PATH)

    index = new_index
    metadata = remaining_metadata

    load_backend.clear()

    return len(remaining_metadata)


# ==========================================
# 6. DOCUMENT SEARCH
# ==========================================

def search_documents(question, top_k=3):

    if index.ntotal == 0 or not metadata:
        return []

    query_embedding = model.encode(
        [question],
        convert_to_numpy=True
    )

    query_embedding = np.asarray(
        query_embedding, dtype=np.float32
    )

    faiss.normalize_L2(query_embedding)

    scores, indices = index.search(
        query_embedding, index.ntotal
    )

    candidates = []
    seen_content = set()

    SIMILARITY_THRESHOLD = 0.35

    for score, idx in zip(scores[0], indices[0]):

        if idx == -1 or float(score) < SIMILARITY_THRESHOLD:
            continue

        item = metadata[idx]
        content = item["content"]
        normalized = " ".join(content.lower().split())

        if normalized in seen_content:
            continue

        seen_content.add(normalized)

        candidates.append({
            "similarity_score": float(score),
            "document_name": item["document_name"],
            "page_number": item["page_number"],
            "content": content
        })

    cross_document = any(
        word in question.lower()
        for word in [
            "compare", "comparison", "difference",
            "differences", "both documents",
            "across documents", "between documents",
            "each document", "all documents"
        ]
    )

    if not cross_document:
        return candidates[:top_k]

    selected = []
    selected_documents = set()

    for result in candidates:
        doc = result["document_name"]

        if doc not in selected_documents:
            selected.append(result)
            selected_documents.add(doc)

        if len(selected) >= top_k:
            return selected

    for result in candidates:
        if result not in selected:
            selected.append(result)

        if len(selected) >= top_k:
            break

    return selected


# ==========================================


# ==========================================
# PHASE 4 - INTELLIGENT MULTI-QUERY RETRIEVAL
# ==========================================

def generate_search_queries(question, chat_history=None):

    if chat_history is None:
        chat_history = []

    history_context = ""

    for message in chat_history[-6:]:
        history_context += (
            f"{message['role'].upper()}: "
            f"{message['content']}\n"
        )

    prompt = f"""
You are an intelligent search-query generator
for an AI document assistant.

Generate 3 different search queries that help retrieve
relevant information from uploaded documents.

RULES:
- Preserve the user's original intent.
- Use different meaningful wording.
- Include important names, technologies, and concepts.
- Make every query standalone and searchable.
- Do not answer the question.
- Do not invent facts.
- Return exactly 3 queries.
- Return one query per line.
- Do not include numbering or explanations.

CONVERSATION HISTORY:
{history_context}

USER QUESTION:
{question}
"""

    response = client.models.generate_content(
        model=GEMINI_MODEL,
        contents=prompt
    )

    if not response.text:
        return [question]

    generated = [
        line.strip(" -*\t")
        for line in response.text.splitlines()
        if line.strip()
    ]

    queries = [question]

    for query in generated:
        query = re.sub(r"^\d+[\.\)]\s*", "", query).strip()

        if query and query.lower() not in {
            q.lower() for q in queries
        }:
            queries.append(query)

        if len(queries) == 4:
            break

    return queries


def multi_query_search(question, top_k=3, chat_history=None):

    queries = generate_search_queries(
        question,
        chat_history
    )

    combined_results = {}

    for query in queries:

        results = search_documents(
            query,
            top_k=max(top_k * 2, 6)
        )

        for result in results:

            key = (
                result["document_name"],
                " ".join(result["content"].lower().split())
            )

            if key not in combined_results:
                combined_results[key] = result

            elif result["similarity_score"] > combined_results[key]["similarity_score"]:
                combined_results[key] = result

    candidates = sorted(
        combined_results.values(),
        key=lambda x: x["similarity_score"],
        reverse=True
    )

    cross_document = any(
        word in question.lower()
        for word in [
            "compare", "comparison", "difference",
            "differences", "both documents",
            "across documents", "between documents",
            "each document", "all documents"
        ]
    )

    if not cross_document:
        return candidates[:top_k]

    selected = []
    selected_documents = set()

    for result in candidates:
        doc = result["document_name"]

        if doc not in selected_documents:
            selected.append(result)
            selected_documents.add(doc)

        if len(selected) >= top_k:
            return selected

    for result in candidates:
        if result not in selected:
            selected.append(result)

        if len(selected) >= top_k:
            break

    return selected


# 7. GEMINI ANSWER GENERATION
# ==========================================

def ask_document_assistant(question, top_k=3, chat_history=None):

    if chat_history is None:
        chat_history = []

    history_context = ""

    for message in chat_history[-6:]:
        role = message["role"].upper()
        content = message["content"]
        history_context += f"{role}: {content}\\n"

    retrieval_question = question

    if history_context.strip():

        rewrite_prompt = f"""
You are a search-query assistant.

Convert the user's latest question into a standalone
document-search question using the conversation history.

Rules:
- Resolve references such as "it", "that", and "which one".
- Preserve the user's actual intent.
- Do not answer the question.
- Do not add facts that are not in the conversation.
- Return only the rewritten search question.

CONVERSATION HISTORY:
{history_context}

LATEST QUESTION:
{question}
"""

        try:
            rewrite_response = client.models.generate_content(
                model=GEMINI_MODEL,
                contents=rewrite_prompt
            )

            if rewrite_response.text:
                retrieval_question = rewrite_response.text.strip()

        except Exception:
            retrieval_question = question

    # PHASE 4: Intelligent multi-query retrieval
    results = multi_query_search(
        retrieval_question,
        top_k=top_k,
        chat_history=chat_history
    )

    if not results:
        return (
            "No relevant information was found "
            "in your documents."
        ), []

    context = ""

    for result in results:
        context += f"""
Source: {result['document_name']}
Page: {result['page_number']}
Content: {result['content']}
"""

    prompt = f"""
You are an AI Document Assistant.

Answer using ONLY the supplied document context.

Use conversation history to understand follow-up questions.
Do not treat previous AI answers as verified document facts.

ACCURACY RULES:
- Clearly distinguish facts explicitly stated in the documents
  from reasonable interpretations.
- Never present an assumption or interpretation as a confirmed fact.
- Do not exaggerate the document's claims or conclusions.
- Do not claim that a tool, dashboard, or process guarantees an outcome
  unless the documents explicitly establish that.
- Explain limitations or uncertainty when relevant.
- If the requested information is unavailable in the supplied
  document context, say so clearly.
- Never invent facts or unsupported statistics.

PREVIOUS CONVERSATION:
{history_context}

DOCUMENT CONTEXT:
{context}

ORIGINAL USER QUESTION:
{question}

Give a clear, understandable answer.
"""

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        if not response.text:
            return (
                "The AI could not generate an answer. "
                "Please try again."
            ), results

        return response.text, results

    except Exception as error:
        error_message = str(error)

        if "503" in error_message or "UNAVAILABLE" in error_message:
            return (
                "Gemini is temporarily experiencing high demand. "
                "Your documents were retrieved successfully, "
                "but answer generation is temporarily unavailable. "
                "Please try again shortly."
            ), results

        return (
            "An error occurred while generating the answer. "
            "Please try again."
        ), results



# ==========================================
# 8. STREAMLIT USER INTERFACE
# ==========================================

st.title("📄 AI Document Assistant")

# ==========================================
# 8. PREMIUM DARK USER INTERFACE
# ==========================================



st.markdown("""
<style>
.stApp {
    background: linear-gradient(135deg, #0b1020 0%, #111827 100%);
    color: #e5e7eb;
}
[data-testid="stSidebar"] {
    background: #0a0f1d;
    border-right: 1px solid #26334d;
}
[data-testid="stSidebar"] * {
    color: #e5e7eb;
}
h1, h2, h3 {
    color: #f8fafc !important;
}
p, label, .stCaption {
    color: #b8c4d9;
}
[data-testid="stMetric"] {
    background: #151f33;
    border: 1px solid #293957;
    padding: 20px;
    border-radius: 14px;
}
[data-testid="stMetricValue"] {
    color: #8b9dff;
}
.stButton > button {
    background: linear-gradient(90deg, #635bff, #8b5cf6);
    color: white;
    border: none;
    border-radius: 10px;
    padding: 10px 22px;
    font-weight: 600;
}
.stButton > button:hover {
    background: linear-gradient(90deg, #5145e5, #7c3aed);
    color: white;
    border: none;
}
.stTextInput input {
    background: #151f33;
    color: white;
    border: 1px solid #354563;
    border-radius: 10px;
}
[data-testid="stFileUploader"] {
    background: #151f33;
    border: 1px dashed #6575b9;
    border-radius: 14px;
    padding: 15px;
}
[data-testid="stExpander"] {
    background: #151f33;
    border: 1px solid #293957;
    border-radius: 10px;
}
hr {
    border-color: #293957;
}
.hero {
    background: linear-gradient(120deg, #202b49, #30234d);
    border: 1px solid #414a78;
    border-radius: 18px;
    padding: 28px;
    margin-bottom: 25px;
}
.hero-label {
    color: #a5b4fc;
    font-size: 12px;
    font-weight: 700;
    letter-spacing: 3px;
}
.hero-title {
    color: #ffffff;
    font-size: 32px;
    font-weight: 800;
    margin-top: 10px;
}
.hero-description {
    color: #cbd5e1;
    font-size: 15px;
}
.section-card {
    background: #151f33;
    border: 1px solid #293957;
    border-radius: 15px;
    padding: 20px;
    margin-bottom: 15px;
}
.status {
    color: #6ee7b7;
    font-weight: 600;
}
.small-note {
    color: #94a3b8;
    font-size: 13px;
}
</style>
""", unsafe_allow_html=True)


# ==========================================
# DOCUMENT INTELLIGENCE FUNCTIONS

def get_document_content(document_name):

    document_chunks = sorted(
        [
            item for item in metadata
            if item["document_name"] == document_name
        ],
        key=lambda item: item["chunk_id"]
    )

    if not document_chunks:
        raise ValueError("Document not found.")

    full_text = document_chunks[0]["content"]

    for previous, current in zip(
        document_chunks,
        document_chunks[1:]
    ):

        previous_text = previous["content"]
        current_text = current["content"]

        overlap = 0

        max_overlap = min(
            len(previous_text),
            len(current_text)
        )

        for size in range(max_overlap, 0, -1):

            if previous_text[-size:] == current_text[:size]:
                overlap = size
                break

        full_text += current_text[overlap:]

    return full_text


def generate_document_summary(document_name):

    full_text = get_document_content(document_name)

    prompt = f"""
You are an expert document analyst.

Create a clear and accurate summary of the document below.

Use ONLY the supplied document content.

Include:
1. Document overview
2. Main purpose
3. Important topics
4. Major findings or proposed solution
5. Expected outcomes

Rules:
- Do not invent information.
- Preserve important facts and terminology.
- Distinguish proposed features from completed features.
- Mention when information is not specified.

DOCUMENT NAME:
{document_name}

DOCUMENT CONTENT:
{full_text}
"""

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        if response.text:
            return response.text

        return "The AI could not generate a summary."

    except Exception as error:
        print("Summary generation error:", str(error))
        return "Summary generation failed. Please try again."


def extract_document_key_points(document_name):

    full_text = get_document_content(document_name)

    prompt = f"""
You are an expert document analyst.

Extract the most important key points from this document.

Organize the answer under:
1. Main objectives
2. Important concepts
3. Key features or modules
4. Technologies and tools
5. Important outcomes

Rules:
- Use only information from the document.
- Do not invent missing details.
- Keep points concise and understandable.
- Clearly identify proposed features.
- Do not describe proposed features as completed.

DOCUMENT NAME:
{document_name}

DOCUMENT CONTENT:
{full_text}
"""

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        if response.text:
            return response.text

        return "Gemini returned an empty response. Please retry."

    except Exception as error:

        error_message = str(error).upper()

        if "503" in error_message or "UNAVAILABLE" in error_message:
            return (
                "Gemini is temporarily experiencing high demand. "
                "Your document is safe. Please retry shortly."
            )

        print("Key-points generation error:", str(error))

        return "Key-points extraction failed due to a temporary error."


def generate_document_insights(document_name):

    full_text = get_document_content(document_name)

    prompt = f"""
You are an expert project and document analyst.

Analyze the supplied document and identify:

1. Problem being addressed
2. Project objectives
3. Proposed solution
4. Main modules or components
5. Technologies and tools
6. Expected outcomes
7. Limitations or missing information

ACCURACY RULES:
- Use only the supplied document.
- Distinguish proposed features from completed features.
- Do not confuse suggested tools with implemented tools.
- Do not invent programming languages, databases or features.
- Clearly state when information is unavailable.
- Do not claim successful implementation without evidence.

DOCUMENT NAME:
{document_name}

DOCUMENT CONTENT:
{full_text}
"""

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        if response.text:
            return response.text

        return "Gemini returned an empty response. Please retry."

    except Exception as error:

        error_message = str(error).upper()

        if "503" in error_message or "UNAVAILABLE" in error_message:
            return (
                "Gemini is temporarily experiencing high demand. "
                "Your document is safe. Please retry shortly."
            )

        print("Document insights error:", str(error))

        return "Document insights generation failed due to a temporary error."


def ask_selected_document(document_name, question):

    if not question or not question.strip():
        return "Please enter a question."

    try:
        full_text = get_document_content(document_name)

    except ValueError:
        return "Selected document was not found."

    prompt = f"""
You are NEXUS AI, an intelligent document assistant.

Answer the user's question using ONLY the selected document.

ACCURACY RULES:
- Do not use information from other documents.
- Do not invent missing information.
- Distinguish proposed features from implemented features.
- Clearly state when the document does not contain the answer.
- Keep the answer clear and understandable.

SELECTED DOCUMENT:
{document_name}

DOCUMENT CONTENT:
{full_text}

USER QUESTION:
{question}
"""

    try:
        response = client.models.generate_content(
            model=GEMINI_MODEL,
            contents=prompt
        )

        if response.text:
            return response.text

        return "Gemini returned an empty response. Please retry."

    except Exception as error:

        error_message = str(error).upper()

        if "503" in error_message or "UNAVAILABLE" in error_message:
            return (
                "Gemini is temporarily experiencing high demand. "
                "Please retry shortly."
            )

        print("Selected-document Q&A error:", str(error))

        return "Unable to generate an answer. Please try again."


# 9. SIDEBAR NAVIGATION
# ==========================================

st.sidebar.markdown("# 🌌 NEXUS AI")
st.sidebar.caption("INTELLIGENT DOCUMENT WORKSPACE")

st.sidebar.markdown("---")

page = st.sidebar.radio(
    "NAVIGATION",
    ["Dashboard", "Upload Documents", "Ask AI", "Document Intelligence"],
    index=0
)

st.sidebar.markdown("---")
st.sidebar.markdown("### SYSTEM STATUS")
st.sidebar.markdown(
    '<p class="status">● Backend connected</p>',
    unsafe_allow_html=True
)

st.sidebar.metric("Document chunks", len(metadata))
st.sidebar.metric("FAISS vectors", index.ntotal)
st.sidebar.metric("Embedding dimensions", index.d)

st.sidebar.markdown("---")
st.sidebar.caption("Powered by Gemini • FAISS • Sentence Transformers")


# ==========================================
# 10. DASHBOARD
# ==========================================

if page == "Dashboard":

    st.markdown("""
    <div class="hero">
        <div class="hero-label">AI-POWERED KNOWLEDGE SYSTEM</div>
        <div class="hero-title">Your Documents. Your Intelligence.</div>
        <div class="hero-description">
            Upload documents, explore information and get intelligent
            answers from your personal knowledge base.
        </div>
    </div>
    """, unsafe_allow_html=True)

    st.subheader("Workspace Overview")

    col1, col2, col3 = st.columns(3)

    with col1:
        st.metric("Indexed Chunks", len(metadata))

    with col2:
        st.metric("FAISS Vectors", index.ntotal)

    with col3:
        st.metric("Vector Dimensions", index.d)

    st.markdown("---")
    st.subheader("Your Knowledge Base")

    documents = sorted({
        item["document_name"] for item in metadata
    })

    if documents:
        st.write(f"**{len(documents)} documents indexed**")

        for document_name in documents:
            st.markdown(
                f'<div class="section-card">📄 '
                f'<strong>{document_name}</strong></div>',
                unsafe_allow_html=True
            )
    else:
        st.info("No documents have been indexed yet.")

    st.markdown("---")
    st.markdown(
        '<p class="small-note">NEXUS AI | Intelligent Document Assistant</p>',
        unsafe_allow_html=True
    )


# ==========================================
# 11. DOCUMENT UPLOAD
# ==========================================

elif page == "Upload Documents":

    st.title("📁 Document Library")
    st.caption("Add PDF and Word documents to your AI knowledge base.")

    st.markdown("""
    <div class="section-card">
        <h3>Upload your documents</h3>
        <p>Supported formats: PDF and DOCX</p>
        <p class="small-note">
            Your documents will be processed, divided into chunks
            and added to the FAISS vector database.
        </p>
    </div>
    """, unsafe_allow_html=True)

    uploaded_files = st.file_uploader(
        "Choose your documents",
        type=["pdf", "docx"],
        accept_multiple_files=True
    )

    if st.button("⚡ Index Uploaded Documents"):

        if not uploaded_files:
            st.warning("Please upload at least one document.")

        else:
            for file in uploaded_files:

                try:
                    with st.spinner(f"Processing {file.name}..."):
                        count = index_uploaded_document(file)

                    st.success(
                        f"Successfully indexed {file.name}: {count} chunks."
                    )

                except Exception as e:
                    st.error(f"{file.name}: {e}")

            st.rerun()

    st.markdown("---")
    st.subheader("Indexed Documents")

    documents = sorted({
        item["document_name"] for item in metadata
    })

    for document_name in documents:

        col1, col2 = st.columns([5, 1])

        with col1:
            st.markdown(
                f'<div class="section-card">📄 {document_name}</div>',
                unsafe_allow_html=True
            )

        with col2:
            if st.button(
                "🗑️",
                key=f"delete_{document_name}",
                help=f"Delete {document_name}"
            ):
                st.session_state["pending_delete"] = document_name

    if st.session_state.get("pending_delete"):

        document_to_delete = st.session_state["pending_delete"]

        st.warning(
            f"Are you sure you want to delete {document_to_delete}?"
        )

        confirm_col, cancel_col = st.columns(2)

        with confirm_col:
            if st.button("Confirm Delete", type="primary"):
                try:
                    remaining = delete_document(document_to_delete)
                    st.session_state.pop("pending_delete", None)
                    st.success(
                        f"Document deleted. Remaining chunks: {remaining}"
                    )
                    st.rerun()
                except Exception as e:
                    st.error(f"Deletion failed: {e}")

        with cancel_col:
            if st.button("Cancel"):
                st.session_state.pop("pending_delete", None)
                st.rerun()


# ==========================================
# 12. AI QUESTION ANSWERING
# ==========================================

elif page == "Ask AI":

    st.title("🤖 AI Assistant")
    st.caption("Ask questions and discover insights from your documents.")

    st.markdown("""
    <div class="section-card">
        <h3>Chat with your documents</h3>
        <p class="small-note">
            Ask questions and continue the conversation with your documents.
        </p>
    </div>
    """, unsafe_allow_html=True)

    if "chat_history" not in st.session_state:
        st.session_state.chat_history = []

    if st.button("🗑️ Clear Conversation"):
        st.session_state.chat_history = []
        st.rerun()

    for message in st.session_state.chat_history:

        with st.chat_message(message["role"]):
            st.markdown(message["content"])

            if message["role"] == "assistant" and message.get("sources"):

                with st.expander("📚 Retrieved Sources"):

                    for source_number, source in enumerate(message["sources"], start=1):


                        st.markdown(
                            f"**[Source {source_number}] "
                            f"{source['document_name']}**"
                        )

                        st.caption(
                            f"Page: {source['page_number']} | "
                            f"Similarity: {source['similarity_score']:.4f}"
                        )

                        st.write(source["content"])

                        st.divider()

    question = st.chat_input(
        "Ask something about your documents..."
    )

    top_k = st.slider(
        "Number of relevant document chunks",
        min_value=1,
        max_value=10,
        value=3
    )

    if question:

        with st.chat_message("user"):
            st.markdown(question)

        st.session_state.chat_history.append({
            "role": "user",
            "content": question
        })

        try:
            with st.spinner(
                "Searching documents and generating your answer..."
            ):

                answer, sources = ask_document_assistant(
                    question,
                    top_k,
                    chat_history=st.session_state.chat_history[:-1]
                )

            with st.chat_message("assistant"):

                st.markdown(answer)

                if sources:

                    with st.expander("📚 Retrieved Sources"):

                        for source_number, source in enumerate(sources, start=1):


                            st.markdown(
                                f"**[Source {source_number}] "
                                f"{source['document_name']}**"
                            )

                            st.caption(
                                f"Page: {source['page_number']} | "
                                f"Similarity: {source['similarity_score']:.4f}"
                            )

                            st.write(source["content"])

                            st.divider()

                else:
                    st.info("No relevant sources were found.")

            st.session_state.chat_history.append({
                "role": "assistant",
                "content": answer,
                "sources": sources
            })

        except Exception as e:
            st.error(f"Question answering failed: {e}")



# 12. DOCUMENT INTELLIGENCE
# ==========================================

elif page == "Document Intelligence":

    st.title("🧠 Document Intelligence")

    st.caption(
        "Understand, summarize and explore individual documents "
        "with AI-powered analysis."
    )

    document_names = sorted(set(
        item["document_name"] for item in metadata
    ))

    if not document_names:

        st.info("Upload a document first to use Document Intelligence.")

    else:

        selected_document = st.selectbox(
            "Select a document",
            document_names,
            key="intelligence_selected_document"
        )

        st.markdown("---")

        tab_summary, tab_points, tab_insights, tab_qa = st.tabs([
            "📄 Summary",
            "🎯 Key Points",
            "💡 Insights",
            "💬 Ask This Document"
        ])

        if "document_intelligence_cache" not in st.session_state:
            st.session_state.document_intelligence_cache = {}

        cache = st.session_state.document_intelligence_cache

        if selected_document not in cache:
            cache[selected_document] = {}

        document_cache = cache[selected_document]

        with tab_summary:

            st.subheader("Document Summary")

            if st.button("Generate Summary", key="generate_document_summary_button"):

                with st.spinner("Analyzing the document..."):
                    document_cache["summary"] = generate_document_summary(selected_document)

            if "summary" in document_cache:
                st.markdown(document_cache["summary"])

        with tab_points:

            st.subheader("Key Points")

            if st.button("Extract Key Points", key="extract_document_points_button"):

                with st.spinner("Extracting important points..."):
                    document_cache["points"] = extract_document_key_points(selected_document)

            if "points" in document_cache:
                st.markdown(document_cache["points"])

        with tab_insights:

            st.subheader("Document Insights")

            if st.button("Generate Insights", key="generate_document_insights_button"):

                with st.spinner("Generating document insights..."):
                    document_cache["insights"] = generate_document_insights(selected_document)

            if "insights" in document_cache:
                st.markdown(document_cache["insights"])

        with tab_qa:

            st.subheader("Ask Questions About This Document")

            user_question = st.text_input(
                "Your question",
                placeholder="Ask something about the selected document...",
                key="selected_document_question"
            )

            if st.button("Ask Document", key="ask_selected_document_button"):

                if not user_question.strip():
                    st.warning("Please enter a question first.")

                else:

                    with st.spinner("Finding the answer in this document..."):

                        document_cache["last_question"] = user_question

                        document_cache["last_answer"] = ask_selected_document(
                            selected_document,
                            user_question
                        )

            if "last_answer" in document_cache:

                st.markdown("**Question:**")
                st.write(document_cache["last_question"])

                st.markdown("**Answer:**")
                st.markdown(document_cache["last_answer"])


# 13. FOOTER
# ==========================================

st.markdown("---")
st.caption(
    "🌌 NEXUS AI | Built with Streamlit, Gemini, FAISS and Python"
)
