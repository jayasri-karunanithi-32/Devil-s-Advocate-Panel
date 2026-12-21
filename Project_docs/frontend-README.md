# Frontend Documentation — DEVIL (Devil's Advocate Panel)

## 1. What the Frontend Does

The `frontend/` folder contains the Next.js web interface for DEVIL. It gives founders a clean, responsive workspace where they can:

- Sign up or log in securely using Supabase Authentication.
- View past and demo startup evaluations on their personal Dashboard.
- Fill out a structured startup pitch form with real-time validation.
- Debate three AI investor personas (**VERDICT**, **QUANT**, **INSIGHT**) side by side across multiple rounds or in private 1-on-1 chats.
- Review an Evaluation Scorecard with a RadarChart and download a formatted PDF report.

## 2. Folder and File Structure

### 2.1 Pages & Routing (`frontend/app/`)

Next.js App Router maps folders inside `app/` directly to URL routes:

- **`app/layout.tsx` & `app/globals.css`**: The root HTML shell, fonts, and Tailwind CSS v4 theme variables (including custom colors for `VERDICT`, `QUANT`, and `INSIGHT`).
- **`app/page.tsx`**: The public landing page explaining DEVIL and linking to `/login`, `/signup`, and `/dashboard`.
- **`app/error.tsx` & `app/not-found.tsx`**: Friendly fallback screens for unexpected runtime errors or missing URLs.
- **`app/(auth)/login/page.tsx` & `app/(auth)/signup/page.tsx`**: Login and registration pages rendering `AuthForm`.
- **`app/auth/callback/route.ts`**: Server route handler that completes OAuth or email verification links by exchanging Supabase codes/tokens for session cookies.
- **`app/(dashboard)/layout.tsx`**: Wraps all logged-in pages in the shared navigation bar and footer (`AppShell`).
- **`app/(dashboard)/dashboard/page.tsx`**: The user's home dashboard (`DashboardView`), showing saved sessions and sample demo sessions.
- **`app/(dashboard)/pitch/new/page.tsx`**: The new pitch submission page (`PitchForm`).
- **`app/(dashboard)/pitch/[id]/page.tsx`**: The live multi-agent interrogation room (`PanelRoom`) for a specific session `id`.
- **`app/(dashboard)/evaluation/[id]/page.tsx`**: The final evaluation scorecard and PDF export page (`EvaluationView`).

### 2.2 UI & Feature Components (`frontend/components/`)

- **`components/auth/auth-form.tsx`**: Handles email/password sign-in and sign-up with validation and clear error messages.
- **`components/dashboard/dashboard-view.tsx`**: Displays pitch session cards, status badges, and links to resume a panel or open an evaluation.
- **`components/pitch/pitch-form.tsx`**: Collects the 8+ structured pitch fields, validates them with Zod, creates a session via `POST /sessions`, triggers `POST /analyze`, and navigates to `/pitch/[id]`.
- **`components/pitch/panel-room.tsx`**: Manages the three-column interrogation workspace, tracks round progress (`currentRound` of `maxRounds`), sends panel-wide defenses (`POST /analyze`), sends 1-on-1 follow-ups (`POST /chat/{agent_id}`), and annotates USD figures with live INR values.
- **`components/pitch/persona-column.tsx`**: Renders a single persona's conversation feed, markdown formatting, direct chat input box, and clear-chat button.
- **`components/evaluation/evaluation-view.tsx`**: Builds the evaluation summary from session history, renders a Recharts `RadarChart`, and triggers PDF downloads via `POST /sessions/{id}/report/pdf`.
- **`components/agents/agent-badge.tsx`**: Displays each persona's icon, codename (`VERDICT`, `QUANT`, `INSIGHT`), and role badge.
- **`components/layout/`**: Shared layout pieces—`app-shell.tsx`, `navbar.tsx`, `footer.tsx`, and `brand-logo.tsx`.
- **`components/ui/`**: Reusable low-level UI building blocks (`badge.tsx`, `button.tsx`, `card.tsx`, `input.tsx`, `label.tsx`, `markdown-renderer.tsx`, `progress.tsx`, `skeleton.tsx`, `textarea.tsx`).

### 2.3 Configuration, Hooks, Helpers & Services

- **`config/agents.ts`**: Central definition of `vc_agent` (`VERDICT`), `finance_agent` (`QUANT`), and `market_agent` (`INSIGHT`), including their titles, focus areas, and theme classes.
- **`config/site.ts`**: App-wide branding text and `maxRounds` (`4`).
- **`hooks/use-sessions.ts`**: Custom React hooks (`useSessions`, `useSession`, `useIsHydrated`) that load session lists or a single session from the FastAPI backend.
- **`lib/supabase/`**:
  - `config.ts`: Reads `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` and checks whether Supabase is configured.
  - `client.ts`: Browser Supabase client (`createBrowserClient`) used by client components and `api/client.ts`.
  - `server.ts`: Cookie-aware server client (`createServerClient`) used in server components and `/auth/callback`.
  - `auth-helpers.ts`: Safely processes OAuth/OTP callback parameters and redirects.
- **`lib/validation/auth.ts` & `lib/validation/pitch.ts`**: Zod validation schemas for login/signup and pitch forms.
- **`lib/currency.ts` & `lib/utils.ts`**: `convertUsdTextToInr` helper for displaying INR equivalents alongside USD text, plus date and CSS class helpers.
- **`services/api/client.ts`**: Core `fetch` wrapper (`fetchWithAuth`, `apiRequest`, `apiRequestBlob`) that automatically attaches the user's Supabase JWT token to every backend request and turns HTTP errors into readable `ApiError` objects.
- **`services/api/panel.ts`**: High-level API functions (`panelApi`) and prompt builders (`formatPitchPrompt`, `formatFollowUpPrompt`, `formatDirectChatPrompt`).
- **`services/mock/demo-data.ts`**: Pre-built sample sessions (`MOCK_DEMO_SESSIONS`) for exploring the UI.
- **`services/storage/session-store.ts`**: Browser `localStorage` helper (`devil_pitch_sessions_v1`).
- **`types/index.ts`**: TypeScript interfaces for backend API responses and frontend session/evaluation models.
- **`middleware.ts`**: Next.js Middleware that protects private routes before pages render.

## 3. How Authentication and Route Protection Work

- **Protecting Private Pages**: `frontend/middleware.ts` watches `/dashboard/*`, `/pitch/*`, `/evaluation/*`, `/login`, and `/signup`. If a visitor is not logged in and tries to open `/dashboard`, they are redirected to `/login?redirectTo=/dashboard`. If a logged-in user opens `/login` or `/signup`, they are sent straight to `/dashboard`.
- **Graceful Local Fallback**: If Supabase environment variables are not configured yet (`isConfigured === false`), middleware skips redirects so developers can still inspect pages locally without crashing.
- **Sending Identity to the Backend**: Whenever the frontend calls FastAPI (`services/api/client.ts`), it reads the active session from Supabase (`supabase.auth.getSession()`) and adds `Authorization: Bearer <access_token>` to the request headers.

## 4. How the Frontend Communicates with the Backend

All backend communication is centralized in `frontend/services/api/panel.ts` so UI components never hardcode URLs or raw `fetch` calls:

- **Creating & Analyzing a Pitch**: `PitchForm` calls `panelApi.createSession(...)` to save the pitch in Supabase, formats the pitch with `formatPitchPrompt`, calls `panelApi.analyzePitch(...)` (`POST /analyze`), and saves the three persona responses with `panelApi.updateSession(...)`.
- **Panel Defenses & Direct Chats**: `PanelRoom` uses `formatFollowUpPrompt` + `panelApi.analyzePitch` for full-panel rounds, `formatDirectChatPrompt` + `panelApi.chatWithAgent` for 1-on-1 questions, and `panelApi.deleteAgentChat` to clear a persona's direct chat.
- **Currency & PDF Export**: `PanelRoom` calls `panelApi.getCurrencyRate()` (`GET /currency/rate`) on mount for live USD-to-INR display. `EvaluationView` calls `panelApi.downloadEvaluationReportPdf(...)` (`POST /sessions/{id}/report/pdf`) using `apiRequestBlob` to trigger a browser file download.

## 5. Setup and Execution Commands

### 5.1 Configure Environment Variables

Copy `frontend/.env.example` to `frontend/.env.local` and set:

- `NEXT_PUBLIC_API_URL=http://127.0.0.1:8000`
- `NEXT_PUBLIC_SUPABASE_URL=<your_supabase_project_url>`
- `NEXT_PUBLIC_SUPABASE_ANON_KEY=<your_supabase_anon_key>`

Never put `SUPABASE_SERVICE_ROLE_KEY` or private backend API keys in `NEXT_PUBLIC_` variables, because those are exposed to the browser.

### 5.2 Install and Run Locally

Run these commands from the `frontend/` folder:

```bash
npm install
npm run dev
```

Open `http://localhost:3000` in your browser. Make sure the FastAPI backend is also running on `http://127.0.0.1:8000`.

### 5.3 Production Build and Linting

```bash
npm run build
npm run start
npm run lint
```
