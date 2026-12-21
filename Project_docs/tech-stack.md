# Technology Stack — DEVIL (Devil's Advocate Panel)

This document explains the technologies, frameworks, libraries, and AI models used in DEVIL, what role each one plays, and why it was chosen for the project.

## 1. Frontend Stack (`frontend/`)

The frontend is responsible for everything the user sees and interacts with in the browser.

- **Next.js (`16.5.1`)**: A React framework that provides file-based routing, layouts, server-side route handlers (`/auth/callback`), and middleware for protecting private pages. Chosen because it cleanly separates public pages (landing, login, signup) from authenticated workspace pages (dashboard, panel room, evaluation).
- **React (`19.3.1`) & React DOM (`19.3.1`)**: The UI library used to build interactive components such as the three-column Panel Room and live chat inputs.
- **TypeScript (`^5`)**: Adds static type checking on top of JavaScript. Used in `frontend/types/index.ts` and `frontend/services/api/` to catch data mismatches between frontend components and backend FastAPI responses before runtime.
- **Tailwind CSS (`4.3.3`) & `@tailwindcss/turbopack` (`4.3.3`)**: A utility-first CSS framework used to build a consistent dark executive theme and color-code each AI persona (`VERDICT` in gold, `QUANT` in blue, `INSIGHT` in green).
- **React Hook Form (`^7.93.0`), `@hookform/resolvers` (`^7.0.20`), & Zod (`^4.6.7`)**: Handles form state and input validation for login/signup (`lib/validation/auth.ts`) and startup pitch submissions (`lib/validation/pitch.ts`). Chosen so invalid or incomplete pitches are caught immediately in the browser with clear messages.
- **Recharts (`^3.11.3`)**: A React charting library used in `EvaluationView` to render the RadarChart comparing startup readiness across evaluation dimensions.
- **Framer Motion (`^15.0.3`)**: Provides smooth UI transitions and animations.
- **Lucide React (`^1.92.0`)**: Supplies clean vector icons for agent badges, buttons, alerts, and navigation.
- **Class Variance Authority (`^0.7.1`), `clsx` (`^2.1.1`), & `tailwind-merge` (`^3.7.3`)**: Helper libraries used in `frontend/components/ui/` to create reusable buttons, cards, badges, and inputs with clean conditional styling.
- **Supabase JS & SSR (`@supabase/supabase-js` `^2.120.1`, `@supabase/ssr` `^0.12.7`)**: Official libraries for signing users in, storing session tokens in cookies, and reading the current user session in both Next.js Middleware and browser API calls.
- **ESLint (`^10`) & `eslint-config-next` (`16.5.1`)**: Static code linter that enforces React and Next.js best practices.

## 2. Backend Stack (`backend/`)

The backend is a Python service that handles security, AI orchestration, database operations, and PDF generation.

- **FastAPI**: A modern Python web framework used to build REST API endpoints (`/analyze`, `/chat/{agent_id}`, `/sessions`, `/report/pdf`). Chosen because it natively supports `async`/`await` (allowing all three AI agents to run in parallel), validates JSON automatically with Pydantic, and generates interactive API documentation at `/docs`.
- **Uvicorn**: The ASGI web server that runs the FastAPI application locally (`uvicorn main:app --reload`).
- **Pydantic**: Validates incoming JSON payloads (such as `PromptRequest`, `CreateSessionRequest`, and `ReportPdfRequest`) and ensures outgoing data matches expected schemas.
- **python-dotenv**: Loads secret keys and configuration values from `.env` files into environment variables so credentials are never hardcoded in source files.
- **PyJWT (`PyJWT[crypto]`)**: Verifies JSON Web Tokens (JWTs) sent by the frontend in `Authorization: Bearer <token>` headers. Supports both modern asymmetric keys (`ES256`, `RS256`, `EdDSA`) fetched from Supabase's JWKS endpoint and legacy `HS256` secrets.
- **Supabase Python SDK (`supabase`)**: Connects the backend to Supabase PostgreSQL for reading/writing `pitch_sessions`, running `pgvector` similarity searches (`match_document_chunks`), and uploading ingested datasets.
- **ReportLab (`reportlab`)**: A Python PDF generation library used in `backend/services/pdf_report.py`. Chosen because it creates crisp, multi-page A4 evaluation reports directly in memory with custom page headers, footers, scorecards, and markdown formatting without requiring an external browser or HTML-to-PDF binary.

## 3. AI Models and Why They Are Used

DEVIL uses cloud-hosted AI models accessed through official Python SDKs. Using cloud APIs avoids heavy local GPU requirements while keeping response times fast.

### 3.1 Primary LLM — Google Gemini (`gemini-3.8-flash`)

- **Library**: `google-genai`
- **Configuration**: `LLM_PRIMARY_PROVIDER=gemini`, `GEMINI_MODEL=gemini-3.8-flash`
- **What It Does**: Powers the three investor personas (`VERDICT`, `QUANT`, `INSIGHT`), summarizes older conversation rounds when history grows long, and generates the Supervisor's consolidated executive takeaway.
- **Why Selected**: Offers fast generation speed, strong instruction-following via `system_instruction`, and clean Markdown output—making it practical to run three agents concurrently on every pitch round.

### 3.2 Fallback LLM — Groq (`openai/gpt-oss-120b`)

- **Library**: `groq`
- **Configuration**: `GROQ_MODEL=openai/gpt-oss-120b`
- **What It Does**: Acts as an automatic backup in `backend/llm/provider.py`. If a Gemini API call fails (for example, due to rate limits or temporary downtime), the backend automatically retries the request using Groq.
- **Why Selected**: Prevents single-provider outages from breaking the user's pitch session and ensures high availability during demonstrations and grading.

### 3.3 Embedding Model — Gemini Embeddings (`gemini-embedding-001`)

- **Library**: `google-genai`
- **Configuration**: `GEMINI_EMBEDDING_MODEL=gemini-embedding-001`, `GEMINI_EMBEDDING_DIMENSIONS=768`
- **What It Does**: Converts text chunks from startup and macroeconomic datasets into `768`-number vectors during the RAG ingestion pipeline (`backend/ingestion/embedding_generator.py`).
- **Why Selected**: Produces compact `768`-dimensional semantic vectors in batches with `RETRIEVAL_DOCUMENT` task tuning, fitting directly into Supabase's `pgvector` HNSW index.

## 4. Database, Authentication, and External APIs

- **Supabase (PostgreSQL + Auth + `pgvector`)**:
  - **Authentication**: Handles user registration, password login, and OAuth/OTP verification without the team having to build custom password-hashing or email-verification servers.
  - **PostgreSQL with Row Level Security (RLS)**: Stores `pitch_sessions` and `profiles` with database-level rules (`auth.uid() = user_id`) so users can only access their own data.
  - **`pgvector` Extension**: Adds vector storage and cosine similarity search (`<=>`) to PostgreSQL via `document_chunks` and the `match_document_chunks` RPC function, avoiding the need for a separate vector database server.
- **Open Exchange Rates API (`open.er-api.com`)**:
  - Used by `backend/services/currency.py` to fetch the live USD-to-INR exchange rate (cached for 6 hours in memory). This ensures financial analyses in INR (`₹`) use real exchange rates rather than guessed numbers.
