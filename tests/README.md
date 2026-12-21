# DEVIL – Devil's Advocate Panel Test Suite

This directory contains the unified root-level test suite for **DEVIL (Devil's Advocate Panel)**, covering both the Python FastAPI backend and the Next.js / React frontend.

Every implemented feature is mapped to **two test cases** (one positive test verifying expected behaviour with valid input, and one negative test verifying error handling, validation, or failure behaviour) without duplicating existing tests in `backend/tests/` or `frontend/lib/supabase/auth-helpers.test.ts`.

## 1. Testing Frameworks

- **Backend**: `pytest` (with `unittest.mock`, `fastapi.testclient.TestClient`, and `backend/venv`).
- **Frontend**: `vitest`, `@testing-library/react`, `@testing-library/jest-dom`, and `jsdom`.

All external services (Google Gemini, Groq, Supabase Auth/PostgreSQL, and `open.er-api.com`) are mocked so tests run offline, repeatably, and without paid API calls.

## 2. Feature-Wise Test Coverage

### 2.1 Backend Tests (`tests/*.py`)

- **Authentication (`tests/test_auth.py`)**
  - Positive: `test_verify_supabase_jwt_extracts_authenticated_user` — verifies `AuthenticatedUser` extraction (`id`, `email`, `role`) from a valid JWT.
  - Negative: `test_verify_supabase_jwt_rejects_missing_subject_claim` — verifies HTTP `401` is raised when `sub` is missing.
- **AI Agents — VERDICT, QUANT, INSIGHT (`tests/test_ai_agents.py`)**
  - VERDICT Positive: `test_verdict_executes_with_context_and_prompt` — verifies context formatting and `VERDICT_SYSTEM_PROMPT` usage.
  - VERDICT Negative: `test_verdict_rejects_blank_prompt` — verifies `ValueError` on whitespace-only prompt.
  - QUANT Positive: `test_quant_uses_quant_system_prompt` — verifies `QUANT_SYSTEM_PROMPT` delegation.
  - QUANT Negative: `test_quant_rejects_empty_prompt` — verifies `ValueError` on empty prompt.
  - INSIGHT Positive: `test_insight_returns_market_analysis` — verifies `INSIGHT_SYSTEM_PROMPT` delegation.
  - INSIGHT Negative: `test_insight_raises_when_providers_fail` — verifies `RuntimeError` propagation on provider failure.
- **LLM Provider Selection & Fallback (`tests/test_llm_provider.py`)**
  - Positive: `test_generate_response_falls_back_to_groq_when_gemini_fails` — verifies automatic fallback from Gemini to Groq.
  - Negative: `test_generate_response_rejects_unsupported_provider` — verifies `ValueError` for unknown provider names.
- **Supervisor & Multi-Round Orchestration (`tests/test_supervisor.py`)**
  - Positive: `test_consolidate_and_orchestrate_agent_chat_succeeds` — verifies `consolidate_assessments` and `orchestrate_agent_chat` with session context.
  - Negative: `test_orchestrate_agent_chat_raises_for_unowned_session` — verifies `SessionAccessError` for missing/unowned sessions.
- **RAG & Knowledge Retrieval (`tests/test_rag.py`)**
  - Positive: `test_chunk_documents_and_connection_check_succeed` — verifies overlapping chunking with metadata preservation and `check_supabase_connection` readiness.
  - Negative: `test_query_similar_chunks_rejects_empty_embedding_and_missing_tables` — verifies `ValueError` on empty embedding and `schema_ready=False` when tables are missing.
- **Session Management (`tests/test_sessions.py`)**
  - Positive: `test_session_lifecycle_create_list_patch_and_delete_direct_chat` — verifies `POST /sessions`, `GET /sessions`, `PATCH /sessions/{id}`, and `DELETE /sessions/{id}/chat/{agent_id}`.
  - Negative: `test_session_endpoints_return_404_when_not_found_or_invalid_agent` — verifies HTTP `404` on missing/unowned sessions or invalid `agent_id`.
- **PDF Report Generation (`tests/test_pdf_report.py`)**
  - Positive: `test_generate_evaluation_pdf_returns_valid_pdf_bytes` — verifies `%PDF` output and sanitized filename generation.
  - Negative: `test_report_pdf_endpoint_rejects_invalid_payload_with_422` — verifies HTTP `422` on incomplete `ReportPdfRequest`.
- **Currency Conversion (`tests/test_currency.py`)**
  - Positive: `test_currency_rate_endpoint_and_instruction_with_live_rate` — verifies `GET /currency/rate` and INR prompt rule with mocked FX data.
  - Negative: `test_currency_rate_returns_null_when_fx_api_unavailable` — verifies `None` return and anti-hallucination prompt rule on network failure.
- **Backend API Integration & Validation (`tests/test_api.py`)**
  - Positive: `test_analyze_and_chat_endpoints_return_expected_json` — verifies `/analyze` and `/chat/{agent_id}` response contracts.
  - Negative: `test_analyze_blank_prompt_returns_400_and_invalid_agent_returns_404` — verifies HTTP `400` and `404` error handling.

### 2.2 Frontend Tests (`tests/*.test.ts`, `tests/*.test.tsx`)

- **Dashboard & Navigation (`tests/test_dashboard.test.tsx`)**
  - Positive: renders `Navbar` and `DashboardView` with loaded pitch sessions.
  - Negative: renders error card with `Retry` button when session loading fails.
- **Pitch Submission & Validation (`tests/test_pitch_submission.test.tsx`)**
  - Positive: validates complete pitch via `pitchSubmissionSchema` and submits to `analyzePitch` and `createSession`.
  - Negative: rejects invalid pitch input and displays an `alert` banner when `analyzePitch` fails.
- **Authentication Form & Validation (`tests/test_auth_ui.test.tsx`)**
  - Positive: validates `loginSchema` / `signupSchema` and renders `AuthForm` in login mode.
  - Negative: rejects mismatched signup passwords and displays `initialError`.
- **Panel Room & Multi-Round Interrogation (`tests/test_panel_room.test.tsx`)**
  - Positive: renders `VERDICT`, `QUANT`, and `INSIGHT` columns and submits a panel defense round.
  - Negative: displays an error banner when `analyzePitch` fails during a defense round.
- **Final Evaluation & PDF Download (`tests/test_evaluation.test.tsx`)**
  - Positive: renders evaluation scorecard and triggers `downloadEvaluationReportPdf`.
  - Negative: renders `Evaluation not found` when session is unavailable.
- **Frontend API Client & Currency Helper (`tests/test_frontend_api_currency.test.ts`)**
  - Positive: attaches Supabase Bearer JWT in `apiRequest` and converts `$2.0M` to INR when rate is provided.
  - Negative: throws `ApiError` with backend `detail` on HTTP errors and preserves USD text when rate is `null`.

## 3. Installation Instructions

### Backend

From the repository root:

```bash
cd backend
python -m venv venv
venv\Scripts\activate
pip install -r requirements.txt
pip install pytest
```

### Frontend

From the repository root:

```bash
npm --prefix frontend install --legacy-peer-deps -D vitest vite @vitejs/plugin-react @testing-library/react @testing-library/jest-dom @testing-library/dom jsdom
```

## 4. Running the Tests

Run all commands from the repository root (`DEVIL/`).

### Run Root Backend Tests (Pytest)

```bash
backend\venv\Scripts\python.exe -m pytest tests -v
```

### Run Existing Backend Tests (Pytest)

```bash
backend\venv\Scripts\python.exe -m pytest backend\tests -v
```

### Run Frontend Tests (Vitest)

```bash
frontend\node_modules\.bin\vitest.cmd run --config tests/vitest.config.ts
```

### Run Existing Frontend Auth Helper Tests (Node Test Runner)

```bash
node --experimental-strip-types --test frontend/lib/supabase/auth-helpers.test.ts
```

### Run the Complete Test Suite

```powershell
backend\venv\Scripts\python.exe -m pytest tests backend\tests -v; frontend\node_modules\.bin\vitest.cmd run --config tests/vitest.config.ts; node --experimental-strip-types --test frontend/lib/supabase/auth-helpers.test.ts
```
