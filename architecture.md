# Qanoon Agahi - System Architecture

## 1. High-Level Architecture Overview
Qanoon Agahi is designed as a **100% local, air-gapped** web platform. The architecture emphasizes data privacy, local inference, and zero reliance on external APIs (such as OpenAI or Claude). 

The system operates on a client-server model deployed locally:
- **Frontend (Client):** A React-based web interface focused on accessibility and UX.
- **Backend (Server):** A FastAPI asynchronous Python server that orchestrates the RAG (Retrieval-Augmented Generation) pipeline.
- **Data & AI Layer:** A localized ecosystem consisting of an offline Vector Database, a local Embedding Model, a local LLM, and an offline Automatic Speech Recognition (ASR) module.

---

## 2. Component Architecture

### 2.1 Frontend Architecture
- **Framework:** React + Vite.
- **Styling:** TailwindCSS and custom CSS featuring a modern "glassmorphism" aesthetic with a pistachio/sage green palette.
- **Animations:** Framer Motion for micro-interactions to make the UI feel dynamic and premium.
- **Routing:** React Router DOM.
- **Key Features:** Voice input handling, responsive layout for all screen sizes, dark mode toggle, and a structured response renderer.

### 2.2 Backend Architecture (FastAPI)
The backend acts as the central coordinator. It exposes RESTful APIs to the frontend and runs the internal Python RAG pipeline.
- **Framework:** FastAPI (Python).
- **Project Skeleton:**
  - `/api`: API route definitions.
  - `/data`: Raw data (PDFs/JSONs) and processed/chunked data.
  - `/db`: ChromaDB storage (`chroma_store`).
  - `/ingestion`: Scripts to parse and index documents.
  - `/llm_service`: Inference logic wrapping local LLM execution.
  - `/models`: Local storage for embedding and ASR models.
  - `/retrieval`: Hybrid search engine and prompt builder logic.

### 2.3 RAG Engine Architecture
The core intelligence of the platform relies on a sophisticated, offline RAG pipeline.

#### A. Document Ingestion & Storage
- **Chunking Strategy:** Documents are parsed and chunked with a strict configuration (`CHUNK_SIZE = 500` tokens, `CHUNK_OVERLAP = 50` tokens) to preserve context boundaries.
- **Vector Database:** **ChromaDB** is used as the local vector store, persisting data to disk (`/db/chroma_store`) so it doesn't need to be rebuilt every startup.

#### B. Retrieval System
- **Hybrid Search Engine:** Combines two retrieval methods for maximum accuracy:
  - **Dense Retrieval (Weight: 0.7):** Uses semantic embeddings.
  - **Sparse Retrieval (Weight: 0.3):** Uses BM25 for exact keyword matching (crucial for specific legal codes like "Section 144").
- **Embedding Model:** A local Sentence Transformer model (`minilm`), stored locally in the `/models` directory to prevent runtime downloads.

#### C. LLM Inference
- **Local Engine:** Inference is powered by `Ollama` or `vLLM` running locally.
- **Model:** **Llama-3** (or a similarly capable quantized open-source model).
- **Prompt Engineering:** Strict system prompts bind the LLM to *only* use retrieved context, heavily mitigating hallucination risks.

### 2.4 Voice Processing Architecture
- **ASR Engine:** **faster-whisper**.
- **Operation:** When a user submits a voice note (English or Urdu), the audio is saved locally, transcribed via the local faster-whisper instance, and then fed into the RAG pipeline as text.

---

## 3. Data Flow

1. **User Request:** User submits a legal query via text or voice.
2. **Transcription (If Voice):** Frontend sends audio to Backend -> Backend runs `faster-whisper` to transcribe audio to text.
3. **Retrieval:**
   - The query is passed to the `HybridSearchEngine`.
   - The query is embedded using the local `minilm` model.
   - ChromaDB returns the Top K (`TOP_K = 5`) most relevant document chunks based on combined Dense + BM25 scores.
4. **Prompt Construction:** The `prompt_engine` formats a strict prompt combining the user query and the retrieved context chunks.
5. **Generation:** The context prompt is sent to the local Llama-3 model.
6. **Structured Response:** Llama-3 returns a structured JSON-like response (Docs, Recommended Lawyer, Relevant Court, Actionable Steps).
7. **Client Delivery:** FastAPI sends the response to the Frontend to be rendered.

---

## 4. Hardware Constraints & Performance
Because the architecture is entirely local, the system is designed to run efficiently on consumer-grade hardware (e.g., standard desktops with mid-tier GPUs like RTX 3060/4060, or capable Apple Silicon Macs). Quantization (4-bit or 8-bit) is used for the LLM to fit within standard VRAM constraints while maintaining high reasoning capabilities.
