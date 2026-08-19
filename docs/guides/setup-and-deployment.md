# Setup & Deployment Guide — GradeLens v2.0

This guide covers local development setup, Supabase configuration, and free-tier production deployment for GradeLens v2.0.

---

## 💻 Local Development Setup

### Prerequisites
- Python 3.11+
- Node.js 18+ & npm
- Git

### 1. Clone Repository
```bash
git clone https://github.com/susl-foc/gradelens.git
cd gradelens
```

### 2. Backend Setup
```bash
cd backend
python -m venv .venv
# Activate virtual environment (Windows PowerShell)
.venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
# Configure database URL and Supabase keys in .env
uvicorn main:app --reload --port 8000
```

### 3. Frontend Setup
```bash
cd frontend
npm install
cp .env.local.example .env.local
# Configure NEXT_PUBLIC_SUPABASE_URL and SUPABASE_SERVICE_ROLE_KEY
npm run dev
```
Open [http://localhost:3000](http://localhost:3000) in your browser.

---

## ☁️ Free-Tier Production Deployment Architecture

- **Frontend**: Deployed on **Vercel** with automatic GitHub deployments and Edge SSR.
- **Backend API**: Deployed on **Render** or **Railway** running FastAPI via Uvicorn.
- **Database & Auth**: Hosted on **Supabase** (PostgreSQL + `pgvector` + Auth + RLS + Private Storage).
- **OCR Worker**: Optional serverless container worker on **HuggingFace Spaces** running OpenCV & VLM parsing tasks.

---
*GradeLens v2.0 — Setup & Deployment Guide*
