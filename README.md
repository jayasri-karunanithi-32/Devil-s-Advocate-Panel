# DEVIL – Devil's Advocate Panel

## 1. What Does DEVIL Do?

DEVIL (Devil's Advocate Panel) is an AI-powered startup pitch evaluation platform that simulates an investor panel to critically analyze startup ideas.

Founders can submit their startup pitches and receive evaluations from three specialized AI personas:

- **VERDICT – Skeptical VC:** Evaluates investment potential, business viability, scalability and potential risks.
- **QUANT – Financial Analyst:** Analyzes revenue models, funding requirements, financial sustainability and business economics.
- **INSIGHT – Market Realist:** Evaluates market demand, target audience, competition and market opportunities.

A Supervisor Agent coordinates the evaluations from all three personas and generates a consolidated final assessment.

### Key Features

- Multi-agent AI-powered startup pitch evaluation.
- Three specialized investor personas.
- Supervisor-based evaluation and consolidated feedback.
- Retrieval-Augmented Generation (RAG) for contextual information retrieval.
- User registration and authentication.
- Pitch evaluation session management.
- Final evaluation report with strategic recommendations.
- Downloadable PDF evaluation reports.

## 2. AI Models Used and Why

DEVIL uses cloud-based Large Language Models (LLMs) for startup pitch evaluation and an embedding model for its RAG pipeline.

### Primary LLM – Google Gemini

- **Provider:** Google Gemini
- **Model:** `gemini-3.8-flash`
- **Environment Variable:** `GEMINI_API_KEY`

Gemini is configured as the primary LLM provider. It is used by the AI evaluation workflow to generate responses from the specialized personas and support the supervisor's evaluation.

### Fallback LLM – Groq

- **Provider:** Groq
- **Model:** `openai/gpt-oss-120b`
- **Environment Variable:** `GROQ_API_KEY`

Groq is configured as an alternative LLM provider through the existing fallback mechanism. It helps maintain service availability when the primary provider experiences temporary capacity or availability issues.

### Embedding Model – Gemini

- **Provider:** Google Gemini
- **Model:** `gemini-embedding-001`
- **Embedding Dimensions:** `768`

The embedding model converts text into numerical vector representations. These vectors are stored in Supabase PostgreSQL using pgvector and used for semantic similarity search in the RAG pipeline.

### Why These Models?

- Gemini provides the primary LLM capability for startup pitch analysis.
- Groq provides an alternative provider to improve execution reliability.
- Gemini Embedding supports semantic search and contextual information retrieval.
- Together, these models support the multi-agent evaluation and RAG workflows.

## 3. How to Run the Project

### Prerequisites

Make sure the following are installed:

- Python
- Node.js and npm
- Git
- Supabase account
- Google Gemini API key
- Groq API key

### Step 1: Clone the Repository

```bash
git clone https://github.com/jayasri-karunanithi-32/Devil-s-Advocate-Panel.git
```

Navigate to the project directory:

```bash
cd Devil-s-Advocate-Panel
```

### Step 2: Backend Setup

Navigate to the backend directory:

```bash
cd backend
```

Create a Python virtual environment:

```bash
python -m venv venv
```

Activate the virtual environment.

**Windows:**

```bash
venv\Scripts\activate
```

**Linux / macOS:**

```bash
source venv/bin/activate
```

Install the required dependencies:

```bash
pip install -r requirements.txt
```

Create a `.env` file inside the `backend` directory and configure the backend environment variables.

Start the FastAPI server:

```bash
uvicorn main:app --reload
```

The backend will run at:

`http://127.0.0.1:8000`

FastAPI API documentation:

`http://127.0.0.1:8000/docs`

### Step 3: Frontend Setup

Open another terminal and navigate to the frontend directory from the project root:

```bash
cd frontend
```

Install the frontend dependencies:

```bash
npm install
```

Create a `.env.local` file inside the `frontend` directory and configure the frontend environment variables.

Start the Next.js development server:

```bash
npm run dev
```

Open the application in your browser:

`http://localhost:3000`

## 4. Environment Variables

DEVIL uses environment variables to configure AI providers, database connectivity, authentication, backend communication and the RAG ingestion pipeline.

Create the environment files using the provided `.env.example` configuration and replace the placeholder values with your actual credentials.

### 4.1 Backend Environment Variables

Create a `.env` file inside the `backend` directory.

#### LLM Providers

- `LLM_PRIMARY_PROVIDER`: Specifies the primary LLM provider.
- `GEMINI_API_KEY`: API key used to access Google Gemini.
- `GEMINI_MODEL`: Specifies the Gemini model used for AI evaluation.
- `GROQ_API_KEY`: API key used to access Groq.
- `GROQ_MODEL`: Specifies the Groq model used by the fallback provider.

#### Gemini Cloud Embeddings

- `GEMINI_EMBEDDING_MODEL`: Specifies the embedding model used to generate text vectors.
- `GEMINI_EMBEDDING_DIMENSIONS`: Defines the dimensionality of the generated embedding vectors.

#### Supabase – Database Configuration

- `SUPABASE_URL`: URL of the Supabase project.
- `SUPABASE_SERVICE_ROLE_KEY`: Secret backend key used for privileged Supabase operations.
- `SUPABASE_JWT_SECRET`: Optional secret for legacy HS256 JWT verification.
- `SUPABASE_JWT_AUDIENCE`: Defines the expected JWT audience.
- `SUPABASE_STRUCTURED_TABLE`: Name of the table storing structured records.
- `SUPABASE_CHUNKS_TABLE`: Name of the table storing document chunks and embeddings.
- `SUPABASE_RUNS_TABLE`: Name of the table tracking ingestion runs.

#### Ingestion Pipeline Configuration

- `INGESTION_DATASET_DIR`: Optional directory containing input datasets.
- `INGESTION_CHUNK_SIZE`: Controls the size of document chunks.
- `INGESTION_CHUNK_OVERLAP`: Defines the overlap between consecutive document chunks.
- `INGESTION_EMBEDDING_BATCH_SIZE`: Number of items processed in each embedding batch.
- `INGESTION_UPLOAD_BATCH_SIZE`: Number of records uploaded in each database batch.
- `INGESTION_MAX_RETRIES`: Maximum number of retry attempts for failed ingestion operations.
- `INGESTION_RETRY_BASE_DELAY`: Base delay used between retry attempts.
- `INGESTION_LOG_LEVEL`: Controls the logging level of the ingestion pipeline.

### 4.2 Frontend Environment Variables

Create a `.env.local` file inside the `frontend` directory.

#### Backend API Configuration

- `NEXT_PUBLIC_API_URL`: URL used by the frontend to communicate with the FastAPI backend.

For local development:

```env
NEXT_PUBLIC_API_URL=http://127.0.0.1:8000
```

#### Supabase Authentication Configuration

- `NEXT_PUBLIC_SUPABASE_URL`: Supabase project URL used by the frontend.
- `NEXT_PUBLIC_SUPABASE_ANON_KEY`: Public Supabase key used for frontend authentication and permitted client-side operations.

### Environment Variable Security

- Never commit actual API keys, passwords or database credentials to GitHub.
- Keep `SUPABASE_SERVICE_ROLE_KEY` exclusively in the backend environment.
- Never expose the service role key through frontend `NEXT_PUBLIC_` variables.
- Use placeholder values in `.env.example` files.
- Configure production environment variables separately in the deployment platforms.

---

**Project:** DEVIL – Devil's Advocate Panel

**GitHub Repository:** https://github.com/jayasri-karunanithi-32/Devil-s-Advocate-Panel