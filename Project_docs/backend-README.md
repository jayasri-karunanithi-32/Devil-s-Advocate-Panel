# Backend Documentation — DEVIL (Devil's Advocate Panel)

## 1. What the Backend Does

The `backend/` folder contains the Python server for DEVIL, built with FastAPI. While the frontend handles what the user sees, the backend is responsible for everything that requires security, AI reasoning, or database access:

- **Verifying User Identity**: Checks the login token (JWT) sent by the frontend so only authenticated users can run analyses or view their sessions.
- **Coordinating the AI Panel**: Uses a Supervisor module to prepare context, run the three investor personas (**VERDICT**, **QUANT**, **INSIGHT**) at the same time, and summarize their feedback.
- **Managing LLM Reliability**: Sends AI prompts to Google Gemini first and automatically falls back to Groq if Gemini fails.
- **Saving & Loading Pitch Sessions**: Reads and updates user-owned pitch sessions in Supabase PostgreSQL.
- **Generating PDF Reports & Live Currency Rates**: Fetches live USD-to-INR exchange rates and builds downloadable A4 PDF evaluation reports.
- **Running the RAG Ingestion Pipeline**: Processes CSV datasets into structured records and `pgvector` embeddings in Supabase.

## 2. Folder and File Structure

Every important folder and file inside `backend/` has a specific responsibility:

- **`backend/main.py`**: The main FastAPI application file. It sets up CORS (so the frontend at `localhost:3000` and Vercel can call it), defines Pydantic request models, and registers all API endpoints.
- **`backend/server.py`**: A short launcher script that starts `uvicorn` on `127.0.0.1:8000` with auto-reload enabled for local development.
- **`backend/auth.py`**: Handles authentication. `get_current_user` extracts the `Bearer <token>` header from incoming requests, and `verify_supabase_jwt` verifies it using Supabase's public JWKS keys (`ES256`, `RS256`, `EdDSA`) or an optional `HS256` secret.
- **`backend/requirements.txt`**: Lists the Python packages needed to run the backend (`fastapi`, `uvicorn`, `python-dotenv`, `google-genai`, `groq`, `supabase`, `PyJWT[crypto]`, `reportlab`).
- **`backend/.env.example`**: A template showing all environment variables the backend expects (API keys, Supabase URL, ingestion tuning) without exposing real secrets.

### 2.1 AI Personas (`backend/Agents/`)

Each persona lives in its own subfolder (`verdict/`, `quant/`, `insight/`) with identical file roles:

- **`backend/Agents/verdict/`**: The **VERDICT** (`vc_agent`, Skeptical VC) persona, focused on investability, competitive moat, scalability, and capital risk.
- **`backend/Agents/quant/`**: The **QUANT** (`finance_agent`, Financial Analyst) persona, focused on unit economics, margins, cash burn, and runway in INR (`₹`).
- **`backend/Agents/insight/`**: The **INSIGHT** (`market_agent`, Market Realist) persona, focused on customer urgency, willingness to pay, and go-to-market friction.
- **Inside each persona folder**:
  - `prompt.py`: Stores the system prompt defining the persona's role, anti-hallucination rules, and Markdown output format.
  - `agent.py`: Exposes `run_verdict`, `run_quant`, or `run_insight`, calling `llm.provider.generate_response`.
  - `chains.py`: Helper wrapper that formats optional context before calling the agent.
  - `tools.py`: Placeholder for external agent tools (currently an empty list `[]`).
  - `test_agent.py`: Agent-level test script.

### 2.2 Supervisor & LLM Provider

- **`backend/supervisor/supervisor.py`**: The brain of multi-round panel sessions. It loads the user's session from Supabase (`load_session_context`), filters panel vs. direct messages, summarizes older rounds (`summarize_older_messages`), builds enriched prompts (`build_agent_prompt`), runs all three agents concurrently (`orchestrate_panel`) or a single agent (`orchestrate_agent_chat`), and synthesizes an executive takeaway (`consolidate_assessments`).
- **`backend/supervisor/prompt.py`**: Holds `SUPERVISOR_SUMMARY_PROMPT` (for compressing older rounds) and `SUPERVISOR_CONSOLIDATION_PROMPT` (for writing the 3–5 bullet partner takeaway).
- **`backend/llm/provider.py`**: Shared LLM gateway (`generate_response`). Calls the primary provider (`gemini` by default, using `gemini-3.8-flash`) and automatically falls back to `groq` (`openai/gpt-oss-120b`) if the primary call fails.

### 2.3 Database, Services & Ingestion

- **`backend/database/supabase.py`**: Initializes and caches the Supabase client (`get_supabase_client`), checks schema readiness (`check_supabase_connection`), defines the `pgvector` DDL (`get_schema_sql`), and provides `query_similar_chunks` for vector similarity search.
- **`backend/database/sessions.py`**: CRUD functions (`list_user_sessions`, `get_user_session`, `create_user_session`, `update_user_session`, `delete_agent_chat_messages`) scoped by `user_id` on the `pitch_sessions` table.
- **`backend/database/schema.sql`**, **`pitch_sessions.sql`**, **`auth_profiles.sql`**: SQL scripts to create the database tables, `pgvector` HNSW index, `match_document_chunks` RPC function, and Row Level Security (RLS) policies in Supabase.
- **`backend/services/currency.py`**: Fetches the live USD-to-INR rate from `open.er-api.com` (cached for 6 hours) and builds the currency rule injected into agent prompts.
- **`backend/services/pdf_report.py`**: Uses ReportLab to convert a Final Evaluation JSON payload into a styled, multi-page A4 PDF (`generate_evaluation_pdf`).
- **`backend/dataset/`**: Contains 10 cleaned CSV datasets (`insight_data1.csv`, `insight_data2.csv`, `quant_data1.csv`–`quant_data3.csv`, `verdict_data1.csv`–`verdict_data2.csv`, and country/CPI/GDP metadata).
- **`backend/ingestion/`**: Modular offline RAG pipeline:
  - `config.py`: `DATASET_SPECS` and `IngestionConfig` (chunk size `800`, overlap `120`, embedding model `gemini-embedding-001`, `768` dimensions).
  - `csv_loader.py` & `data_validator.py`: Load CSVs and validate required columns and types.
  - `data_transformer.py` & `document_builder.py`: Prepare structured JSONB records and readable text documents.
  - `chunker.py`: Splits documents into overlapping chunks with deterministic SHA-256 IDs.
  - `embedding_generator.py`: Generates 768-dimensional Gemini embeddings in batches with retry logic.
  - `supabase_uploader.py`: Deduplicates and batch-upserts records into Supabase.
  - `ingestion_pipeline.py` & `logger.py`: CLI orchestrator (`--dry-run`, `--available-only`, `--datasets`) and stage-tagged logging.
- **`backend/tests/`**: Unit tests covering authentication (`test_auth.py`), CORS (`test_cors.py`), ingestion (`test_ingestion_pipeline.py`), PDF generation (`test_pdf_report.py`), and supervisor memory (`test_supervisor.py`).

## 3. API Endpoints Explained

Unless noted otherwise, every endpoint requires `Authorization: Bearer <supabase_access_token>`.

- **`GET /`** and **`GET /health`**: Public endpoints used to verify the API server is running (`{"status": "healthy"}`).
- **`GET /currency/rate`**: Public endpoint returning `{"base": "USD", "target": "INR", "rate": <float|null>}`. Returns `null` if the external FX API is unreachable instead of guessing.
- **`POST /analyze`**: Runs a full panel round. Accepts `{"prompt": "...", "session_id": "..."}`, invokes VERDICT, QUANT, and INSIGHT in parallel through the Supervisor, and returns all three `responses` plus `consolidated_summary`.
- **`POST /chat/{agent_id}`**: Runs a 1-on-1 follow-up with a single persona (`vc_agent`, `finance_agent`, or `market_agent`) using that persona's filtered session history.
- **`GET /sessions`**: Returns all pitch sessions owned by the logged-in user, newest first.
- **`GET /sessions/{session_id}`**: Returns a single user-owned session (or `404` if not found).
- **`POST /sessions`**: Creates and saves a new pitch session in `pitch_sessions`.
- **`PATCH /sessions/{session_id}`**: Saves new messages, updates `currentRound`, or marks a session `completed`.
- **`DELETE /sessions/{session_id}/chat/{agent_id}`**: Clears only the direct 1-on-1 messages (`channel == "direct"`) for the specified persona while keeping the main panel transcript intact.
- **`POST /sessions/{session_id}/report/pdf`**: Verifies session ownership, builds a ReportLab PDF from the evaluation payload, and streams it back as a downloadable `.pdf` file.

## 4. How Persistent Memory Works in the Supervisor

When a founder sends a Round 2 or Round 3 defense, the Supervisor (`build_agent_prompt`) automatically assembles a structured prompt for each agent:

- **Currency Instruction**: Tells the agent the live USD-to-INR rate (or instructs it not to invent one if unavailable).
- **Pitch Context**: A brief summary of the startup's name, industry, problem, solution, target audience, business model, revenue model, and funding request.
- **Earlier Rounds Summary**: Once a session has more than 6 messages, older messages are condensed into bullet points so prompts stay fast and within token limits.
- **Agent's Own Prior Analysis**: Includes the agent's own first and latest response so it does not contradict itself.
- **Recent History**: The most recent 6 messages relevant to that channel.

## 5. Setup, Ingestion, and Testing Commands

### 5.1 Configure Environment Variables

Copy `backend/.env.example` to `backend/.env` and fill in your keys (never commit `.env` to Git):

- `LLM_PRIMARY_PROVIDER=gemini`
- `GEMINI_API_KEY`, `GEMINI_MODEL=gemini-3.8-flash`
- `GROQ_API_KEY`, `GROQ_MODEL=openai/gpt-oss-120b`
- `GEMINI_EMBEDDING_MODEL=gemini-embedding-001`, `GEMINI_EMBEDDING_DIMENSIONS=768`
- `SUPABASE_URL`, `SUPABASE_SERVICE_ROLE_KEY`, `SUPABASE_JWT_AUDIENCE=authenticated`

### 5.2 Install Dependencies and Start the Server

Run these commands from the `backend/` folder:

```bash
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
uvicorn main:app --reload
```

You can also run `python server.py`. Once running, open `http://127.0.0.1:8000/docs` in your browser to view and test the interactive FastAPI documentation.

### 5.3 Run the RAG Ingestion Pipeline & Unit Tests

Test the CSV loading, validation, and chunking locally without calling Gemini or Supabase:

```bash
python -m ingestion.ingestion_pipeline --dry-run --available-only
```

Run the full ingestion pipeline to generate embeddings and upload to Supabase:

```bash
python -m ingestion.ingestion_pipeline --available-only
```

Run the backend unit test suite:

```bash
python -m unittest discover -s tests
```
