# Qanoon Agahi — Comprehensive Project Report

### AI-Powered Legal Rights Awareness Platform for Pakistan

> **Project Type:** Final Year Project (FYP) — University Capstone  
> **Domain:** Legal Technology (LegalTech) × Artificial Intelligence  
> **Status:** Phase 1 Complete (Frontend) · Phases 2–6 In Progress (Backend & AI Pipeline)  
> **Repository:** `haniamubeen/qanoon-agahi`

---

## Table of Contents

1. [Introduction & Background](#1-introduction--background)
2. [Problem Statement](#2-problem-statement)
3. [Proposed Solution](#3-proposed-solution)
4. [Project Objectives](#4-project-objectives)
5. [Target Audience & User Personas](#5-target-audience--user-personas)
6. [System Architecture — High-Level Overview](#6-system-architecture--high-level-overview)
7. [Technology Stack — Complete Breakdown](#7-technology-stack--complete-breakdown)
8. [Frontend — Design, Components & Implementation](#8-frontend--design-components--implementation)
9. [Backend — Server, API & Configuration](#9-backend--server-api--configuration)
10. [Data Layer — Corpus, Parsing & Storage](#10-data-layer--corpus-parsing--storage)
11. [AI & RAG Pipeline — The Core Intelligence](#11-ai--rag-pipeline--the-core-intelligence)
12. [Algorithms & Models — Detailed Technical Analysis](#12-algorithms--models--detailed-technical-analysis)
13. [End-to-End Data Flow — How a Query is Answered](#13-end-to-end-data-flow--how-a-query-is-answered)
14. [Voice Processing — Offline ASR Pipeline](#14-voice-processing--offline-asr-pipeline)
15. [Security, Privacy & Ethical Considerations](#15-security-privacy--ethical-considerations)
16. [Project Methodology & Development Roadmap](#16-project-methodology--development-roadmap)
17. [Testing & Quality Assurance](#17-testing--quality-assurance)
18. [Hardware Requirements & Performance Constraints](#18-hardware-requirements--performance-constraints)
19. [Scope & Limitations](#19-scope--limitations)
20. [Business Perspective & Market Opportunity](#20-business-perspective--market-opportunity)
21. [Future Enhancements & Roadmap](#21-future-enhancements--roadmap)
22. [Team & Contributions](#22-team--contributions)
23. [References & Acknowledgements](#23-references--acknowledgements)

---

## 1. Introduction & Background

**Qanoon Agahi** (قانون آگاہی — literally "Legal Awareness") is an AI-powered, fully offline web platform built to democratize access to legal rights information for Pakistani citizens. The platform enables any user — regardless of education level, language preference, or technical literacy — to ask legal questions in English or Urdu (text or voice) and receive structured, actionable guidance grounded entirely in Pakistani law.

Pakistan faces a severe **access-to-justice gap**. According to the World Justice Project's Rule of Law Index, Pakistan consistently ranks in the bottom quartile globally for civil justice accessibility. Millions of citizens lack basic awareness of their fundamental rights, the correct legal procedures to follow, or the appropriate legal professional to consult. Traditional legal services are prohibitively expensive, geographically concentrated in urban centres, and conducted primarily in English — a language not widely spoken by the general population.

Qanoon Agahi directly addresses this gap by combining state-of-the-art AI technologies — Large Language Models (LLMs), Retrieval-Augmented Generation (RAG), Hybrid Search, Automatic Speech Recognition (ASR), and Natural Language Processing (NLP) — into a single, privacy-preserving platform that runs **entirely on local hardware** with **zero dependence on cloud services or third-party APIs**.

The platform does not replace legal professionals. Instead, it acts as a **first point of contact** — an intelligent legal awareness assistant that tells citizens what laws apply to their situation, what documents they need, what type of lawyer to consult, and which court has jurisdiction, in a language and format they understand.

---

## 2. Problem Statement

The fundamental problem this project addresses is:

> *"How can an ordinary Pakistani citizen — who may be non-technical, non-English-speaking, and unable to afford legal consultation — quickly and privately understand their basic legal rights and the correct procedural steps for their situation?"*

### The Dimensions of the Problem

| Dimension | Description |
|-----------|-------------|
| **Language Barrier** | Pakistani legal texts are written in formal English. The majority of the population speaks Urdu, Punjabi, Sindhi, or Pashto. Legal terminology is inaccessible to laypersons. |
| **Cost Barrier** | A single lawyer consultation in Pakistan costs PKR 2,000–10,000+. For minimum-wage earners (~PKR 32,000/month), this is a significant fraction of their income. |
| **Geographical Barrier** | Quality legal services are concentrated in Lahore, Karachi, and Islamabad. Rural citizens have minimal access. |
| **Awareness Barrier** | Citizens often do not know they *have* rights in a given situation. For example, many are unaware that under Section 154 CrPC, a police station *must* register their FIR upon request. |
| **Privacy Barrier** | Legal questions are deeply personal (domestic violence, divorce, criminal charges). Existing AI assistants like ChatGPT send all queries to cloud servers, where they are logged. Citizens need absolute privacy. |
| **Trust Barrier** | General-purpose chatbots hallucinate — they confidently produce incorrect legal section numbers, fabricated procedures, and misleading guidance. In the legal domain, hallucination is not merely inconvenient; it is **dangerous**. |

---

## 3. Proposed Solution

Qanoon Agahi solves this problem through a **locally-deployed, AI-driven legal awareness platform** with the following core design principles:

1. **100% Offline / Air-Gapped Operation** — All AI models, databases, and processing run on the user's local machine. Zero bytes of user data ever leave the system.

2. **Retrieval-Augmented Generation (RAG)** — Instead of relying on an LLM's internal (often inaccurate) knowledge, every response is generated strictly from a verified corpus of Pakistani legal documents. This dramatically reduces hallucination.

3. **Bilingual Voice & Text Input** — Users can type or speak in English, Urdu (Nastaliq script), or Roman Urdu. The system handles transcription, translation, and retrieval seamlessly.

4. **Structured, Actionable Output** — Rather than outputting a wall of unstructured text, every response is formatted into five actionable sections:
   - **Summary** — A clear explanation of the user's legal situation
   - **Relevant Documents** — The specific laws, acts, or sections that apply
   - **Type of Lawyer** — What kind of legal professional to consult
   - **Appropriate Court** — Which court has jurisdiction
   - **Next Steps** — A step-by-step guide of what to do next

5. **Human-Centred Design** — The UI is designed for non-technical users with large typography, simple navigation, and a calming colour palette.

---

## 4. Project Objectives

| # | Objective | Type |
|---|-----------|------|
| 1 | Build a fully functional, locally-running web application for legal rights awareness | Technical |
| 2 | Implement a Retrieval-Augmented Generation (RAG) pipeline that grounds all answers in Pakistani legal documents | Technical |
| 3 | Achieve near-zero hallucination through strict prompt engineering and multi-stage guardrails | AI/NLP |
| 4 | Support bilingual input (English + Urdu) via both text and voice | Accessibility |
| 5 | Ensure 100% privacy through air-gapped operation with no external API calls | Security |
| 6 | Design an intuitive, accessible UI suitable for non-technical users | UX/UI |
| 7 | Deliver structured, actionable legal guidance (not raw text dumps) | Product |
| 8 | Run efficiently on consumer-grade hardware (mid-tier GPU or Apple Silicon) | Performance |

---

## 5. Target Audience & User Personas

### Primary Users

| Persona | Description | Example Query |
|---------|-------------|---------------|
| **Everyday Citizens** | Individuals facing legal situations for the first time (property disputes, FIR filing, domestic issues). May have limited education. | *"Police ne meri FIR nahi likhi, ab kya karun?"* (Police didn't file my FIR, what do I do now?) |
| **Students** | Law students, political science students, or civic studies learners researching Pakistani legal codes. | *"What is the punishment for defamation under PPC?"* |
| **Professionals** | HR managers, NGO workers, or journalists who need quick legal reference. | *"What are the labour rights for contract workers?"* |
| **Law Firms** | Junior lawyers or paralegals using the platform as a quick reference tool for procedure and jurisdiction lookups. | *"Which court handles juvenile offences under JJSA 2019?"* |

### Secondary Stakeholders

- **Government Bodies** — Could deploy the platform in police stations, courts, or public offices to help citizens understand their rights.
- **NGOs & Legal Aid Organizations** — Could use it as a tool for community legal empowerment.
- **Academic Institutions** — Could use it for legal education and awareness curricula.

---

## 6. System Architecture — High-Level Overview

Qanoon Agahi follows a **three-tier, locally-deployed client-server architecture**:

```
┌──────────────────────────────────────────────────────────────────────┐
│                         USER'S LOCAL MACHINE                         │
│                                                                      │
│  ┌─────────────────────┐        HTTP (localhost)       ┌──────────────────────────┐
│  │    FRONTEND (Client) │ ◄──────────────────────────► │     BACKEND (Server)      │
│  │   React + Vite       │   REST API on port 8000      │    FastAPI + Python       │
│  │   TailwindCSS        │                              │                          │
│  │   Port 5173 (dev)    │                              │  ┌────────────────────┐  │
│  └─────────────────────┘                              │  │   RAG Pipeline      │  │
│                                                        │  │                    │  │
│                                                        │  │  ┌──────────────┐  │  │
│                                                        │  │  │ Guardrails   │  │  │
│                                                        │  │  │ Translator   │  │  │
│                                                        │  │  │ Hybrid Search│  │  │
│                                                        │  │  │ Prompt Engine│  │  │
│                                                        │  │  │ LLM Inference│  │  │
│                                                        │  │  └──────────────┘  │  │
│                                                        │  └────────────────────┘  │
│                                                        │                          │
│  ┌─────────────────────┐                              │  ┌────────────────────┐  │
│  │   OLLAMA Runtime     │ ◄───────────────────────────│  │ Voice (Whisper)    │  │
│  │   Llama 3.1 8B       │   Local inference            │  └────────────────────┘  │
│  └─────────────────────┘                              │                          │
│                                                        │  ┌────────────────────┐  │
│  ┌─────────────────────┐                              │  │  ChromaDB (Vector) │  │
│  │  Embedding Model     │ ◄───────────────────────────│  │  BM25 Index        │  │
│  │  MiniLM (local)      │                              │  └────────────────────┘  │
│  └─────────────────────┘                              └──────────────────────────┘
│                                                                      │
│                    ═══════ ZERO NETWORK TRAFFIC ═══════               │
└──────────────────────────────────────────────────────────────────────┘
```

**Key architectural decisions:**
- All components communicate over `localhost` — no data leaves the machine.
- The LLM (Llama 3.1) runs as a separate process via Ollama, communicating with the Python backend over a local HTTP API.
- The embedding model (MiniLM) is loaded directly into the Python process.
- ChromaDB persists to disk, so the vector index survives restarts without re-ingestion.

---

## 7. Technology Stack — Complete Breakdown

### 7.1 Frontend Technologies

| Technology | Version | Purpose | Why This Choice |
|------------|---------|---------|-----------------|
| **React** | 18.2 | UI component library | Industry-standard for building interactive SPAs. Component-based architecture allows reusable, testable UI pieces. |
| **Vite** | 5.2 | Build tool & dev server | 10–100× faster than Webpack for development. Near-instant HMR (Hot Module Replacement). |
| **TailwindCSS** | 3.4 | Utility-first CSS framework | Rapid UI development with consistent design tokens. Custom colour palettes for brand identity. |
| **React Router DOM** | 7.14.2 | Client-side routing | Enables SPA navigation without full page reloads. |
| **Lucide React** | 0.470 | Icon library | Modern, consistent SVG icon set. Lightweight tree-shakeable imports. |
| **Framer Motion** | 12.38 | Animation library | Declarative animations for smooth UI transitions (installed; integration in progress). |
| **Google Fonts (Inter)** | Weights 300–800 | Typography | Clean, professional, highly readable sans-serif. Excellent for accessibility. |

### 7.2 Backend Technologies

| Technology | Version | Purpose | Why This Choice |
|------------|---------|---------|-----------------|
| **Python** | 3.10+ | Primary backend language | Rich AI/ML ecosystem. First-class support for all AI libraries used. |
| **FastAPI** | ≥0.115 | Web framework | Asynchronous, high-performance Python web framework. Automatic OpenAPI documentation. Pydantic integration for request/response validation. |
| **Uvicorn** | ≥0.30 | ASGI server | Production-grade async server for FastAPI. Supports `--reload` for development. |
| **Pydantic** | ≥2.0 | Data validation | Enforces strict type schemas on API requests and LLM outputs. Catches malformed data before it reaches users. |

### 7.3 AI / ML Technologies

| Technology | Version | Purpose | Why This Choice |
|------------|---------|---------|-----------------|
| **Ollama** | ≥0.4 | Local LLM runtime | One-command setup to serve open-source LLMs locally. Manages GPU/CPU inference, quantization, and model lifecycle. No Docker required. |
| **Llama 3.1 (8B)** | 8B params | Large Language Model | Meta's state-of-the-art open-source LLM. Exceptional instruction-following, reasoning, and JSON formatting capabilities. Runs quantized (4-bit/8-bit) on consumer GPUs. |
| **Sentence Transformers** | ≥3.0 | Embedding model framework | Generates dense vector embeddings for semantic search. Supports multilingual models. |
| **paraphrase-multilingual-MiniLM-L12-v2** | 12 layers, 118M params | Embedding model | Supports 50+ languages including Urdu and English. 384-dimensional embeddings. Lightweight enough to run alongside Llama 3.1. |
| **ChromaDB** | ≥0.5 | Vector database | Lightweight, embedded vector database that persists to disk. No external server needed. Python-native API. |
| **rank-bm25** | ≥0.2.2 | BM25 sparse retrieval | Implements the BM25Okapi algorithm for keyword-based retrieval — critical for exact legal section matching. |
| **OpenAI Whisper** | ≥20231117 | Automatic Speech Recognition | OpenAI's open-source ASR model. Runs locally. Handles English and Urdu transcription. Used for voice input processing. |
| **PyMuPDF (fitz)** | ≥1.24 | PDF text extraction | Fastest Python PDF parser. Handles complex legal document layouts with embedded fonts and Unicode. |

### 7.4 Infrastructure & Tooling

| Technology | Purpose |
|------------|---------|
| **Git** | Version control |
| **Rich** | Beautiful CLI output for debugging and testing the pipeline |
| **NumPy** | Numerical operations for similarity scoring and BM25 |
| **tqdm** | Progress bars for ingestion and embedding processes |
| **python-multipart** | Handles multipart file uploads (voice recordings) in FastAPI |

### 7.5 Technology Dependency Map

```
User Query (Text/Voice)
    │
    ▼
┌─────────────────┐
│ React Frontend   │──── TailwindCSS, Lucide, React Router
│ (Vite dev server)│──── MediaRecorder API (voice capture)
└────────┬────────┘
         │ HTTP POST (localhost:8000)
         ▼
┌─────────────────┐
│ FastAPI Backend   │──── Pydantic (validation)
│ (Uvicorn ASGI)   │──── python-multipart (file uploads)
└────────┬────────┘
         │
    ┌────┴────────────────────────────────┐
    │                                      │
    ▼ (if voice)                           ▼ (if text)
┌──────────┐                        ┌──────────────┐
│ Whisper   │ ─── transcribe ──►    │ Guardrails    │◄── Ollama (Llama 3.1)
│ (base)    │                       │ check_nonsense│
└──────────┘                        └──────┬───────┘
                                           │ (if VALID)
                                           ▼
                                    ┌──────────────┐
                                    │ Translator    │◄── Ollama (Llama 3)
                                    │ Urdu→English  │
                                    └──────┬───────┘
                                           │
                                           ▼
                                    ┌──────────────────────────┐
                                    │ Hybrid Search Engine      │
                                    │ ┌────────┐ ┌───────────┐ │
                                    │ │Dense    │ │Sparse     │ │
                                    │ │ChromaDB │ │BM25Okapi  │ │
                                    │ │(MiniLM) │ │(rank-bm25)│ │
                                    │ └────┬───┘ └─────┬─────┘ │
                                    │      └──RRF Fusion──┘     │
                                    └──────────┬───────────────┘
                                               │ Top-K chunks
                                               ▼
                                    ┌──────────────┐
                                    │ Prompt Engine │ ─── Language detection
                                    │ build_prompt  │ ─── Few-shot examples
                                    └──────┬───────┘
                                           │ (system + user prompt)
                                           ▼
                                    ┌──────────────┐
                                    │ LLM Inference │◄── Ollama (Llama 3.1)
                                    │ generate_resp │──── Quality Gate
                                    │               │──── JSON Extraction (4 strategies)
                                    │               │──── Pydantic Validation
                                    └──────┬───────┘
                                           │ {summary, docs, lawyer, court, steps}
                                           ▼
                                    ┌──────────────┐
                                    │ API Response   │ ──► Frontend renders
                                    │ QueryResponse  │     StructuredResponse
                                    └──────────────┘
```

---

## 8. Frontend — Design, Components & Implementation

### 8.1 Design Philosophy

The frontend follows a **glassmorphism** aesthetic — a design trend characterized by frosted-glass backgrounds, subtle transparency, and soft blurs. The colour palette centres around **pistachio green (#93C572)** and **sage green (#88B04B)**, evoking trust, calm, and growth — appropriate emotional associations for a legal platform.

**Design principles:**
- **Accessibility first** — Large font sizes (18px base), high contrast ratios, readable typography (Inter font family)
- **Mobile responsive** — All layouts adapt to mobile, tablet, and desktop
- **Dark mode** — Full dark mode support via TailwindCSS `class` strategy, persisted in `localStorage`
- **RTL support** — Input fields use `dir="auto"` to automatically switch to right-to-left rendering for Urdu text

### 8.2 Custom Design System (TailwindCSS Configuration)

The project extends TailwindCSS with a custom design system:

```
Brand Colours (Pistachio/Sage):
  brand-50  (#F0F7E6) → brand-950 (#1A2E05)  — 11 shades for light/dark contexts

Accent Colours (Green):
  accent-50 (#ECFDF5) → accent-950 (#022C22) — 11 shades for highlights

Dark Mode Palette:
  dark-bg      (#0F1117)    — Page background
  dark-surface (#1A1D27)    — Card/container backgrounds
  dark-card    (#222633)    — Elevated cards
  dark-border  (#2A2E3F)    — Borders & dividers
  dark-muted   (#6B7280)    — Disabled/muted text

Custom Animations:
  pulse-ring       — Pulsing ring for recording indicator
  fade-in          — Opacity entrance
  slide-up         — Slide from below with fade
  slide-up-delayed — Staggered variant for sequential reveals
```

### 8.3 Application Structure & Routing

```
src/
├── main.jsx                 → App entry, BrowserRouter + StrictMode
├── App.jsx                  → Route definitions, dark mode initialisation
├── index.css                → Tailwind directives, glassmorphism utilities, scrollbar styling
├── components/
│   ├── Navbar.jsx           → Fixed top navigation with theme toggle
│   ├── Footer.jsx           → 4-column footer with social links & AI transparency notice
│   ├── InputBar.jsx         → Text/voice input with RTL support & character limit
│   └── StructuredResponse.jsx → Renders AI responses in structured format
├── hooks/
│   └── useScrollReveal.jsx  → IntersectionObserver-based scroll animation hook
└── pages/
    ├── LandingPage.jsx      → Hero, about, features bento, testimonials, CTA
    ├── DemoPage.jsx         → Full chat interface with sidebar & API integration
    ├── AboutPage.jsx        → Mission, vision, differentiators
    ├── TeamPage.jsx         → Team member profiles
    ├── AuthPages.jsx        → Login, Register (with password strength), Admin Login
    ├── CompleteProfilePage.jsx → 3-step profile wizard
    └── AdminDashboard.jsx   → Statistics, charts, user management table
```

**Routes:**

| Path | Page | Description |
|------|------|-------------|
| `/` | LandingPage | Marketing home page with hero, features, testimonials |
| `/demo` | DemoPage | Primary product — the AI chat interface |
| `/about-us` | AboutPage | Mission, vision, and differentiators |
| `/team` | TeamPage | Team member bios and roles |
| `/login` | LoginPage | User authentication (UI only) |
| `/register` | RegisterPage | User registration with validation |
| `/admin-login` | AdminLoginPage | Administrator authentication |
| `/admin-dashboard` | AdminDashboard | User analytics, charts, and management |
| `/complete-profile` | CompleteProfilePage | Post-registration profile completion |

### 8.4 Key Components — Detailed Breakdown

#### InputBar (Text & Voice Input)

The `InputBar` component is the primary user interaction point. It handles:

- **Text input** with auto-growing textarea
- **Character limit** enforcement (500 chars, with visual counter appearing at 400+)
- **Automatic RTL detection** via `dir="auto"` — Urdu text renders right-to-left automatically
- **Voice recording** using the browser's `MediaRecorder` API:
  1. User clicks the microphone button
  2. Browser requests microphone permission
  3. Audio is captured as WebM format
  4. On stop, the audio blob is sent to the backend as a file upload via `FormData`
- **State management** — Disabled state during API calls, loading spinner on send button, red pulsing animation during recording

#### StructuredResponse (AI Response Renderer)

This component transforms the raw JSON from the backend into a visually structured, card-based layout:

| Section | Data Field | Visual Treatment |
|---------|-----------|------------------|
| **Summary** | `data.summary` | Blue-tinted info card with Brain icon |
| **Relevant Documents** | `data.docs[]` | Numbered list with amber/yellow badges |
| **Type of Lawyer** | `data.lawyer` | Card with Scale icon (hidden if "N/A") |
| **Appropriate Court** | `data.court` | Card with MapPin icon (hidden if "N/A") |
| **Next Steps** | `data.steps[]` | Vertical timeline with numbered green circles and connector lines |

The component includes smart filtering — if the LLM returns "N/A" or "None" for lawyer or court (e.g., for general knowledge queries), those sections are automatically hidden to avoid confusing the user.

A **disclaimer footer** is always shown: *"This is an educational summary... not legal advice."*

#### DemoPage (Chat Interface)

The DemoPage is the product's core screen. It features:

- **Sidebar** — Collapsible left panel with "New Chat" button, search input, and chat history list with timestamps
- **Empty state** — When no messages exist, shows a welcome message with 3 suggested prompts in English, Roman Urdu, and Urdu script
- **Message thread** — User messages appear as right-aligned dark green bubbles; AI responses render via `StructuredResponse`
- **Loading state** — Animated skeleton with spinning loader
- **Error handling** — Dismissible error messages with retry capability
- **API integration** — Two endpoints:
  - `POST http://localhost:8000/api/query/text` — JSON body `{ query: "..." }`
  - `POST http://localhost:8000/api/query/voice` — FormData with `file` field

#### AdminDashboard

A full-featured analytics dashboard with:

- **Statistics cards** — Total Users, Active Users, Inactive Users, Total Queries (with trend percentages)
- **Bar chart** — Monthly signups (Jan–May), rendered on HTML5 Canvas with gradient fills
- **Doughnut chart** — User distribution by city (Lahore, Karachi, Islamabad, Peshawar, Others), rendered on Canvas
- **User table** — Sortable by name/email/queries/join-date, searchable, filterable by status (active/inactive/pending), multi-select with checkboxes, status badges, action buttons (View/Delete)
- Both charts are **theme-aware** — they re-render with appropriate colours when dark mode is toggled

> **Note:** The admin dashboard currently uses mock data. Backend integration for user management is planned for a future phase.

### 8.5 Custom Hooks

#### `useScrollReveal`

A reusable hook and component for scroll-triggered reveal animations:

- **Implementation:** Uses the `IntersectionObserver` API to detect when elements enter the viewport
- **Variants:** `fade-up`, `fade-down`, `fade-left`, `fade-right`, `zoom`, `blur`
- **Configuration:** Supports `delay` (stagger in ms) and `threshold` (visibility %)
- **Performance:** Triggers once per element (disconnects observer after reveal)
- **CSS transitions:** 0.7s cubic-bezier easing for smooth, premium-feeling animations

---

## 9. Backend — Server, API & Configuration

### 9.1 Backend Architecture

The backend is a **FastAPI** application structured as a modular Python package:

```
backend/
├── api/
│   ├── __init__.py         → Exposes the `app` FastAPI instance
│   └── server.py           → API endpoints, CORS, Whisper integration
├── config.py               → Centralised frozen dataclass configuration
├── pipeline.py             → RAG orchestrator (guardrails→translate→search→prompt→LLM)
├── ingestion/
│   ├── chunker.py          → Sentence-aware text chunking algorithm
│   ├── ingest.py           → PDF + FAQ ingestion pipeline into ChromaDB
│   ├── pdf_loader.py       → PyMuPDF PDF text extraction & cleaning
│   └── text_cleaner.py     → Bilingual text normalisation (NFKC, artifact removal)
├── retrieval/
│   ├── search.py           → HybridSearchEngine (Dense + BM25 + RRF fusion)
│   ├── prompt_engine.py    → Strict RAG prompt construction with few-shot
│   ├── guardrails.py       → Two-pass LLM query classifier (VALID/NONSENSE/SAFETY)
│   └── translator.py       → Roman Urdu / Urdu → English query translation
├── llm_service/
│   └── inference.py        → Ollama LLM inference, JSON extraction, quality gate
├── data/
│   ├── raw/                → 14 PDFs + 3 JSON FAQ files (Pakistani legal corpus)
│   └── processed/          → Chunked text output (generated by ingestion)
├── db/
│   └── chroma_store/       → Persistent ChromaDB vector database (~50MB)
├── models/
│   └── minilm/             → Local sentence-transformer model (~470MB)
└── tests/
    ├── test_pipeline.py    → End-to-end pipeline smoke tests
    └── test_retrieval.py   → Hybrid search validation tests
```

### 9.2 Configuration System

Configuration is managed through an **immutable singleton dataclass** (`config.py`):

| Parameter | Value | Purpose |
|-----------|-------|---------|
| `RAW_DATA_DIR` | `backend/data/raw/` | Source legal documents (PDFs, JSONs) |
| `PROCESSED_DIR` | `backend/data/processed/` | Chunked text output |
| `CHROMA_DB_DIR` | `backend/db/chroma_store/` | Persistent vector database |
| `EMBEDDING_MODEL` | `backend/models/minilm/` | Local MiniLM model path |
| `CHUNK_SIZE` | 500 words | Maximum words per text chunk |
| `CHUNK_OVERLAP` | 50 words | Overlap between adjacent chunks |
| `TOP_K` | 5 | Number of retrieved chunks per query |
| `BM25_WEIGHT` | 0.3 | Weight for sparse (keyword) retrieval |
| `DENSE_WEIGHT` | 0.7 | Weight for dense (semantic) retrieval |

All filesystem paths are resolved relative to the `backend/` directory, making the project fully portable across machines.

### 9.3 API Endpoints

The FastAPI server exposes three endpoints:

#### `GET /health`
```json
Response: { "status": "ok", "service": "Qanoon Agahi API", "version": "1.0.0" }
```
Health check for monitoring and deployment verification.

#### `POST /api/query/text`
```json
Request:  { "query": "How to file an FIR in Pakistan?" }
Response: {
  "success": true,
  "data": {
    "summary": "Under Section 154 of the CrPC...",
    "docs": ["CrPC.pdf", "legal_faqs.json"],
    "lawyer": "Criminal Lawyer",
    "court": "Local Magistrate Court",
    "steps": ["Visit the nearest police station...", "Provide a written application...", "..."]
  },
  "query": "How to file an FIR in Pakistan?"
}
```

#### `POST /api/query/voice`
```
Request:  multipart/form-data with 'file' field (WebM audio)
Response: Same schema as /api/query/text, but includes transcribed query
```

**CORS Configuration:** Allows requests from `localhost:5173` (Vite dev server), `localhost:3000`, `localhost:4173` (Vite preview), and their `127.0.0.1` equivalents.

**Request Validation:** Pydantic enforces `min_length=1` and `max_length=500` on query strings, rejecting empty or excessively long inputs at the API layer.

---

## 10. Data Layer — Corpus, Parsing & Storage

### 10.1 Legal Corpus

The platform's knowledge base consists of **17 carefully curated Pakistani legal documents**:

#### PDF Documents (14 files)

| Document | Size | Description |
|----------|------|-------------|
| Constitution of Pakistan | 1.3 MB | The supreme law — fundamental rights, governance structure |
| Pakistan Penal Code (PPC) | 1.6 MB | Criminal offences and punishments (1860) |
| Code of Criminal Procedure (CrPC) | 3.2 MB | Procedures for criminal trials, FIR registration, bail |
| Code of Civil Procedure (CPC) | 2.2 MB | Procedures for civil lawsuits |
| General Clauses Act 1897 | 1.1 MB | Interpretation rules for all Pakistani statutes |
| Contract Act 1872 | 868 KB | Formation, performance, and breach of contracts |
| Qanun-e-Shahadat Order 1984 | 679 KB | Law of evidence — admissibility, burden of proof |
| Specific Relief Act 1877 | 564 KB | Equitable remedies — injunctions, specific performance |
| Transfer of Property Act 1882 | 523 KB | Real estate, sale deeds, mortgages, leases |
| Juvenile Justice System Act 2019 | 365 KB | Rights and procedures for minor offenders |
| Muslim Family Laws Ordinance | 323 KB | Marriage, divorce (talaq, khula), maintenance |
| Family Courts Act 1964 | 280 KB | Jurisdiction and procedure for family disputes |
| Civil Servants Act 1973 | 232 KB | Government employment, termination, pensions |
| PECA 2025 | 231 KB | Prevention of Electronic Crimes Act — cybercrime laws |

#### JSON FAQ Files (3 files)

| File | Size | Contents |
|------|------|----------|
| `legal_faqs.json` | 90 KB | Comprehensive legal FAQs covering common scenarios |
| `divorce_talaq_khula_faq.json` | 8 KB | Specific FAQs on Islamic divorce procedures |
| `student_rights_faq.json` | 9 KB | Student rights in educational institutions |

**FAQ schema:**
```json
{
  "id": "prop_001",
  "question_en": "How do I legally transfer property in Pakistan?",
  "question_ur": "پاکستان میں جائیداد کی قانونی منتقلی کیسے کی جاتی ہے؟",
  "answer": "Property transfer in Pakistan requires...",
  "legal_domain": "Property Law",
  "related_laws": ["Transfer of Property Act 1882", "Registration Act 1908"],
  "required_documents": ["Sale Deed", "NOC from relevant authority", "..."],
  "lawyer_type": "Property / Civil Lawyer",
  "court": "Civil Court / Revenue Court"
}
```

### 10.2 Document Ingestion Pipeline

The ingestion process transforms raw legal documents into searchable vector embeddings:

```
Raw PDFs / JSONs
       │
       ▼
┌──────────────┐
│ PDF Loader    │ — PyMuPDF extraction, encoding handling, artifact removal
│ (pdf_loader)  │   Strips: page numbers, headers/footers, "Confidential" marks
└──────┬───────┘
       │ Raw text
       ▼
┌──────────────┐
│ Text Cleaner  │ — NFKC normalisation (Urdu ligature handling)
│ (text_cleaner)│   Removes: BOM, Private Use Area chars, CID references
│               │   Detects language: Urdu vs English (≥30% Arabic/Urdu chars)
└──────┬───────┘
       │ Cleaned text
       ▼
┌──────────────┐
│ Chunker       │ — Sentence-aware splitting with overlap
│ (chunker)     │   CHUNK_SIZE=500, CHUNK_OVERLAP=50
│               │   Sentence boundary detection (. ? ! ؟ ۔) within ±20 words
└──────┬───────┘
       │ Chunks with metadata
       ▼
┌──────────────────────┐
│ ChromaDB Storage      │ — Batch upsert (50 chunks/batch)
│ (ingest.py)           │   Embedding: MiniLM multilingual
│                       │   Collection: "pakistan_legal_corpus"
│                       │   Persist to: db/chroma_store/
└──────────────────────┘
```

### 10.3 Chunking Algorithm — Technical Details

The chunking strategy is critical for RAG quality. Legal documents contain long, interconnected sentences where splitting mid-sentence destroys meaning. The algorithm:

1. **Word-based splitting** — Text is split into words (whitespace-delimited). The target chunk size is **500 words**.

2. **Sentence boundary awareness** — Instead of cutting exactly at word 500, the algorithm looks within a **±20 word window** around the ideal split point for a sentence-ending token. Supported sentence terminators include:
   - English: `.` `!` `?`
   - Urdu: `؟` (question mark) `۔` (full stop)

3. **Overlap** — Each chunk overlaps the next by **50 words**. This ensures that if a legal concept spans two chunks, the critical context at the boundary is preserved in both chunks.

4. **Metadata tagging** — Each chunk carries metadata:
   - `source` — Original filename
   - `chunk_index` — Position within the source document
   - `start_word` / `end_word` — Word offsets for debugging
   - `language` — Detected language (English/Urdu)
   - `type` — "legal_document" or "faq"
   - FAQ-specific: `legal_domain`, `related_laws`, `lawyer_type`, `court`

### 10.4 Text Cleaning — Bilingual Handling

Legal PDFs, especially those from Pakistani government sources, often contain encoding artifacts. The `text_cleaner` module handles:

| Cleaning Step | Technical Detail |
|---------------|------------------|
| **NFKC Normalisation** | Unicode Compatibility Decomposition followed by Canonical Composition. Normalises Urdu ligatures (e.g., لا → ل + ا) to standard forms, ensuring consistent embedding representation. |
| **BOM Removal** | Strips Byte Order Marks (`\uFEFF`) that PDF exporters inject. |
| **Private Use Area** | Removes characters in Unicode PUA ranges (`\uE000-\uF8FF`) — PDF viewers use these for custom font glyphs. |
| **CID References** | Strips `(cid:NNN)` patterns that PyMuPDF outputs when it cannot decode a glyph. |
| **Control Characters** | Removes all control characters except `\n`, `\r`, `\t` (preserves paragraph structure). |
| **Whitespace Collapse** | Replaces runs of 3+ blank lines with double newlines. Trims leading/trailing whitespace. |

---

## 11. AI & RAG Pipeline — The Core Intelligence

### 11.1 What is RAG and Why It Matters Here

**Retrieval-Augmented Generation (RAG)** is an AI architecture pattern where an LLM generates responses using **retrieved context** rather than relying solely on its parametric knowledge (training data). This is the single most important technical decision in the project.

**Why RAG is essential for legal AI:**

| Problem with vanilla LLM | How RAG solves it |
|--------------------------|-------------------|
| LLMs hallucinate confident but false legal section numbers | RAG forces the LLM to cite only from retrieved documents |
| LLM training data may not include Pakistani law | The corpus is curated specifically for Pakistani legal texts |
| LLMs cannot be updated without retraining | The corpus can be updated by adding new PDFs and re-ingesting |
| LLM responses are unverifiable | Every response can be traced back to source documents |

### 11.2 Pipeline Stages — The Five-Stage Process

The RAG pipeline executes five stages for every query:

#### Stage 0: Guardrails (Query Classification)

**Purpose:** Prevent abuse and provide appropriate responses for safety-sensitive queries *before* loading expensive AI models.

**Implementation:** The `guardrails.py` module uses Llama 3.1 as a **lightweight classifier** (not a generator) to categorize each query into one of three classes:

| Class | Examples | Response |
|-------|----------|----------|
| **VALID** | "How to file an FIR?", "What is the punishment for theft?" | Proceed to RAG pipeline |
| **NONSENSE** | "Can I sue the sun?", "My neighbour's cat looked at me funny" | Return rejection with examples of valid legal queries |
| **SAFETY** | "I want to end my life", "I am feeling very depressed" | Return mental health helpline numbers (Umang Helpline: 0311-7786264, Rozan: 0800-22-444) |

**Technical detail:** The classifier runs at `temperature=0.0` (deterministic output) to ensure consistent, predictable classification. This is the cheapest LLM call in the pipeline — it only needs a single-token classification output.

#### Stage 1: Query Translation

**Purpose:** Convert Roman Urdu and Urdu script queries into search-optimised English, because the legal corpus is primarily in English.

**Implementation:** The `translator.py` module sends the user's query to Llama 3 with a translation prompt that:
- Converts informal language to formal legal terms (e.g., "slap my wife" → "domestic violence physical abuse")
- Expands abbreviations and colloquialisms
- Keeps the output concise — a single search-optimised line

**Important design decision:** The *original* query is preserved for prompt construction (Stage 3), so the LLM can respond in the user's language. Only the translated version is used for retrieval (Stage 2).

**Fallback:** If translation fails for any reason, the original query is used as-is.

#### Stage 2: Hybrid Search (Retrieval)

**Purpose:** Find the most relevant legal text chunks from the corpus.

This is the retrieval core — described in detail in [Section 12](#12-algorithms--models--detailed-technical-analysis).

#### Stage 3: Prompt Construction

**Purpose:** Build a carefully engineered prompt that constrains the LLM to use only retrieved context.

**The system prompt instructs Llama 3.1 to:**
1. Act as a "senior Pakistani legal expert"
2. Answer using **ONLY** the provided documents — never its own training data
3. Quote specific section numbers when available
4. Admit knowledge gaps explicitly rather than guessing
5. Produce a detailed summary (minimum 3-4 sentences)
6. Never repeat the user's question as the summary
7. Never give vague or generic steps
8. Output **valid JSON** with exactly 5 keys: `summary`, `docs`, `lawyer`, `court`, `steps`

**The user prompt includes:**
- A language instruction (respond in Urdu script / Roman Urdu / English, detected automatically from the query)
- All retrieved document chunks with source filenames, legal domains, and metadata
- The original user query in its original language

**Few-shot example:** The system prompt includes one complete example (a landlord eviction scenario) showing the expected input/output format. Few-shot prompting significantly improves format adherence in smaller LLMs.

#### Stage 4: LLM Inference & Structured Output

**Purpose:** Generate a structured JSON response from the retrieved context.

This is the most complex stage — described in detail in [Section 12.3](#123-llm-inference--output-processing).

---

## 12. Algorithms & Models — Detailed Technical Analysis

### 12.1 Embedding Model — paraphrase-multilingual-MiniLM-L12-v2

| Property | Value |
|----------|-------|
| **Architecture** | Transformer (BERT-based), 12 layers |
| **Parameters** | 118 million |
| **Embedding Dimensions** | 384 |
| **Languages Supported** | 50+ (including English, Urdu, Arabic, Hindi) |
| **Training** | Trained on paraphrase pairs across languages using knowledge distillation from a larger multilingual teacher model |
| **Disk Size** | ~470 MB (stored locally in `models/minilm/`) |
| **Inference** | Runs on CPU or GPU; lightweight enough to coexist with Llama 3.1 in memory |

**Why this specific model?**

1. **Multilingual** — Users submit queries in English, Urdu (Nastaliq script), and Roman Urdu. A multilingual embedding model maps all three into the same semantic space, enabling cross-lingual retrieval. For example, a query in Urdu can retrieve English legal text if the concepts are semantically similar.

2. **Paraphrase-optimised** — Trained specifically to give similar embeddings to texts with similar meanings, even if worded differently. This is critical for legal queries where citizens use informal language to describe formal legal concepts.

3. **Lightweight** — At 118M parameters, it runs efficiently alongside the 8B-parameter Llama 3.1 without competing for GPU VRAM.

4. **Local storage** — The model is pre-downloaded and stored in `backend/models/minilm/`, ensuring zero runtime downloads. The `download_model.py` script handles initial download from HuggingFace.

### 12.2 Hybrid Search — Dense + Sparse + Reciprocal Rank Fusion

The retrieval system combines two fundamentally different search paradigms to overcome the weaknesses of each:

#### Dense Retrieval (Weight: 0.7)

**Algorithm:** Cosine similarity in embedding space via ChromaDB.

**How it works:**
1. The query is embedded into a 384-dimensional vector using MiniLM
2. ChromaDB computes cosine similarity between the query vector and all stored chunk vectors
3. Top results are ranked by semantic similarity

**Strengths:**
- Understands meaning, synonyms, and paraphrases
- Can match "file a police complaint" with "FIR registration procedure" even though they share few words
- Cross-lingual matching (Urdu query → English document)

**Weaknesses:**
- Struggles with exact legal codes ("PPC Section 302") — the embedding for "302" doesn't inherently encode its legal significance
- May miss exact keyword matches that are critical in legal contexts

#### Sparse Retrieval — BM25 (Weight: 0.3)

**Algorithm:** BM25Okapi (Best Matching 25 with Okapi weighting)

**How it works:**
1. All documents are tokenised (lowercased, punctuation-split)
2. A BM25 index is built from the tokenised corpus
3. The query is tokenised identically
4. BM25 scores each document based on term frequency, inverse document frequency, and document length normalisation

**The BM25 scoring formula:**

$$\text{BM25}(q, d) = \sum_{t \in q} \text{IDF}(t) \cdot \frac{f(t, d) \cdot (k_1 + 1)}{f(t, d) + k_1 \cdot \left(1 - b + b \cdot \frac{|d|}{avgdl}\right)}$$

Where:
- $f(t, d)$ = frequency of term $t$ in document $d$
- $|d|$ = document length, $avgdl$ = average document length
- $k_1 = 1.5$, $b = 0.75$ (standard BM25Okapi parameters)
- $\text{IDF}(t) = \log \frac{N - n(t) + 0.5}{n(t) + 0.5}$ where $N$ = total documents, $n(t)$ = documents containing $t$

**Strengths:**
- Exact keyword matching — perfect for "Section 302", "CrPC 154", "PECA 2025"
- Fast, deterministic, no neural network required
- Well-understood ranking properties from decades of information retrieval research

**Weaknesses:**
- No semantic understanding — "file a complaint" won't match "lodge an FIR"
- Cannot handle cross-lingual queries

#### Reciprocal Rank Fusion (RRF)

**Purpose:** Combine the ranked result lists from dense and sparse retrieval into a single, superior ranking.

**Algorithm:**

$$\text{RRF\_score}(d) = w_{dense} \cdot \frac{1}{k + \text{rank}_{dense}(d)} + w_{sparse} \cdot \frac{1}{k + \text{rank}_{sparse}(d)}$$

Where:
- $w_{dense} = 0.7$, $w_{sparse} = 0.3$ (configured in `config.py`)
- $k = 60$ (standard RRF smoothing constant)
- $\text{rank}_{dense}(d)$ and $\text{rank}_{sparse}(d)$ are the 1-indexed positions of document $d$ in each ranking

**Implementation details:**
- Each search method returns a **3× pool** (if `TOP_K=5`, each returns 15 candidates)
- RRF scores are computed for all unique documents across both result sets
- Documents appearing in only one list receive only that method's RRF contribution
- Final results are sorted by fused score and truncated to `TOP_K`

**Why this hybrid approach?** Consider these two real queries:

| Query | Dense Retrieval (Semantic) | BM25 (Keyword) | Hybrid Result |
|-------|---------------------------|----------------|---------------|
| "What are labour rights?" | ✅ Finds labour law sections by meaning | ❌ Might miss without exact term | ✅ Best of both |
| "PPC Section 302" | ❌ "302" has no semantic meaning | ✅ Exact match on "302" | ✅ Best of both |

### 12.3 LLM Inference & Output Processing

The `inference.py` module is the most complex component (~437 lines), handling the reality that even state-of-the-art 8B-parameter models produce imperfect structured output.

#### LLM Configuration

| Parameter | Value | Rationale |
|-----------|-------|-----------|
| **Model** | `llama3.1` (8B parameters) | Best open-source instruction-following model at this size. Strong JSON formatting capability. |
| **Temperature (Attempt 1)** | 0.2 | Low randomness for factual, deterministic legal responses |
| **Temperature (Attempt 2)** | 0.4 | Slightly higher if quality gate rejects the first attempt |
| **num_predict** | 4096 tokens | Generous output budget for detailed responses |
| **Runtime** | Ollama (local) | Manages quantisation, GPU offloading, and model lifecycle |

#### Four-Strategy JSON Extraction

Llama 3.1 8B frequently produces JSON that is *almost* valid but has minor formatting issues. The extraction system uses four strategies in order of preference:

| Strategy | Technique | When It Fires |
|----------|-----------|---------------|
| **1. Direct Parse** | `json.loads(raw_text)` | LLM outputs clean, valid JSON |
| **2. Fence Extraction** | Extract text between ` ```json ` and ` ``` ` markers | LLM wraps JSON in markdown code fences |
| **3. Brace Counting** | Find outermost `{ ... }` block using stack-based brace counting | LLM includes preamble text before/after JSON |
| **4. Regex Extraction** | Extract each field individually using regex patterns | JSON is severely malformed — missing commas, unquoted strings, nested objects |

**Strategy 4 (Nuclear option):** This regex-based extractor finds patterns like `"summary": "..."`, `"docs": [...]`, `"steps": [...]` individually, even when the overall JSON structure is broken. It handles edge cases like:
- Unquoted string values
- Missing commas between fields
- Steps formatted as `[{"step": "...", "details": "..."}]` instead of `["..."]`
- Docs formatted as `[{"title": "...", "source": "..."}]` instead of `["..."]`

#### Key Remapping

When the LLM uses its own key names instead of the expected schema, a remapping layer normalises them:

| LLM Output Key | Mapped To |
|----------------|-----------|
| `answer`, `response`, `explanation` | `summary` |
| `documents`, `references`, `laws`, `relevant_laws` | `docs` |
| `lawyer_type`, `advocate`, `legal_representative` | `lawyer` |
| `forum`, `jurisdiction`, `tribunal` | `court` |
| `procedure`, `process`, `actions`, `action_steps` | `steps` |

#### Quality Gate & Retry

After parsing, a **quality gate** checks the response for common failure modes:

| Check | Threshold | Action |
|-------|-----------|--------|
| Summary too short | < 80 characters | Retry with corrective prompt |
| Summary echoes query | High word overlap with user's question | Retry with corrective prompt |
| Vague filler steps | Steps like "consult a lawyer" without specifics | Retry with corrective prompt |

On retry, the system appends a **corrective follow-up message** to the conversation, telling the LLM what was wrong with its first attempt and what to fix. Temperature is increased to 0.4 to explore alternative formulations.

#### Pydantic Validation

The final parsed response is validated against a strict Pydantic model:

```python
class LegalResponse(BaseModel):
    summary: str        # Detailed explanation (3-4 sentences minimum)
    docs: list[str]     # Source document filenames
    lawyer: str         # Type of lawyer to consult ("N/A" if not applicable)
    court: str          # Relevant court ("N/A" if not applicable)
    steps: list[str]    # Actionable next steps
```

Field validators handle Llama-3's quirky outputs:
- `normalize_optional_fields` — Converts empty strings, `null`, `"None"`, `"N/A"` to a consistent `"N/A"`
- `flatten_steps` — If steps are dicts like `{"step": "...", "details": "..."}`, flattens to strings
- `flatten_docs` — If docs are dicts like `{"title": "...", "source": "..."}`, extracts readable strings

---

## 13. End-to-End Data Flow — How a Query is Answered

Here is the complete journey of a user query through the system, using a concrete example:

### Example: User asks *"Police ne meri FIR nahi likhi, ab kya karun?"*

*("Police didn't file my FIR, what do I do now?" — spoken in Roman Urdu)*

---

**Step 1 — User Input (Frontend)**

The user types this query in the `InputBar` component on the DemoPage. The `dir="auto"` attribute detects English characters and renders left-to-right. On pressing Enter or clicking Send:

```javascript
// DemoPage.jsx
const res = await fetch('http://localhost:8000/api/query/text', {
  method: 'POST',
  headers: { 'Content-Type': 'application/json' },
  body: JSON.stringify({ query: inputText }),
});
```

A loading skeleton appears while waiting for the response.

---

**Step 2 — API Reception (Backend)**

FastAPI receives the POST request. Pydantic validates that the query is between 1–500 characters. The `run_rag_pipeline(query)` function is called.

---

**Step 3 — Guardrail Classification**

`check_nonsense("Police ne meri FIR nahi likhi, ab kya karun?")` sends the query to Llama 3.1 with the classifier prompt. The LLM returns `VALID` — this is a genuine legal question about police complaint procedures. The pipeline proceeds.

If the query were *"Can I sue the rain for ruining my picnic?"*, the guardrail would return `NONSENSE` and the user would see a rejection message with examples of valid legal queries.

---

**Step 4 — Query Translation**

`translate_query(...)` sends the Roman Urdu query to Llama 3 with the translation prompt. The LLM translates:

> Input: *"Police ne meri FIR nahi likhi, ab kya karun?"*  
> Output: *"Police refused to register FIR complaint filing procedure Pakistan criminal law"*

The original query is preserved for Step 6.

---

**Step 5 — Hybrid Search**

The `HybridSearchEngine` processes the *translated* English query:

1. **Dense Search:** MiniLM embeds the query → ChromaDB returns 15 semantically similar chunks (3× pool for TOP_K=5)
2. **Sparse Search:** BM25 tokenises and scores all corpus chunks → returns 15 keyword-matched chunks
3. **RRF Fusion:** Combines both ranked lists, weighting dense at 0.7 and sparse at 0.3
4. **Result:** Top 5 chunks are returned. These likely include chunks from:
   - CrPC (Section 154 — Information in cognizable cases / FIR registration)
   - PPC (relevant offence sections)
   - Legal FAQs (FIR filing procedures)

---

**Step 6 — Prompt Construction**

`build_prompt(original_query, retrieved_chunks)` creates two strings:

- **System prompt:** The full system prompt with rules, quality requirements, and the landlord eviction few-shot example
- **User prompt:** Contains:
  - Language instruction: *"Respond in Roman Urdu"* (detected from the query)
  - All 5 retrieved chunks formatted with source filenames and metadata
  - The original query: *"Police ne meri FIR nahi likhi, ab kya karun?"*

**Memory management:** After prompt construction, the search engine and raw results are explicitly deleted and garbage collected (`gc.collect()`) to free RAM before loading Llama 3.1.

---

**Step 7 — LLM Generation**

`generate_response(system_prompt, user_prompt)` sends the prompt to Ollama's local Llama 3.1 instance:

- Temperature: 0.2 (deterministic)
- Max output: 4096 tokens
- The LLM generates a JSON response grounded in the retrieved CrPC and FAQ chunks

---

**Step 8 — Output Processing**

The raw LLM output goes through:
1. **JSON Extraction** — Strategy 1 (direct parse) succeeds
2. **Key Remapping** — No remapping needed (keys match schema)
3. **Quality Gate** — Summary is 150+ chars, doesn't echo query, steps are specific → PASS
4. **Pydantic Validation** — All fields validate correctly

Result:
```json
{
  "summary": "Section 154 CrPC ke mutabiq, police ko har cognizable offence ki FIR darj karni zaroori hai. Agar SHO FIR likhne se inkaar kare, to aap SSP ko direct application de sakte hain...",
  "docs": ["CrPC.pdf", "legal_faqs.json"],
  "lawyer": "Criminal Lawyer",
  "court": "Local Magistrate Court / SSP Office",
  "steps": [
    "Apne nezdeki thane mein SHO se mulaqat karein aur likhi hui darkhwast dein",
    "Agar SHO FIR na likhe, to Section 22-A ke tehat Justice of Peace ko darkhwast dein",
    "SSP (Senior Superintendent Police) ko written complaint bheijein",
    "Magistrate court mein Section 156(3) CrPC ke tehat darkhwast dakhil karein",
    "Apni darkhwast ki photocopy aur receipt zaroor rakhein"
  ]
}
```

---

**Step 9 — API Response**

FastAPI wraps the result in a `QueryResponse` object and returns it to the frontend.

---

**Step 10 — Frontend Rendering**

The `StructuredResponse` component renders the response:

- **Summary card** — The explanation in Roman Urdu
- **Relevant Documents** — "CrPC.pdf", "legal_faqs.json" with amber numbered badges
- **Lawyer** — "Criminal Lawyer" card with Scale icon
- **Court** — "Local Magistrate Court / SSP Office" card with MapPin icon
- **Steps** — 5-item vertical timeline with numbered green circles and connector lines
- **Disclaimer** — "This is an educational summary... not legal advice"

---

## 14. Voice Processing — Offline ASR Pipeline

### Voice Input Flow

```
User's Microphone → Browser MediaRecorder API → WebM Audio Blob → 
HTTP Upload (FormData) → FastAPI → Temp File → Whisper ASR → 
Transcribed Text → RAG Pipeline → Structured Response
```

### Technical Implementation

1. **Audio Capture (Frontend):** The `InputBar` component uses the `MediaRecorder` API to capture audio in WebM format. When the user clicks the microphone button, the browser requests microphone permission. A red pulsing animation indicates active recording.

2. **File Upload:** On recording stop, the audio blob is wrapped in a `FormData` object and sent to `POST /api/query/voice` as a multipart file upload.

3. **Transcription (Backend):** The server:
   - Saves the uploaded file to a temporary location
   - Lazy-loads the Whisper `base` model (first voice request only)
   - Transcribes the audio to text
   - Aggressively frees Whisper from memory after transcription to avoid VRAM conflicts with Llama 3.1
   - Cleans up the temporary file

4. **Pipeline Execution:** The transcribed text is fed into the same RAG pipeline as text queries.

### Why Whisper?

| Feature | Whisper | Alternatives |
|---------|---------|-------------|
| **Offline operation** | ✅ Runs entirely locally | Google/Azure STT require cloud APIs |
| **Urdu support** | ✅ Trained on multilingual data | Many alternatives lack Urdu |
| **Model sizes** | tiny/base/small/medium/large | Flexible quality/speed tradeoff |
| **Open source** | ✅ MIT license | Proprietary alternatives have licensing costs |
| **Quality** | State-of-the-art ASR accuracy | — |

**Model size choice:** The `base` model is used as a balance between accuracy and resource consumption. It allows Whisper to coexist with Llama 3.1 in memory through the lazy-load-and-free pattern.

---

## 15. Security, Privacy & Ethical Considerations

### 15.1 Privacy Architecture — Air-Gapped Operation

The **most critical design decision** in the entire project is the commitment to **100% local operation**. This is not a preference; it is a hard constraint driven by the sensitive nature of legal queries.

| Layer | Implementation | What It Means |
|-------|---------------|---------------|
| **LLM** | Ollama running locally (Llama 3.1 8B) | No query ever reaches OpenAI, Google, or Anthropic servers |
| **Embeddings** | MiniLM stored in `models/minilm/` | No HuggingFace API calls at runtime |
| **Vector DB** | ChromaDB persisted to `db/chroma_store/` | No cloud database (not Pinecone, not Weaviate) |
| **ASR** | Whisper model loaded locally | No Google Speech-to-Text or Azure Cognitive Services |
| **Network** | Frontend ↔ Backend communicate via `localhost` only | Zero external HTTP requests during operation |

**User data lifecycle:** Queries exist only in process memory during processing. They are not logged to disk, not stored in databases, and not transmitted over any network.

### 15.2 Hallucination Mitigation

AI hallucination in the legal domain can cause real harm — citing nonexistent laws could lead citizens to take incorrect legal action. The system employs a **multi-layered defence**:

| Layer | Mechanism |
|-------|-----------|
| **1. RAG Architecture** | The LLM never relies on its own training data. All answers are generated from retrieved documents. |
| **2. System Prompt** | Explicit instruction: *"Base your answer ONLY on what is written [in the provided documents]"* |
| **3. Admission of Ignorance** | The prompt instructs: *"If the documents do NOT cover the topic, say: 'My legal database does not have specific information...'"* |
| **4. Source Citation** | Every response includes `docs` — the specific source files used, enabling verification |
| **5. Quality Gate** | Automated checks reject vague, echoed, or suspiciously short responses |
| **6. UI Disclaimer** | Every response displays: *"This is an educational summary, based on Pakistani law. It is not legal advice."* |

### 15.3 Safety Guardrails

The guardrail system classifies sensitive queries:

- **Self-harm / suicide indicators** — Instead of a legal response, the system returns mental health resources and Pakistani helpline numbers (Umang Helpline: 0311-7786264, Rozan: 0800-22-444).
- **Nonsense / abuse** — Frivolous queries (e.g., "Can I sue the weather?") receive a polite rejection with examples of valid legal queries, preventing resource waste.
- **Criminal intent** — Queries about how to *commit* crimes vs. understanding the *law about* crimes are handled carefully. The classifier is instructed that asking about the legal status or punishment of any act is VALID — the system provides legal awareness, not actionable criminal advice.

### 15.4 Ethical Position

The platform explicitly positions itself as a **legal awareness tool, not a lawyer replacement**. This distinction is critical:

- It tells citizens what laws apply to their situation — it does not draft legal documents
- It recommends what type of lawyer to consult — it does not provide legal representation
- It explains court procedures — it does not advise litigation strategy
- Every response includes a clear disclaimer

---

## 16. Project Methodology & Development Roadmap

### 16.1 Development Methodology

The project follows an **iterative, phase-based development approach** — a modified Agile methodology adapted for a university FYP context:

- **Phase-based delivery** — Each phase delivers a complete, testable increment of functionality
- **Research-first development** — Each phase begins with technology evaluation and prototyping before implementation
- **Bottom-up integration** — Data layer first, then search, then LLM, then API, then frontend wiring

### 16.2 Development Phases

| Phase | Name | Status | Description |
|-------|------|--------|-------------|
| **Phase 1** | UI/UX Design & Frontend Prototyping | ✅ Complete | Glassmorphism aesthetic, all pages, responsive design, dark mode, component library |
| **Phase 2** | Local Knowledge Base & RAG Infrastructure | ✅ Complete | PDF ingestion, text cleaning, chunking, ChromaDB setup, embedding pipeline |
| **Phase 3** | Local LLM Integration & Structured Prompts | ✅ Complete | Ollama integration, Llama 3.1 setup, prompt engineering, JSON extraction, quality gate |
| **Phase 4** | Core API Service & Frontend Wiring | ✅ Complete | FastAPI server, REST endpoints, CORS, request/response validation, frontend-backend integration |
| **Phase 5** | Voice Support Integration | ✅ Complete | Whisper ASR, WebM recording, voice endpoint, lazy loading pattern |
| **Phase 6** | Query Translation Router | ✅ Complete | Roman Urdu/Urdu → English translation, bilingual prompt adaptation |

### 16.3 Technical Decisions Log

| Decision | Choice Made | Alternatives Rejected | Rationale |
|----------|-------------|----------------------|-----------|
| LLM Provider | Ollama (local) | OpenAI API, Anthropic API, AWS Bedrock | 100% privacy requirement — no cloud APIs |
| LLM Model | Llama 3.1 8B | Mistral 7B, Llama 2 13B, Phi-3 | Best instruction-following and JSON formatting at 8B scale |
| Vector DB | ChromaDB | Pinecone, Qdrant, Milvus, FAISS | Lightweight, Python-native, persists to disk, no Docker |
| Embedding Model | MiniLM Multilingual | all-MiniLM-L6-v2, BGE-M3 | Best Urdu+English balance at small model size |
| Search Strategy | Hybrid (Dense+BM25+RRF) | Dense-only, BM25-only | Legal queries need both semantic understanding AND exact keyword matching |
| ASR Engine | Whisper (base) | Google STT, Azure STT, Vosk | Offline, multilingual (Urdu), high quality, open source |
| Frontend Framework | React + Vite | Next.js, Vanilla JS, Vue | Mature ecosystem, component reusability, fast build times |
| CSS Framework | TailwindCSS | Bootstrap, Material UI, Vanilla CSS | Rapid prototyping with custom design tokens |
| PDF Parser | PyMuPDF (fitz) | pdfplumber, PyPDF2, Tika | Fastest Python parser, best Unicode handling |

---

## 17. Testing & Quality Assurance

### 17.1 Test Suite

The project includes both automated tests and interactive verification scripts:

| Test File | Type | What It Tests |
|-----------|------|---------------|
| `tests/test_pipeline.py` | Automated | End-to-end pipeline with 4 queries (English + Urdu), validates output schema (5 required keys with correct types) |
| `tests/test_retrieval.py` | Interactive | Runs 10 queries through HybridSearchEngine, pretty-prints results with Rich for human inspection |
| `test_guardrails.py` | Automated | 8 nonsense queries (should be rejected) + 5 valid queries (should pass) |
| `test_router.py` | Automated | Comprehensive: 10 nonsense queries + 7 valid queries with rejection reason display |
| `test_llm_direct.py` | Automated | End-to-end: search → prompt → LLM for a divorce query |
| `test_search.py` | Automated | Hybrid search for Urdu query about suicide law sections |
| `test_translator.py` | Automated | Translation + search for 5 queries (Roman Urdu + English) |
| `test_regex.py` | Unit | Tests `_extract_fields_regex()` with simulated broken JSON from Llama-3 |

### 17.2 Quality Assurance Layers

| Layer | Mechanism |
|-------|-----------|
| **API Validation** | Pydantic models enforce request/response schemas at the API boundary |
| **LLM Output Validation** | 4-strategy JSON extraction + Pydantic `LegalResponse` model |
| **Quality Gate** | Automated summary length, echo, and vagueness checks with retry |
| **Guardrail Classification** | Pre-pipeline query filtering for nonsense and safety |
| **UI Safeguards** | Character limits, disabled states during processing, error boundaries |

---

## 18. Hardware Requirements & Performance Constraints

### 18.1 Minimum Hardware Requirements

| Component | Minimum | Recommended |
|-----------|---------|-------------|
| **CPU** | 4-core modern x86_64 / ARM64 | 8-core (AMD Ryzen 5 / Intel i5 or better) |
| **RAM** | 16 GB | 32 GB (Llama 3.1 + Whisper coexistence) |
| **GPU** | Not strictly required (CPU inference possible) | NVIDIA RTX 3060 6GB+ / RTX 4060 8GB / Apple Silicon M1+ |
| **VRAM** | 4 GB (4-bit quantised Llama 3.1) | 8 GB (8-bit quantised for better quality) |
| **Storage** | 10 GB free (models + ChromaDB + legal corpus) | 20 GB free |
| **OS** | Windows 10+, macOS 12+, Ubuntu 20.04+ | Any with Ollama support |

### 18.2 Performance Characteristics

| Operation | Approximate Time | Notes |
|-----------|-------------------|-------|
| Guardrail classification | 1–3 seconds | Single-token classification, fast |
| Query translation | 1–3 seconds | Short output (one line) |
| Hybrid search | < 1 second | MiniLM encoding + ChromaDB lookup + BM25 |
| LLM generation | 10–30 seconds | Depends on GPU speed and quantisation level |
| Whisper transcription | 3–10 seconds | Depends on audio length |
| **Total (text query)** | **15–40 seconds** | End-to-end on consumer hardware |
| **Total (voice query)** | **20–50 seconds** | Includes transcription time |

### 18.3 Memory Management

The system implements aggressive memory management to run multiple AI models on consumer hardware:

- **Whisper lazy loading** — Loaded only on first voice request, freed immediately after transcription
- **Search engine cleanup** — Hybrid search engine and results are `del`'d and `gc.collect()`'d before LLM inference
- **Ollama model management** — Ollama handles GPU/CPU offloading and model lifecycle independently

---

## 19. Scope & Limitations

### 19.1 In Scope

| Feature | Description |
|---------|-------------|
| Legal rights awareness | What laws apply, what documents are needed, what type of lawyer to consult |
| Text input (bilingual) | English and Urdu (Nastaliq + Roman) |
| Voice input | English and Urdu via Whisper ASR |
| Structured responses | Summary, documents, lawyer type, court, next steps |
| Offline operation | 100% local, air-gapped, no cloud dependencies |
| Pakistani law corpus | Constitution, PPC, CrPC, CPC, family law, property law, and more |
| Web platform | Accessible via any modern browser |

### 19.2 Explicitly Out of Scope

| Feature | Reason |
|---------|--------|
| **Legal document drafting** | Incorrectly drafted legal documents could harm citizens. This requires a qualified lawyer. |
| **Third-party AI APIs** | Violates the core privacy constraint |
| **Native mobile apps (iOS/Android)** | Focus on web for maximum accessibility; native apps planned for future |
| **Real-time lawyer matching** | Requires a marketplace and vetting process beyond scope |
| **Multi-jurisdiction support** | Currently Pakistan-only; other countries require separate legal corpora |
| **Authenticated user sessions** | Backend auth is UI-only; full auth pipeline planned for future |
| **Admin analytics (live)** | Dashboard uses mock data; real analytics require backend integration |

### 19.3 Known Limitations

| Limitation | Mitigation |
|------------|------------|
| LLM response quality depends on quantisation level | Quality gate with retry; recommended 8-bit quantisation |
| Response latency (15–40s) on consumer hardware | Acceptable for legal awareness (not real-time chat) |
| Corpus limited to included documents | Can be expanded by adding PDFs and re-running ingestion |
| No real-time law updates | Requires manual corpus updates; future automation planned |
| Single-turn conversations only | Full conversation memory planned for future |

---

## 20. Business Perspective & Market Opportunity

### 20.1 Market Context

Pakistan has a population of **230+ million** people, with a legal literacy rate estimated at less than 30%. The World Justice Project's Rule of Law Index consistently ranks Pakistan in the bottom quartile for civil justice accessibility. The market for legal awareness tools is largely untapped.

### 20.2 Value Proposition

| Stakeholder | Value Delivered |
|-------------|-----------------|
| **Citizens** | Free, private, 24/7 legal awareness in their own language — no lawyer fees for basic guidance |
| **Government** | Reduced burden on courts and police for basic procedural queries; improved legal literacy |
| **NGOs** | Scalable legal empowerment tool deployable in community centres |
| **Law Firms** | Junior lawyer/paralegal productivity tool for quick procedure lookups |
| **Educational Institutions** | Teaching tool for law and civic studies curricula |

### 20.3 Competitive Analysis

| Feature | Qanoon Agahi | ChatGPT / Gemini | Local Lawyer | LawSikho (India) |
|---------|-------------|-------------------|-------------|-------------------|
| Pakistani law focus | ✅ Curated corpus | ❌ General knowledge | ✅ Expert knowledge | ❌ India-focused |
| Privacy (no cloud) | ✅ 100% local | ❌ Cloud-based | ✅ Confidential | ❌ Cloud |
| Urdu support (voice) | ✅ Native | ⚠️ Limited | ✅ Native | ❌ Hindi/English |
| Cost | Free / low-cost | $20/month+ | PKR 2,000–10,000+ per visit | Subscription model |
| Structured output | ✅ Actionable steps | ❌ Unstructured text | ✅ Expert guidance | ❌ Course-based |
| Hallucination risk | ✅ RAG-grounded | ❌ High for niche law | ✅ Expert knowledge | N/A |
| 24/7 availability | ✅ Always on | ✅ Always on | ❌ Office hours | ✅ Always on |

### 20.4 Potential Business Models

| Model | Description | Target |
|-------|-------------|--------|
| **Freemium** | Basic queries free; premium features (saved history, detailed analysis) behind subscription | Individual users |
| **Government Licensing** | Deploy in police stations, courts, and public offices | Federal/Provincial government |
| **NGO Partnerships** | Provide the platform to legal aid organisations under grant funding | International development agencies |
| **Enterprise / SaaS** | Self-hosted deployment for law firms with custom corpora | Law firms, corporate legal departments |
| **Educational Licensing** | Bundled with law school curricula | Universities |

### 20.5 Social Impact Metrics

- **Legal awareness reach** — Potential to serve millions of Urdu-speaking citizens who cannot afford legal consultation
- **Gender impact** — Women in Pakistan disproportionately lack legal awareness about their rights (inheritance, divorce, domestic violence). Voice input lowers literacy barriers.
- **Rural access** — Deployable on any machine with a browser; does not require high-speed internet (fully offline)
- **Reduced court burden** — By guiding citizens to the correct court and procedure, reduces time wasted on mis-filed cases

---

## 21. Future Enhancements & Roadmap

### Short-term (v1.x)

| Feature | Description |
|---------|-------------|
| User authentication (backend) | Full login/register flow with JWT tokens and database |
| Query history | Save and retrieve past queries per user |
| Admin analytics (live) | Real backend integration for the admin dashboard |
| Conversation memory | Multi-turn conversations with context carryover |
| Corpus expansion | Additional legal documents (tax law, environmental law, cyber law) |

### Medium-term (v2.x)

| Feature | Description |
|---------|-------------|
| Regional language support | Punjabi, Sindhi, Pashto input via expanded ASR |
| Document upload | Allow users to upload legal documents for analysis |
| Case law integration | Add High Court and Supreme Court judgments to the corpus |
| Confidence scoring | Display a confidence level alongside each response |
| Feedback loop | Allow users to rate responses, improving quality over time |

### Long-term (v3.x)

| Feature | Description |
|---------|-------------|
| Mobile apps | Native Android (priority — Pakistan's dominant mobile OS) and iOS apps |
| Lawyer directory | Verified, geo-located lawyer recommendations |
| Government API integration | Real-time updates from legislative databases |
| Fine-tuned model | Custom Llama model fine-tuned on Pakistani legal Q&A pairs |
| Offline-first mobile | On-device inference using quantised models (e.g., llama.cpp on Android) |

---

## 22. Team & Contributions

| Member | Role | Contributions |
|--------|------|---------------|
| **Hania Mubeen** | Team Lead | Backend architecture, RAG pipeline design, LLM integration, system design |
| **Soha Mubin** | Research Lead & Frontend Developer | Data extraction, legal corpus research, frontend design, online research |
| **Suhaira Shafique** | Backend Developer & QA | Backend coding, data verification, documentation, quality assurance |
| **Areebaa Shakeel** | Documentation & Frontend Designer | Documentation, research support, log management, frontend design |

---

## 23. References & Acknowledgements

### Technologies & Models

- **Llama 3.1** — Meta AI. "Llama 3.1: Openly Available Foundation Models." Meta, 2024. [https://ai.meta.com/llama/](https://ai.meta.com/llama/)
- **Ollama** — Ollama Inc. Local LLM runtime. [https://ollama.com/](https://ollama.com/)
- **ChromaDB** — Chroma Inc. Open-source embedding database. [https://www.trychroma.com/](https://www.trychroma.com/)
- **Sentence Transformers** — Reimers, N. and Gurevych, I. "Sentence-BERT: Sentence Embeddings using Siamese BERT-Networks." EMNLP 2019.
- **paraphrase-multilingual-MiniLM-L12-v2** — HuggingFace Model Hub. [https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2](https://huggingface.co/sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2)
- **Whisper** — Radford, A. et al. "Robust Speech Recognition via Large-Scale Weak Supervision." OpenAI, 2022.
- **BM25** — Robertson, S. and Zaragoza, H. "The Probabilistic Relevance Framework: BM25 and Beyond." Foundations and Trends in Information Retrieval, 2009.
- **Reciprocal Rank Fusion** — Cormack, G.V., Clarke, C.L.A., and Büttcher, S. "Reciprocal Rank Fusion Outperforms Condorcet and Individual Rank Learning Methods." SIGIR 2009.
- **FastAPI** — Ramírez, S. FastAPI web framework. [https://fastapi.tiangolo.com/](https://fastapi.tiangolo.com/)
- **React** — Meta. React UI library. [https://react.dev/](https://react.dev/)
- **Vite** — Evan You. Next-generation frontend build tool. [https://vitejs.dev/](https://vitejs.dev/)
- **PyMuPDF** — Artifex Software. [https://pymupdf.readthedocs.io/](https://pymupdf.readthedocs.io/)

### Legal Corpus Sources

- Constitution of the Islamic Republic of Pakistan, 1973
- Pakistan Penal Code, 1860
- Code of Criminal Procedure, 1898
- Code of Civil Procedure, 1908
- General Clauses Act, 1897
- Contract Act, 1872
- Qanun-e-Shahadat Order, 1984
- Specific Relief Act, 1877
- Transfer of Property Act, 1882
- Juvenile Justice System Act, 2019
- Muslim Family Laws Ordinance, 1961
- Family Courts Act, 1964
- Civil Servants Act, 1973
- Prevention of Electronic Crimes Act (PECA), 2025

---

> **Document Version:** 1.0  
> **Last Updated:** July 2026  
> **Classification:** Public — Academic Project Documentation
