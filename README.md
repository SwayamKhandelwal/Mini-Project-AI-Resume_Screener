# AI-Based Resume Screening & Job Matching System

A full-stack recruiter platform that ingests PDF resumes, extracts technical skills with strict word-boundary matching, generates dense semantic embeddings using local **Sentence Transformers (`all-MiniLM-L6-v2`)** and **ChromaDB**, and ranks candidates with transparent, explainable score breakdowns.

---

## System Architecture

```mermaid
flowchart TB
    subgraph Frontend ["Frontend (React + TypeScript + Vite)"]
        UI["Jobs Dashboard | Multi-PDF Upload | Candidate Rankings | Detail Review Modal"]
        APIClient["Centralized Axios Client (VITE_API_BASE_URL)"]
    end

    subgraph Backend ["Backend (FastAPI + SQLAlchemy)"]
        Router["REST API (/api/jobs, /api/applications, /api/health, /api/reindex)"]
        Parser["Resume Parser (PyMuPDF + Validation)"]
        Skills["Skill Extractor (Taxonomy + Word Boundaries)"]
        Matcher["Hybrid Scoring Engine (60% Skills + 40% Semantic)"]
        Embedder["Vector Service (all-MiniLM-L6-v2)"]
    end

    subgraph Storage ["Persistence Layer"]
        DB[("PostgreSQL / Local SQLite")]
        Chroma[("ChromaDB Persistent Store")]
        Files[("Private Local / Disk PDF Storage")]
    end

    UI --> APIClient --> Router
    Router --> Parser --> Files
    Router --> Skills --> DB
    Router --> Matcher --> DB
    Matcher --> Embedder --> Chroma
```

---

## Key Features

- **Job Management API & Dashboard**: Create, view, search, update, and delete job postings with structured required skills.
- **Multi-PDF Resume Ingestion**: Drag-and-drop multi-file upload with extension, magic-byte (`%PDF-`), file-size, duplicate-application, and empty/scanned-PDF validation.
- **Technical Skill Extraction**: Case-insensitive regex word-boundary matching with alias normalization (e.g., prevents matching `Java` inside `JavaScript`).
- **Local AI Semantic Matching**: Generates 384-dimensional embeddings locally via `sentence-transformers/all-MiniLM-L6-v2` (no paid LLM API keys required) and stores them persistently in ChromaDB.
- **Explainable Hybrid Scoring**: Combines Skill Match % (`60%` default) and Semantic Similarity % (`40%` default) with matched vs. missing skill breakdowns.
- **Recruiter Review Workflow**: Paginated & filterable candidate leaderboard (`min_score`, `status`) and candidate detail modal with `UNDER_REVIEW`, `SHORTLISTED`, and `REJECTED` controls that are preserved across score recalculations.

---

## Project Structure

```text
ai-resume-screener/
├── backend/
│   ├── app/
│   │   ├── api/endpoints/     # jobs.py, matching.py, applications.py
│   │   ├── core/config.py     # Env config, CORS, DB URL normalization, storage paths
│   │   ├── db/                # SQLAlchemy session + ChromaDB client
│   │   ├── models/            # Job, Candidate, CandidateSkill, Application
│   │   ├── schemas/           # Pydantic request/response schemas
│   │   ├── services/          # resume_service, skill_extractor, vector_service, matching_service
│   │   └── main.py            # FastAPI entrypoint, logging, CORS, /api/health
│   ├── data/                  # skills_taxonomy.json, local SQLite & ChromaDB (gitignored)
│   ├── tests/                 # 53 automated pytest tests (unit, API, E2E)
│   ├── Dockerfile             # Production container image (CPU PyTorch + baked MiniLM model)
│   ├── requirements.txt       # Python dependencies
│   └── .env.example           # Backend environment variable template
├── frontend/
│   ├── src/
│   │   ├── api/client.ts      # Axios client with VITE_API_BASE_URL support
│   │   ├── components/        # Navigation, CreateJobModal, CandidateDetailModal, ScoreBadge
│   │   ├── pages/             # JobsPage, UploadPage, RankingsPage
│   │   └── types/             # TypeScript API contracts
│   ├── vercel.json            # SPA routing config for Vercel
│   └── .env.example           # Frontend environment variable template
├── DEPLOYMENT_GUIDE.md        # Step-by-step manual deployment guide (Vercel + Render + Neon)
└── .gitignore                 # Excludes .env, uploads/, local DBs, venv, node_modules
```

---

## Local Development Setup

### 1. Backend (FastAPI)

```powershell
cd backend
python -m venv venv
.\venv\Scripts\activate
pip install -r requirements.txt
copy .env.example .env
uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```

- API Base URL: `http://127.0.0.1:8000`
- Swagger UI: `http://127.0.0.1:8000/docs`
- Health Check: `http://127.0.0.1:8000/api/health`

### 2. Frontend (React + Vite)

```powershell
cd frontend
npm install
npm run dev
```

- Recruiter Dashboard: `http://127.0.0.1:5173` (automatically proxies `/api` to `http://127.0.0.1:8000`)

---

## Running Tests

### Backend Test Suite
```powershell
cd backend
.\venv\Scripts\pytest -v
```

### Frontend Type-Check & Production Build
```powershell
cd frontend
npm run build
```

---

## Production Deployment

See **[DEPLOYMENT_GUIDE.md](./DEPLOYMENT_GUIDE.md)** for complete manual deployment instructions for the **\$0/month Free Stack** (**Vercel** + **Hugging Face Spaces Docker (16 GB RAM)** + **Neon PostgreSQL**), plus optional Render paid upgrade steps.
