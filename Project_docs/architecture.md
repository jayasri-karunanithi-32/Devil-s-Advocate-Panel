# System Architecture — DEVIL (Devil's Advocate Panel)

## 1. What DEVIL Is and How It Works

DEVIL (Devil's Advocate Panel) is a web application that helps startup founders test and strengthen their business ideas before pitching to real investors. Instead of receiving generic encouragement, a founder submits a structured pitch and faces critical questioning from an AI-powered investor panel.

The panel is made up of three specialized AI personas, each looking at the startup from a different angle:

- **VERDICT (Skeptical Venture Capitalist)**: Examines whether the startup is worth investing in, how defensible the idea is against competitors, and whether the business can scale.
- **QUANT (Financial Analyst)**: Stress-tests the numbers—pricing, revenue model, unit economics, burn rate, and how long the requested funding will last.
- **INSIGHT (Market Realist)**: Questions whether customers actually want the product, how hard it is to reach buyers, and what alternatives already exist.

A fourth coordinator component, the **Supervisor**, acts like the lead partner running the meeting. It prepares the context for each persona, runs all three personas at the same time, remembers earlier rounds of discussion, and writes a short executive summary of their combined feedback.

## 2. High-Level System Structure

DEVIL is divided into three main layers that each have a clear job:

- **Frontend (`frontend/`)**: The website that the founder sees and interacts with in their browser. Built with Next.js and React, it handles login/signup, the pitch submission form, the multi-round panel room, the final evaluation scorecard, and PDF report downloads.
- **Backend (`backend/`)**: The Python server built with FastAPI. It verifies that requests come from a logged-in user, manages pitch sessions, coordinates the AI personas through the Supervisor, fetches live USD-to-INR currency exchange rates, and generates downloadable PDF reports.
- **Supabase Platform (Database, Auth & Vector Storage)**: An external cloud backend service that handles user accounts (Supabase Auth), stores pitch sessions and user profiles in a PostgreSQL database, and stores datasets and text embeddings for Retrieval-Augmented Generation (RAG) using `pgvector`.

```mermaid
flowchart TB
    User["Founder in Web Browser"]

    subgraph Frontend["Frontend (Next.js Web App)"]
        Pages["Pages: Dashboard, Pitch Form, Panel Room, Evaluation"]
        MW["Middleware (Checks Login Before Opening Protected Pages)"]
        API["API Client (Attaches User Login Token to Requests)"]
    end

    subgraph Backend["Backend (FastAPI Python Server)"]
        Auth["Auth Check (Verifies User Token)"]
        Routes["API Endpoints (/sessions, /analyze, /chat, /report/pdf)"]
        Sup["Supervisor (Manages Memory & Coordinates Agents)"]
        Agents["3 AI Personas (VERDICT, QUANT, INSIGHT)"]
        LLM["LLM Provider (Google Gemini + Groq Fallback)"]
        Services["Helpers (Live Currency Rate & PDF Generator)"]
    end

    subgraph Supabase["Supabase (Cloud Database & Auth)"]
        SAuth["User Authentication"]
        PG["PostgreSQL Database (pitch_sessions, profiles)"]
        Vec["pgvector Storage (document_chunks, structured_records)"]
    end

    Ext["External AI & FX Services (Gemini, Groq, open.er-api.com)"]

    User --> MW --> Pages
    Pages -->|Login / Signup| SAuth
    Pages --> API -->|HTTPS + Bearer Token| Routes
    Routes --> Auth
    Auth -.->|Verifies Token| SAuth
    Routes --> PG
    Routes --> Sup
    Routes --> Services
    Sup --> Agents --> LLM --> Ext
    Services -->|Live USD to INR| Ext
```

### How the Diagram Connects

- When a founder opens a protected page like `/dashboard` or `/pitch/new`, Next.js Middleware checks with Supabase Auth to confirm the user is signed in.
- When the founder submits a pitch or sends a reply, the frontend API client attaches the user's JSON Web Token (JWT) and sends an HTTP request to FastAPI.
- FastAPI's `auth.py` verifies the token, loads or saves the session in Supabase PostgreSQL, and hands AI requests to the Supervisor.
- The Supervisor builds prompts for VERDICT, QUANT, and INSIGHT, sends them to Google Gemini (with Groq as an automatic backup), and returns the combined responses to the browser.

## 3. Complete User Journey

Here is what happens step by step from the moment a founder opens DEVIL to downloading their final report:

- **Step 1 — Sign Up or Log In**: The founder creates an account or logs in at `/login` or `/signup`. Supabase Auth issues session cookies and an access token. If the user clicks an email confirmation or OAuth link, `/auth/callback` exchanges the code for a valid session and redirects to `/dashboard`.
- **Step 2 — View Dashboard**: On `/dashboard`, the founder sees their saved pitch sessions (loaded from `GET /sessions`) as well as pre-loaded demo sessions they can explore.
- **Step 3 — Submit a Startup Pitch**: On `/pitch/new`, the founder fills out a structured form: startup name, industry, problem statement, proposed solution, target audience, business model, revenue model, funding requirement, and optional extra context.
- **Step 4 — Initial Panel Interrogation (Round 1)**: Submitting the form creates a new session in PostgreSQL (`POST /sessions`) and sends the pitch to `POST /analyze`. All three AI personas evaluate the pitch in parallel and return focused critiques. The founder is redirected to `/pitch/[id]` (the Panel Room).
- **Step 5 — Multi-Round Defense (Rounds 2 to 4)**: In the Panel Room, the founder reads each persona's feedback side by side. They can submit a panel-wide defense (up to `maxRounds = 4`) so all three personas respond to their counter-arguments while remembering earlier rounds.
- **Step 6 — Direct 1-on-1 Follow-Up**: If the founder wants to dig deeper with just one investor—for example, asking QUANT a specific pricing question—they can type directly into that persona's column (`POST /chat/{agent_id}`). Direct chats are isolated to that persona and can also be cleared independently (`DELETE /sessions/{session_id}/chat/{agent_id}`).
- **Step 7 — Final Evaluation & PDF Export**: Clicking through to `/evaluation/[id]` opens the Final Evaluation page (`EvaluationView`), which displays an overall readiness score, a multi-dimensional RadarChart, and per-persona summaries. Clicking **Download PDF Report** calls `POST /sessions/{session_id}/report/pdf` and downloads a formatted A4 PDF generated by ReportLab.

```mermaid
sequenceDiagram
    participant F as Founder
    participant FE as Frontend (PitchForm / PanelRoom)
    participant BE as Backend (FastAPI + Supervisor)
    participant AI as VERDICT, QUANT, INSIGHT
    participant DB as Supabase PostgreSQL

    F->>FE: 1. Fill and submit pitch form
    FE->>BE: 2. POST /sessions (save new pitch)
    BE->>DB: Insert row in pitch_sessions
    FE->>BE: 3. POST /analyze (send pitch prompt + session_id)
    BE->>DB: Load session context
    par Run all 3 personas at the same time
        BE->>AI: VERDICT prompt
        BE->>AI: QUANT prompt
        BE->>AI: INSIGHT prompt
    end
    AI-->>BE: Return 3 critiques
    BE->>BE: Supervisor writes executive takeaway
    BE-->>FE: Return responses + consolidated summary
    FE->>BE: 4. PATCH /sessions/{id} (save messages to history)
    BE->>DB: Update pitch_sessions
```

## 4. How the Supervisor and AI Personas Work Together

Without a coordinator, three separate AI calls would forget what happened in earlier rounds or repeat the same points. The Supervisor (`backend/supervisor/supervisor.py`) solves this by managing memory and structure:

- **Channel Filtering**: It separates shared panel-room messages from 1-on-1 direct chat messages so a private question to QUANT does not leak into VERDICT's or INSIGHT's context.
- **Conversation Memory Compression**: If a session has more than 6 messages (`RECENT_MESSAGE_LIMIT = 6`), the Supervisor asks the LLM to summarize the older rounds into concise bullet points while preserving numbers and unresolved risks. If the LLM summary call fails, it falls back to a deterministic text condensation so the session never crashes.
- **Self-Consistency**: For each persona, the Supervisor includes that agent's own first and most recent analysis in the prompt so the persona stays consistent across rounds.
- **Live Currency Context**: Before calling the agents, the Supervisor fetches a live USD-to-INR rule from `services/currency.py` so financial figures are presented in Indian Rupees (`₹`) when a live rate is available, without ever inventing an exchange rate.
- **Parallel Execution & Synthesis**: Using Python's `asyncio.gather`, the Supervisor runs VERDICT, QUANT, and INSIGHT concurrently so the founder does not have to wait for three sequential LLM calls. Afterward, `consolidate_assessments` produces a 3–5 bullet executive takeaway highlighting consensus risks and the top priority to prove next.

## 5. Retrieval-Augmented Generation (RAG) Workflow

**What is RAG?** Large Language Models only know what they were trained on. Retrieval-Augmented Generation (RAG) is a technique where external reference data is converted into searchable numerical vectors (embeddings) and stored in a database so relevant facts can be looked up and injected into an AI prompt.

In DEVIL, the RAG infrastructure is organized into two parts:

- **Offline Data Ingestion Pipeline (`backend/ingestion/`)**: A standalone Python pipeline that processes 10 cleaned CSV datasets in `backend/dataset/` (covering startup funding, financials, job/market trends, and macroeconomic CPI/GDP indicators).
  - **Loading & Validation**: `csv_loader.py` and `data_validator.py` read each CSV and check that required columns and data types are valid.
  - **Dual Output**: `data_transformer.py` extracts structured numerical records (for SQL/JSONB queries), while `document_builder.py` formats readable text documents for semantic search.
  - **Chunking**: `chunker.py` splits long text documents into overlapping pieces (`800` characters per chunk with `120` characters of overlap) so context is not lost at boundaries.
  - **Embedding Generation**: `embedding_generator.py` sends batches of chunks to Google's `gemini-embedding-001` model to create `768`-dimensional vectors.
  - **Vector Storage**: `supabase_uploader.py` uploads structured rows into `structured_records`, text chunks + vectors into `document_chunks` (indexed with `pgvector` HNSW), and run logs into `ingestion_runs`.
- **Retrieval Layer (`backend/database/supabase.py`)**: Provides `query_similar_chunks`, which calls the PostgreSQL `match_document_chunks` RPC function to find the most similar document chunks using cosine distance (`<=>`), with optional filtering by `domain` or `dataset_name`.
- **Current Runtime Status**: The ingestion pipeline and `pgvector` retrieval function are fully implemented and tested. At runtime, the three agent tool files (`Agents/verdict/tools.py`, `Agents/quant/tools.py`, and `Agents/insight/tools.py`) currently define empty tool lists (`[]`), meaning the agents currently rely on the structured pitch data, persistent session memory, and LLM reasoning during live evaluations.

```mermaid
flowchart LR
    CSV["CSV Datasets (backend/dataset/)"] --> Validate["Load & Validate CSV Rows"]
    Validate --> Transform["Extract Structured Metrics"]
    Validate --> Build["Build Text Documents"]
    Build --> Chunk["Split into 800-char Chunks"]
    Chunk --> Embed["Generate 768-d Gemini Embeddings"]
    Transform --> Upload["Upload to Supabase"]
    Embed --> Upload
    Upload --> DB["PostgreSQL + pgvector (structured_records & document_chunks)"]
    DB -.->|Future / On-Demand Lookup| RPC["match_document_chunks RPC"]
```
