# Manual Production Deployment Guide (\$0/Month Free Stack — Render + Neon + Vercel)

This guide walks you step by step through manually deploying the **AI-Based Resume Screening & Job Matching System** for **\$0/month (no credit card required)** using:

- **Frontend:** Vercel (Free Hobby Tier)
- **Backend:** Render Web Service (Free Tier — 512 MB RAM via lightweight ONNX Docker image)
- **Relational Database:** Neon PostgreSQL (Free Tier)

---

## Architecture Overview

```mermaid
flowchart LR
    User["Recruiter Browser"] --> Vercel["Frontend: Vercel (React + Vite) - Free"]
    Vercel -->|"HTTPS REST API (/api/*)"| Render["Backend: Render Free Tier (FastAPI + ONNX Docker, 512 MB RAM)"]
    Render -->|"SQLAlchemy + psycopg2 (SSL)"| Neon["Database: Neon PostgreSQL - Free"]
    Render -->|"ChromaDB (Auto-rebuilt from Neon on cold start)"| Chroma["ChromaDB Vector Store"]
    Render -->|"ONNX Runtime (~150 MB RAM, no PyTorch)"| Model["ONNX all-MiniLM-L6-v2 (384-dim, Baked in Image)"]
```

---

## A. Accounts, Prerequisites & Free-Tier Tradeoffs

### Required Free Accounts (No Credit Card Required)
1. **GitHub** (`github.com`) — hosts your source repository.
2. **Neon** (`neon.tech`) — managed serverless PostgreSQL (Free tier: 0.5 GB storage).
3. **Render** (`render.com`) — hosts the FastAPI + ONNX + ChromaDB Docker backend (Free tier: 750 hrs/month, 512 MB RAM).
4. **Vercel** (`vercel.com`) — hosts the React + Vite frontend (Free Hobby tier).

### How It Fits in Render's Free 512 MB RAM
- Instead of installing heavy PyTorch (~800 MB RAM), `backend/Dockerfile` uses `requirements-render.txt` with **`EMBEDDING_BACKEND=onnx`** (ChromaDB's built-in `ONNXMiniLM_L6_V2`).
- It produces the **exact same 384-dimensional `all-MiniLM-L6-v2` embeddings** while using only **~150–200 MB RAM**.

### Important Free-Tier Behavior to Know
- **Cold Start Spin-Down:** Render free web services spin down after **15 minutes of inactivity**. The first request after sleep takes ~30–50 seconds to wake up.
- **Persistence Across Restarts:**
  - **100% Persistent (Neon PostgreSQL):** All jobs, candidates, parsed resume text (`extracted_text`), extracted technical skills, application scores, and recruiter statuses (`SHORTLISTED`, `REJECTED`, `UNDER_REVIEW`) are stored permanently in Neon PostgreSQL.
  - **Auto-Restored Vectors (ChromaDB):** Render's free tier has an ephemeral filesystem. When `ENVIRONMENT=production`, `backend/app/main.py` automatically detects an empty ChromaDB on startup and **rebuilds all embeddings from Neon's stored `extracted_text`**. You can also trigger this anytime via `POST /api/reindex`.
  - **Raw PDF Binaries:** Raw uploaded PDF files in `/app/uploads` do not persist across Render free-tier restarts (parsed text remains in Neon). If you need permanent raw PDF storage later, upgrade to a Render Starter/Standard instance with a Persistent Disk (`/var/data`) or add Cloudflare R2 / AWS S3 object storage.

---

## B. GitHub Preparation

1. Confirm `.gitignore` in `C:\Users\hp\Desktop\ai-resume-screener\.gitignore` excludes `.env`, `backend/.env`, `backend/uploads/`, `backend/data/local_screener.db`, `backend/data/chroma_db/`, `backend/data/models/`, `backend/venv/`, and `frontend/node_modules/`.
2. Initialize Git and verify no secrets or PDFs are tracked:
   ```powershell
   cd C:\Users\hp\Desktop\ai-resume-screener
   git init
   git status
   ```
   Verify `backend/.env` and `backend/uploads/*.pdf` do **NOT** appear in `git status`.
3. Create a new repository on GitHub (e.g., `ai-resume-screener`), then commit and push:
   ```powershell
   git add .
   git commit -m "Prepare AI Resume Screening System for Render Free deployment"
   git branch -M main
   git remote add origin https://github.com/<your-username>/<your-repo-name>.git
   git push -u origin main
   ```

---

## C. Database Deployment (Neon PostgreSQL — Free)

1. Log in to **Neon** (`https://console.neon.tech`) and click **New Project**.
2. Name it `ai-resume-screener`, choose PostgreSQL `16`, select a region close to your Render region (e.g. US East), and click **Create Project**.
3. Open **Connection Details** and copy the **Connection string**:
   ```text
   postgresql://<user>:<password>@<ep-xxxx>.aws.neon.tech/neondb?sslmode=require
   ```
   *(The backend automatically normalizes `postgresql://` to `postgresql+psycopg2://`.)*
4. **Schema Setup:** FastAPI automatically creates the `jobs`, `candidates`, `candidate_skills`, and `applications` tables (including foreign keys and unique constraints) on first startup.

---

## D. Backend Deployment (Render Free Tier via Docker)

1. Log in to **Render** (`https://dashboard.render.com`) and click **New +** &rarr; **Web Service**.
2. Connect your GitHub account and select your `ai-resume-screener` repository.
3. Configure the service:
   - **Name:** e.g., `ai-resume-screener-api`
   - **Region:** Same region as your Neon PostgreSQL database
   - **Branch:** `main`
   - **Root Directory:** `backend`
   - **Runtime:** **Docker** *(Render automatically uses `backend/Dockerfile`)*
   - **Instance Type:** **Free (\$0/month)**
   - **Health Check Path:** `/api/health`
4. Under **Environment Variables**, add:

| Key | Value |
| :--- | :--- |
| `ENVIRONMENT` | `production` |
| `EMBEDDING_BACKEND` | `onnx` |
| `DATABASE_URL` | Your Neon PostgreSQL connection string (`postgresql://...?sslmode=require`) |
| `CORS_ORIGINS` | `http://localhost:5173` *(update to your Vercel URL in Section F)* |
| `MAX_FILE_SIZE_MB` | `10` |
| `DEFAULT_WEIGHT_SKILLS` | `0.60` |
| `DEFAULT_WEIGHT_SEMANTIC` | `0.40` |

5. Click **Create Web Service**.
   - The Docker build takes ~2–4 minutes (lightweight ONNX Runtime — no PyTorch!).
6. Once deployed, copy your Render URL (e.g., `https://<your-render-service>.onrender.com`) and verify in your browser:
   - Health check: `https://<your-render-service>.onrender.com/api/health`
     - Expect `"status": "healthy"` and `"database": {"status": "connected", "dialect": "postgresql", ...}`.
   - Swagger UI: `https://<your-render-service>.onrender.com/docs`.

---

## E. Frontend Deployment (Vercel — Free)

1. Log in to **Vercel** (`https://vercel.com`) and click **Add New...** &rarr; **Project**.
2. Import your `ai-resume-screener` GitHub repository.
3. Configure build settings:
   - **Framework Preset:** `Vite`
   - **Root Directory:** click **Edit** &rarr; select `frontend`
   - **Build Command:** `npm run build`
   - **Output Directory:** `dist`
4. Under **Environment Variables**, add:
   - **Key:** `VITE_API_BASE_URL`
   - **Value:** `https://<your-render-service>.onrender.com` *(no trailing slash)*
5. Click **Deploy**.
6. Copy your public Vercel URL (e.g., `https://<your-vercel-app>.vercel.app`).

---

## F. Final Wiring (CORS)

1. Go back to **Render** &rarr; your backend service &rarr; **Environment**.
2. Update `CORS_ORIGINS` to your exact Vercel URL (no trailing slash):
   ```text
   https://<your-vercel-app>.vercel.app
   ```
3. Click **Save Changes** — Render will redeploy with the new CORS allowlist.

---

## G. Post-Deployment Verification Checklist

Open your public Vercel URL (`https://<your-vercel-app>.vercel.app`) in a browser and check:

- [ ] **Health & CORS:** Top-right status shows **Online / Healthy** (green dot), and Browser DevTools &rarr; Network shows `GET /api/health` returning `200 OK` with `"dialect": "postgresql"` and zero CORS errors.
- [ ] **Create Job:** Create a *Senior Java Developer* role with skills `Java`, `Spring Boot`, `PostgreSQL`, `Docker`, `REST API`.
- [ ] **Upload Multiple PDFs:** Upload 3 synthetic PDF resumes with different skill sets and verify per-file success cards.
- [ ] **Invalid Inputs:** Upload a `.txt` file or blank PDF and confirm clean rejection without crashing the batch.
- [ ] **Candidate Rankings:** Open **Candidate Rankings** and verify automatic scoring and descending rank order.
- [ ] **Candidate Details:** Open the top candidate's detail modal and verify score breakdown, matched/missing skills, parsed resume text, and sanitized `resume_path` (filename only).
- [ ] **Recruiter Review:** Click **Shortlist**, refresh the page, and confirm `SHORTLISTED` persists.
- [ ] **Restart Persistence:** On Render, click **Manual Deploy** &rarr; **Restart**, wait for it to boot, reload your Vercel app, and verify jobs, candidates, scores, `SHORTLISTED` status, and `POST /api/jobs/{id}/match` all work cleanly (ChromaDB vectors auto-rebuild from Neon!).
- [ ] **Security:** Open `https://<your-render-service>.onrender.com/uploads/test.pdf` and confirm `404 Not Found`.

---

## Optional Paid Upgrade (Zero Cold Starts + Persistent Raw PDFs)

If you later want zero spin-down delay and permanent raw PDF file storage on disk, upgrade the Render service to **Starter (\$7/mo)** or **Standard (\$25/mo)**, attach a **Render Persistent Disk** mounted at `/var/data` (\$0.25/GB/mo), and add:
- `UPLOAD_DIR=/var/data/uploads`
- `CHROMA_PERSIST_DIRECTORY=/var/data/chroma_db`
