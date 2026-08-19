# GradeLens v2.0 — Sabaragamuwa University Faculty of Computing (SUSL FOC)

GradeLens is the central academic result registry, GPA ledger, and cohort ranking hub for the **Sabaragamuwa University of Sri Lanka (SUSL)** Faculty of Computing, specifically built for the **BScHons in Information Systems** and **BScHons in Computing & Information Systems** degree programs in accordance with the official **SUSL FOC Student Handbook (FOC-SHB-2022-2023)**.

---

## 🏛️ Executive Overview

GradeLens v2.0 solves the challenges of fragmented academic records, manual GPA calculations, opaque rankings, and error-prone result sheets in university departments. By combining a robust **FastAPI + SQLAlchemy** backend with a high-performance **Next.js 16 (App Router)** frontend, GradeLens provides:
- **Instant GPA & FGPA Computation**: Automatic calculation of Semester GPA (SGPA), Cumulative GPA (CGPA), and Weighted Final GPA (FGPA) applying year weights ($0.2, 0.2, 0.3, 0.3$) and repeat grade capping rules (max $C$ / $2.00$ on $\ge 2$nd attempts).
- **Hybrid OCR & Verification Workbench**: Automated ingestion of complex PDF result sheets from `Results/*.pdf`, utilizing OpenCV deskewing/binarization and VLM parsing with human-in-the-loop admin staging (`ocr_batches`).
- **Archival Academic Ledger UI**: An unsloped UI design system styled around "measured, archival, exact" parchment aesthetics (`#F7F4EE`) and charcoal dark themes (`#161513`) with SUSL Crimson accents (`#8C1D2C`).
- **Privacy-First Leaderboards**: Cohort rankings exposing only anonymized index numbers, degree program codes, batch years, CGPA, weighted FGPA, and total credits—protecting personal student PII.

---

## 🏗️ Architecture Highlights

```mermaid
flowchart TD
    Client["Next.js 16 (App Router) / Client App"] -->|HTTPS / Supabase SSR Cookie| Gateway["FastAPI v2 API Gateway"]
    Gateway -->|JWT / RBAC / RLS| Auth["Supabase Auth / JWKS / HS256"]
    Gateway -->|SQLAlchemy 2.0 / Alembic| DB[(Supabase PostgreSQL + pgvector)]
    Gateway -->|OpenCV + Google GenAI VLM| OCR["OCR Pipeline & Verification Workbench"]
    OCR -->|Staged Rows| Staging[(OCR Batches & Staged Rows)]
    DB -->|Vector RAG| Handbook["SUSL FOC Handbook Knowledge Base (FOC-SHB-2022-2023)"]
```

- **Backend**: Python FastAPI, SQLAlchemy 2.0, Alembic, Pydantic v2, PyJWT, `google-genai`, OpenCV, `pypdfium2`.
- **Frontend**: Next.js 16 (App Router), React 19, TypeScript, Tailwind CSS v4, `@supabase/ssr`, Recharts, Lucide icons.
- **Database**: SQLite for local offline development (`gradelens_v2.db`), Supabase PostgreSQL + `pgvector` + Row Level Security (RLS) in production.

---

## 🎓 SUSL Curriculum & FGPA Summary

- **Total Credits**: 139 Credits across 8 Semesters for BScHons in Information Systems / Computing & Information Systems.
- **Weighted Final GPA (FGPA)**: 
  $$\text{FGPA} = 0.2 \times \text{Year 1} + 0.2 \times \text{Year 2} + 0.3 \times \text{Year 3} + 0.3 \times \text{Year 4}$$
- **Repeat Policy**: Repeat attempts on failed modules are capped at grade $C$ ($2.00$) for $\text{attempt\_number} \ge 2$ (maximum 2 repeats / 3 total attempts).
- **Award of Classes**: First Class ($\ge 3.70$), Second Class Upper Division ($3.30 - 3.69$), Second Class Lower Division ($2.70 - 3.29$), Pass ($2.00 - 2.69$).
- **Non-GPA Modules**: Excluded from GPA calculations (e.g., Communication Skills, Academic Integrity, English courses).

---

## 🚀 Quickstart

### 1. Local Backend Setup
```bash
cd backend
python -m venv .venv
# Activate virtual environment
# Windows PowerShell: .venv\Scripts\Activate.ps1
pip install -r requirements.txt
cp .env.example .env
uvicorn main:app --reload --port 8000
```

### 2. Local Frontend Setup
```bash
cd frontend
npm install
cp .env.local.example .env.local
npm run dev
```

---

## 📂 Documentation Directory

Explore the modular documentation under `docs/`:
- [Documentation Index](docs/README.md)
- **Architecture**:
  - [System Overview](docs/architecture/system-overview.md)
  - [Database Schema & ER Diagram](docs/architecture/database-schema.md)
  - [Academic Rules & Curriculum](docs/architecture/academic-rules.md)
  - [OCR & ML Pipeline](docs/architecture/ocr-ml-pipeline.md)
- **Security & Compliance**:
  - [Security Audit & Threat Model](docs/security/security-audit-and-model.md)
- **Design System**:
  - [Unslop Design System](docs/design/design-system.md)
- **API Reference**:
  - [Complete API Endpoints Table](docs/api/api-reference.md)
- **Guides**:
  - [Setup & Deployment Guide](docs/guides/setup-and-deployment.md)
  - [Admin Handbook](docs/guides/admin-handbook.md)
  - [Student Guide](docs/guides/student-guide.md)
- **Architecture Decision Records (ADRs)**:
  - [ADR 001: Supabase Auth & RLS](docs/adr/001-supabase-auth-and-rls.md)
  - [ADR 002: Hybrid OCR & Verification Workbench](docs/adr/002-hybrid-ocr-and-verification-workbench.md)
  - [ADR 003: SUSL Weighted FGPA & Curriculum](docs/adr/003-susl-weighted-fgpa-and-curriculum.md)
  - [ADR 004: Archival Academic Ledger UI](docs/adr/004-archival-academic-ledger-ui.md)

---
*GradeLens v2.0 — Sabaragamuwa University of Sri Lanka Faculty of Computing*
