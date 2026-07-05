# Qanoon Agahi - Comprehensive Project Documentation

## 1. Executive Summary & Project Vision
**Qanoon Agahi** (Legal Rights Awareness Platform) is an AI-powered web platform specifically designed for the Pakistani public. Its core mission is to make reliable legal awareness and rights guidance accessible to every citizen. 

By operating entirely offline on local hardware, it guarantees **100% privacy** (air-gapped), removes reliance on expensive third-party APIs, and empowers users of all technical skill levels through a highly accessible UI and Urdu/English text and voice capabilities.

The platform explicitly provides *actionable awareness*—guiding users on documents to prepare, courts to visit, and types of lawyers to consult—rather than drafting binding legal petitions.

---

## 2. Project Status & Roadmap Structure
The project is divided into iterative phases.
- **Phase 1 (Completed):** UI/UX design, frontend prototypes, glassmorphism aesthetic, authentication scaffolding, and dashboard wireframes.
- **Phase 2 (Pending/In Progress):** Local Knowledge Base & RAG Infrastructure (ChromaDB, chunking, data ingestion).
- **Phase 3 (Pending):** Local LLM Integration & Structured Prompts (Llama 3 integration via Ollama/vLLM).
- **Phase 4 (Pending):** Core API Service & Frontend Wiring (FastAPI bridging).
- **Phase 5 (Pending):** Voice Support Integration (faster-whisper for offline ASR).
- **Phase 6 (Pending):** Query Translation Router (Urdu-to-English mapping before retrieval).

---

## 3. Data Parsing & Strategy

### 3.1 What Data is Used?
The platform uses a carefully curated offline corpus:
- The Constitution of Pakistan.
- Pakistan Penal Code (PPC).
- Frequently Asked legal Questions (FAQs).
- Specific procedural laws (e.g., how to register an FIR).

### 3.2 How Data is Parsed
Data is managed through the backend `ingestion/` module.
- **Extraction:** Raw PDFs and JSONs are extracted and cleaned.
- **Chunking Algorithm:** Documents are split using strict limits to maintain context.
  - `CHUNK_SIZE`: 500 tokens.
  - `CHUNK_OVERLAP`: 50 tokens (ensures legal sentences split across chunks don't lose meaning).
- **Embedding:** Chunks are vectorized using a local `minilm` sentence-transformer model and stored in **ChromaDB**.

---

## 4. Technical Skeleton & Implementation

### 4.1 Backend (`/backend`)
- `api/`: FastAPI route definitions.
- `config.py`: Centralized configuration (paths, chunk sizes, weights).
- `data/`: `raw/` for PDFs, `processed/` for chunked texts.
- `db/chroma_store/`: Persistent local vector database.
- `ingestion/`: Pipeline scripts for PDF parsing and ChromaDB populating.
- `retrieval/`: Contains the `HybridSearchEngine` (Dense + Sparse/BM25) and Prompt Builders.
- `llm_service/`: Connects to Llama-3 to generate responses.
- `pipeline.py`: The orchestrator that ties retrieval, prompting, and generation together.

### 4.2 Frontend (`/frontend`)
- Built with **React** and **Vite**.
- Styled using **TailwindCSS** to rapidly build out the pistachio/sage green glassmorphic design system.
- Components include Hero sections, interactive sidebars, authentication wizards, and a Chat Interface with a structured response component.

---

## 5. Technology Choices & Justification

### 5.1 Why Llama-3?
- **Working:** Llama-3 is a state-of-the-art open-source LLM. It is loaded locally in quantized formats (4-bit/8-bit) using Ollama/vLLM, allowing it to run entirely in local VRAM without external API calls.
- **Why we used it:** It has exceptionally strong reasoning, instruction-following capabilities, and formatting consistency (crucial for returning structured JSON-like answers).
- **Alternatives Considered & Rejected:**
  - *OpenAI GPT-4 / Anthropic Claude:* Rejected entirely due to the strict 100% offline/air-gapped privacy constraints. User data cannot leave the local machine.
  - *Mistral 7B / Llama-2:* While good, Llama-3 offers significantly better nuance and instruction adherence for complex legal constraints, resulting in fewer hallucinations.

### 5.2 Why ChromaDB?
- **Working:** An open-source vector embedding database that stores the vectorized legal corpus and runs locally.
- **Why we used it:** It is lightweight, supports Python natively, and persists to disk seamlessly (`/db/chroma_store`) without needing a separate Docker container for the DB server.
- **Alternatives Considered & Rejected:**
  - *Pinecone:* Cloud-only, violates the air-gap constraint.
  - *Qdrant / Milvus:* Excellent, but heavier. ChromaDB was chosen for minimal setup complexity on consumer hardware.

### 5.3 Why Hybrid Search?
- **Working:** Combines Dense Search (Semantic embeddings via `minilm`, weight: 0.7) and Sparse Search (BM25 keyword matching, weight: 0.3).
- **Why we used it:** Legal queries often rely on exact keywords (e.g., "PPC Section 302"). Dense embeddings alone might fail to match exact numbers/codes, prioritizing general thematic similarity. BM25 catches the exact keywords, while Dense catches the semantic intent.

### 5.4 Why faster-whisper?
- **Working:** An optimized implementation of OpenAI's Whisper model that runs locally on CPU/GPU.
- **Why we used it:** It perfectly handles Urdu and English offline audio transcription extremely fast.
- **Alternatives Considered & Rejected:** Google Speech-to-Text (Cloud API, violates privacy).

---

## 6. Final Product Vision (UX/UI & Workflows)

### 6.1 The Interface
- **Aesthetic:** A modern, highly accessible "glassmorphism" aesthetic built around calming Pistachio and Sage green colors.
- **Typography:** Large, readable fonts designed to assist non-technical users and the elderly.
- **Layout:** A clean landing page transitions into a Chat Interface. 

### 6.2 The User Journey
1. A citizen visits the platform (served locally).
2. They click the microphone icon and speak in Urdu: *"Mein police me shikayat kaise darj karun?"* (How do I file a police complaint?).
3. The platform processes this locally (faster-whisper), translates/routes the query, and performs a Hybrid Search against the Pakistani Constitution and FAQs.
4. Llama-3 synthesizes the retrieved text.
5. The citizen receives a **Structured, Actionable Answer**, not a wall of text:
   - **Relevant Law:** CrPC Section 154.
   - **Recommended Lawyer:** Criminal Defense Lawyer.
   - **Relevant Court:** Local Magistrate / Police Station.
   - **Steps:** 1. Visit the local SHO. 2. Provide a written application. 3. Ensure you receive an FIR copy.

---

## 7. Ethics, Privacy, Security & Constraints

### 7.1 Absolute Privacy (Air-Gapped)
The most critical security feature of Qanoon Agahi is its **Zero Data Exfiltration Policy**. The system is completely air-gapped from cloud AI providers. Sensitive legal queries never leave the citizen's / organization's local server.

### 7.2 Strict Hallucination Mitigation (Ethics)
AI hallucinations in the legal domain are dangerous. To mitigate this:
- The system operates strictly as a RAG (Retrieval-Augmented Generation) pipeline.
- The system prompt physically restricts Llama-3 from answering out of its own weights. If the answer is not in the retrieved ChromaDB chunks, the LLM is instructed to explicitly state: *"I cannot find the exact procedure for this in the provided legal database."*

### 7.3 Constraints
- **Not a Lawyer Replacement:** The system explicitly states it provides legal *awareness*, not binding legal *advice*. It guides citizens to the right professional rather than drafting documents that could harm their case if legally flawed.
- **Hardware Bound:** Because it runs locally, generation speed and model size are constrained by the hosting machine's RAM and VRAM.

---
*This document contains the complete context required for understanding, expanding, or integrating with the Qanoon Agahi platform.*
