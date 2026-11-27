# Manual Production Deployment Guide (\$0/Month Free Stack)

This guide walks you step by step through manually deploying the **AI-Based Resume Screening & Job Matching System** for **\$0/month** using:
- **Frontend:** Vercel (Free Hobby Tier)
- **Backend:** Hugging Face Spaces — Docker SDK (Free CPU Basic: **16 GB RAM, 2 vCPU**)
- **Relational Database:** Neon PostgreSQL (Free Tier)

*(Render paid tier with Persistent Disk is also documented as an optional upgrade at the end.)*

---

## Architecture Overview

```mermaid
flowchart LR
    User["Recruiter Browser"] --> Vercel["Frontend: Vercel (React + Vite) - Free"]
    Vercel -->|"HTTPS REST API (/api/*)"| HF["Backend: Hugging Face Spaces (Docker, 16GB RAM) - Free"]
    HF -->|"SQLAlchemy + psycopg2 (SSL)"| Neon["Database: Neon PostgreSQL - Free"]
    HF -->|"Local ChromaDB (Auto-rebuilt from Neon on cold start)"| Chroma["ChromaDB Vector Store"]
    HF -->|"Local CPU Inference"| Model["all-MiniLM-L6-v2 (Baked in Docker Image)"]
```

---

## A. Accounts, Prerequisites & Free-Tier Tradeoffs

### Required Free Accounts
1. **GitHub** (`github.com`) — hosts your source repository.
2. **Neon** (`neon.tech`) — managed PostgreSQL database (Free tier: 0.5 GB storage).
3. **Hugging Face** (`huggingface.co`) — hosts the FastAPI + PyTorch + ChromaDB Docker backend (Free tier: 16 GB RAM, 2 vCPU).
4. **Vercel** (`vercel.com`) — hosts the React + Vite frontend (Free Hobby tier).

### Local Tools Needed
- **Git** (`git --version`)
- **Node.js 18+** & **Python 3.10+** (only needed for local development/testing)

### Important Free-Tier Behavior to Know
- **Sleep on Inactivity:** Free Hugging Face Spaces sleep after ~48 hours of no traffic and take ~20–40 seconds to wake up on the first request.
- **Persistence Across Restarts:**
  - **100% Persistent (Neon PostgreSQL):** All jobs, candidates, extracted resume text, extracted technical skills, application scores, and recruiter review statuses (`SHORTLISTED`, `REJECTED`, `UNDER_REVIEW`) are permanently stored in Neon PostgreSQL.
  - **Auto-Restored Vectors (ChromaDB):** On free Hugging Face Spaces, the container disk is ephemeral. When `ENVIRONMENT=production`, `backend/app/main.py` automatically checks ChromaDB on startup and **rebuilds all embeddings from Neon's stored `extracted_text`** if ChromaDB is empty. You can also trigger this anytime via `POST /api/reindex`.
  - **Raw PDF Files:** Raw uploaded PDF binaries in `/app/uploads` are ephemeral on the free tier and do not survive a Space rebuild/sleep (parsed resume text remains permanently stored in Neon PostgreSQL). To keep raw PDFs permanently, upgrade to HF Persistent Storage or Render Persistent Disk, or add Cloudflare R2 / AWS S3 object storage.

---

## B. GitHub Preparation

1. **Verify sensitive files are ignored** — Confirm `.gitignore` in `C:\Users\hp\Desktop\ai-resume-screener\.gitignore` excludes `.env`, `backend/.env`, `backend/uploads/`, `backend/data/local_screener.db`, `backend/data/chroma_db/`, `backend/data/models/`, `backend/venv/`, and `frontend/node_modules/`.
2. Initialize Git and check `git status`:
   ```powershell
   cd C:\Users\hp\Desktop\ai-resume-screener
   git init
   git status
   ```
   Confirm `backend/.env` and any `.pdf` files are **not** listed.
3. Create a new GitHub repository (e.g., `ai-resume-screener`) and push:
   ```powershell
   git add .
   git commit -m "Prepare AI Resume Screening System for free production deployment"
   git branch -M main
   git remote add origin https://github.com/<your-username>/<your-repo-name>.git
   git push -u origin main
   ```

---

## C. Database Deployment (Neon PostgreSQL — Free)

1. Log in to **Neon** (`https://console.neon.tech`) and click **New Project**.
2. Name it `ai-resume-screener`, choose PostgreSQL `16`, and click **Create Project**.
3. Open **Connection Details** and copy the **Connection string**:
   ```text
   postgresql://<user>:<password>@<ep-xxxx>.aws.neon.tech/neondb?sslmode=require
   ```
   *(The backend automatically converts `postgresql://` to `postgresql+psycopg2://`.)*
4. **Tables & Schema:** On startup, FastAPI automatically creates `jobs`, `candidates`, `candidate_skills`, and `applications` (with foreign keys and uniqueness constraints) in Neon.

---

## D. Backend Deployment (Hugging Face Spaces — Free Docker, 16 GB RAM)

1. Log in to **Hugging Face** (`https://huggingface.co`) and click **+ New** &rarr; **Space**.
2. Configure the Space:
   - **Space name:** e.g., `ai-resume-screener-api`
   - **License:** MIT (or your choice)
   - **Select the Space SDK:** **Docker** &rarr; choose **Blank** template
   - **Space hardware:** **CPU basic · 2 vCPU · 16 GB · FREE**
   - **Visibility:** **Public** *(Public is required so Vercel's browser requests can call your API without an HF auth token. Your DB credentials stay private in Space Secrets!)*
3. Click **Create Space**.
4. **Add Environment Variables & Secrets** in your Space's **Settings** tab:
   - Under **Variables and secrets** &rarr; **New secret**:
     - `DATABASE_URL` = *(paste your Neon PostgreSQL connection string)*
   - Under **Variables and secrets** &rarr; **New variable**:
     - `ENVIRONMENT` = `production`
     - `CORS_ORIGINS` = `http://localhost:5173` *(you will update this to your Vercel URL in Section F)*
     - `MAX_FILE_SIZE_MB` = `10`
     - `DEFAULT_WEIGHT_SKILLS` = `0.60`
     - `DEFAULT_WEIGHT_SEMANTIC` = `0.40`
5. **Push the `backend/` folder to your Hugging Face Space:**
   - First create a Hugging Face Access Token with **Write** permission at `https://huggingface.co/settings/tokens`.
   - Clone your new Space locally into a separate folder and copy the backend files into it:
     ```powershell
     cd C:\Users\hp\Desktop
     git clone https://huggingface.co/spaces/<your-hf-username>/<your-space-name> hf-backend-deploy
     cd hf-backend-deploy
     ```
   - Copy ONLY the production backend files from `ai-resume-screener\backend` into `hf-backend-deploy`:
     ```powershell
     Copy-Item -Path ..\ai-resume-screener\backend\Dockerfile -Destination .
     Copy-Item -Path ..\ai-resume-screener\backend\requirements.txt -Destination .
     Copy-Item -Path ..\ai-resume-screener\backend\app -Destination .\app -Recurse -Force
     New-Item -ItemType Directory -Path .\data -Force | Out-Null
     Copy-Item -Path ..\ai-resume-screener\backend\data\skills_taxonomy.json -Destination .\data\skills_taxonomy.json
     ```
   - Confirm `hf-backend-deploy\README.md` has `app_port: 7860` in its YAML frontmatter at the top:
     ```yaml
     ---
     title: AI Resume Screener API
     sdk: docker
     app_port: 7860
     ---
     ```
   - Commit and push to Hugging Face (use your HF username and your Write Access Token as the password when prompted):
     ```powershell
     git add .
     git commit -m "Deploy FastAPI AI Resume Screener backend"
     git push
     ```
6. Wait ~5–8 minutes while Hugging Face builds the Docker image (installing CPU PyTorch + baking `all-MiniLM-L6-v2`).
7. Once the Space status turns **Running**, your public backend URL is:
   ```text
   https://<your-hf-username>-<your-space-name>.hf.space
   ```
   Test both endpoints in your browser:
   - Health check: `https://<your-hf-username>-<your-space-name>.hf.space/api/health`
     - Expect `"status": "healthy"` and `"dialect": "postgresql"`.
   - Swagger UI: `https://<your-hf-username>-<your-space-name>.hf.space/docs`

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
   - **Value:** `https://<your-hf-username>-<your-space-name>.hf.space` *(no trailing slash)*
5. Click **Deploy**.
6. Copy your public Vercel URL (e.g., `https://<your-vercel-app>.vercel.app`).

---

## F. Final Wiring (CORS)

1. Open your **Hugging Face Space** &rarr; **Settings** &rarr; **Variables and secrets**.
2. Edit `CORS_ORIGINS` and set it to your exact Vercel URL (no trailing slash):
   ```text
   https://<your-vercel-app>.vercel.app
   ```
3. Save — Hugging Face will automatically restart the Space with the updated CORS allowlist.

---

## G. Post-Deployment Verification Checklist

Test your live public URL (`https://<your-vercel-app>.vercel.app`) in a browser:

- [ ] **Health & CORS:** Top-right status shows **Online / Healthy** (green dot), and Browser DevTools &rarr; Network shows `GET /api/health` returning `200 OK` with `"dialect": "postgresql"` and no CORS errors.
- [ ] **Create Job:** Create a *Senior Java Developer* job with required skills (`Java`, `Spring Boot`, `PostgreSQL`, `Docker`, `REST API`).
- [ ] **Upload PDFs:** Upload 3 synthetic PDF resumes with different skill sets and verify per-file success messages.
- [ ] **Invalid Inputs:** Upload a `.txt` file or blank PDF and confirm clean per-file error rejection.
- [ ] **Rankings & Scores:** Open **Candidate Rankings** and confirm automatic scoring & descending rank order.
- [ ] **Candidate Details:** Open a candidate's detail modal and inspect score breakdown, matched/missing skills, parsed resume text, and sanitized `resume_path` (filename only).
- [ ] **Recruiter Review:** Click **Shortlist**, refresh the page, and confirm `SHORTLISTED` persists.
- [ ] **Restart Persistence:** In Hugging Face Space &rarr; **Settings** &rarr; **Factory reboot** (or **Restart this Space**), wait for it to boot, reload your Vercel app, and verify all jobs, candidates, scores, `SHORTLISTED` status, and semantic matching (`POST /api/jobs/{id}/match`) still work cleanly.
- [ ] **Security:** Confirm `https://<your-hf-username>-<your-space-name>.hf.space/uploads/test.pdf` returns `404 Not Found`.

---

## Optional Paid Upgrade: Render + Persistent Disk

If you later need **zero cold-start sleep** and **permanent raw PDF file storage on disk**, you can deploy the exact same `backend/Dockerfile` on **Render**:
- **Root Directory:** `backend`, **Runtime:** `Docker`, **Health Check Path:** `/api/health`
- **Instance:** Standard (2 GB RAM, \$25/mo) + Persistent Disk mounted at `/var/data` (\$0.25/GB/mo)
- Set `UPLOAD_DIR=/var/data/uploads` and `CHROMA_PERSIST_DIRECTORY=/var/data/chroma_db`
