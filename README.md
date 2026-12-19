# [APP_NAME] — Personal Legal RAG Assistant (IPC Section Finder)

An end-to-end full-stack Retrieval-Augmented Generation (RAG) system for predicting and listing relevant Indian Penal Code (IPC) sections based on user-supplied crime incident descriptions or FIR logs. 

Designed with a high-performance FastAPI server and Next.js 14 App Router, using Pinecone hybrid (dense + sparse) retrieval, Cohere Reranking, Groq LLM orchestration, and MongoDB state persistence.

---

## ────────────────────────────────────
## SYSTEM ARCHITECTURE
## ────────────────────────────────────

- **Embedding & Dense Search**: OpenAI `text-embedding-3-small` (1536 dimension)
- **Sparse Search**: Pinecone's native hybrid vector search using a localized `BM25Encoder` trained on the dataset corpus.
- **Reranker**: Cohere Rerank API (`rerank-v3.5`)
- **Orchestration**: LangGraph state machine running sequential nodes:
  `guardrail_node` ➔ `rewrite_node` ➔ `retrieve_node` ➔ `rerank_node` ➔ `generate_node` ➔ `persist_node`
- **LLM Final Answer**: Groq API (`llama-3.3-70b-versatile`)
- **LLM Query Rewrite**: Groq API (`llama-3.1-8b-instant`)
- **State Checkpointer**: MongoDB-backed LangGraph saver (essential for stateless Vercel Serverless Functions)
- **Authentication**: Passwordless Email OTP with Nodemailer (Gmail SMTP); FastAPI verify endpoint issues custom `httpOnly` secure cookies holding signing JWTs.

---

## ────────────────────────────────────
## ENVIRONMENT CONFIGURATION
## ────────────────────────────────────

Create a root `.env` file from `.env.example`:

```env
# MongoDB Configuration
MONGODB_URI=mongodb://localhost:27017/ipc_finder

# Pinecone Hybrid Vector Database
PINECONE_API_KEY=your_pinecone_api_key
PINECONE_INDEX=ipc-sections

# Groq API Configuration
GROQ_API_KEY=your_groq_api_key
GROQ_REWRITE_MODEL=llama-3.1-8b-instant
GROQ_GENERATE_MODEL=llama-3.3-70b-versatile

# OpenAI API Configuration (Embeddings)
OPENAI_API_KEY=your_openai_api_key

# Cohere API Configuration (Reranking)
COHERE_API_KEY=your_cohere_api_key

# JWT Authorization (use a unique random value of at least 32 characters)
JWT_SECRET=replace_with_a_random_secret_at_least_32_characters_long

# Resend API Configuration (Backend OTP Mailer)
RESEND_API_KEY=your_resend_api_key
RESEND_FROM_EMAIL=onboarding@resend.dev

# Retrieval Tuning Options
SIMILARITY_THRESHOLD=0.575
RERANK_THRESHOLD=0.4
SPLIT_THRESHOLD_TOKENS=850
ANSWER_CACHE_TTL_SECONDS=900
```

---

## ────────────────────────────────────
## LOCAL SETUP & EXECUTION
## ────────────────────────────────────

The backend and ingestion scripts load the root `.env`. The Next.js app loads its
own `frontend/.env.local`; do not put frontend variables in the root `.env`.
The `.env.example` files contain placeholders only. Set real API credentials
before using hosted services.

### 1. Install dependencies

From the workspace root, create a Python virtual environment and install the
backend requirements:

```powershell
py -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install -r backend\requirements.txt
```

Install the frontend dependencies:

```powershell
Set-Location frontend
npm ci
Copy-Item .env.example .env.local
Set-Location ..
Copy-Item .env.example .env
```

Edit the two local env files and add credentials for the services you use.
MongoDB must be reachable for authentication and persistence; retrieval also
requires Pinecone, OpenAI, Cohere, and Groq credentials. Email OTP delivery
requires Resend credentials.

### 2. Launch FastAPI Backend

From the workspace root, run the server locally using Uvicorn:

```powershell
python -m uvicorn backend.main:app --host 127.0.0.1 --port 8000 --reload
```

- API Docs will be available at: `http://localhost:8000/docs`

### 3. Ingest Data (MongoDB & Pinecone)

The bundled CSV is `data/FIR_DATASET.csv`. Make sure the services and the
required credentials are configured before running ingestion:

```powershell
python scripts\load_to_mongo.py data\FIR_DATASET.csv
python scripts\embed_to_pinecone.py
```

### 4. Launch Next.js Frontend

From the `frontend` folder, run:

```powershell
npm run dev
```

Open `http://localhost:3000` in the browser.

---

## ────────────────────────────────────
## RUNNING EVALUATIONS
## ────────────────────────────────────

We provide CLI evaluation scripts to test retrieval recall and end-to-end generations:

```bash
# 1. Run Retrieval Recall@5 Evaluation on a hand-labeled query set
python eval/retrieval_eval.py

# 2. Run E2E Graph Integration Test (tests intent classifications and fallbacks)
python eval/e2e_eval.py
```

---

## ────────────────────────────────────
## VERCEL DEPLOYMENT
## ────────────────────────────────────

Both the backend and frontend are optimized for Vercel deployment:

### Backend Layer (FastAPI serverless)
Create a `vercel.json` in the workspace root:

```json
{
  "rewrites": [
    {
      "source": "/api/(.*)",
      "destination": "/api/main.py"
    }
  ]
}
```
Rename `backend` folder structure as necessary or configure the entrypoint using Vercel's standard Python serverless routing schema.

### Frontend Layer (Next.js)
Simply connect the repository to Vercel. Vercel automatically detects Next.js configurations, builds the pages, and deploys it on the global edge network. Make sure to define `NEXT_PUBLIC_API_URL` pointing to your deployed FastAPI backend server URL.
