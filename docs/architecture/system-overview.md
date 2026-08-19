# System Overview — GradeLens v2.0

GradeLens v2.0 is architected as a high-integrity, secure academic ledger and analytics platform tailored to the Sabaragamuwa University of Sri Lanka (SUSL) Faculty of Computing.

---

## 🏛️ Architecture Diagram

```mermaid
flowchart TD
    subgraph Client Tier ["Client Tier (Next.js 16 App Router)"]
        Browser["User Browser"]
        SSR["Server Components & Supabase SSR"]
        ClientUI["Archival Academic Ledger UI (Tailwind v4)"]
    end

    subgraph API Gateway ["API Gateway Tier (FastAPI v2)"]
        FastAPI["FastAPI App (uvicorn)"]
        AuthMiddleware["JWT Middleware (Supabase JWKS / HS256)"]
        Router["API Routers (/api/v1/*)"]
    end

    subgraph Service Tier ["Service Tier"]
        GPA["GPA / Weighted FGPA Calculator"]
        OCR["Hybrid OCR Parser (OpenCV + Google GenAI VLM)"]
        RAG["Handbook RAG Service (pgvector)"]
    end

    subgraph Persistence Tier ["Persistence Tier"]
        PG[(Supabase PostgreSQL + RLS)]
        Storage[(Private Supabase Storage / Results/*.pdf)]
    end

    Browser -->|HTTPS / Cookie| SSR
    SSR -->|API Call + Bearer Token| FastAPI
    FastAPI --> AuthMiddleware
    AuthMiddleware --> Router
    Router --> GPA
    Router --> OCR
    Router --> RAG
    GPA --> PG
    OCR --> Storage
    OCR --> PG
    RAG --> PG
```

---

## 🔄 Request Lifecycle & Flow

1. **Initiation**: A user (Student or Admin) interacts with the Next.js 16 frontend. Authentication is handled via Supabase Auth, establishing an HTTP-only secure cookie or Bearer token.
2. **Gateway Ingestion**: Requests arrive at the FastAPI backend. Middleware validates the JWT against Supabase JWKS or HMAC secret, extracting claims (`sub`, `role`, `index_number`).
3. **Authorization & RLS**: Endpoint dependencies enforce Role-Based Access Control (RBAC) (`student`, `admin`, `super_admin`) and Row-Level Security (RLS) constraints to prevent IDOR vulnerabilities.
4. **Business Logic Execution**: Services compute GPAs, parse OCR scans, or query the handbook RAG knowledge base.
5. **Response Rendering**: JSON payloads are returned to the Next.js client, rendered within the Archival Academic Ledger UI.

---

## 👥 Multi-Perspective Evaluation

### 1. Student Perspective
- **Core Needs**: Instant GPA/FGPA tracking, transcript downloads, What-If grade simulation, anonymized cohort rankings.
- **Security Guarantee**: Strict RLS ensures students can only view their own transcript and index number. PII of peers is never exposed on leaderboards.

### 2. Administrator Perspective
- **Core Needs**: Efficient OCR ingestion of PDF result sheets from `Results/*.pdf`, human-in-the-loop staging verification (`ocr_batches`), student identity claim resolution.
- **Security Guarantee**: Admin-only routes requiring administrative role claims and immutable audit logging.

### 3. System Architect Perspective
- **Core Needs**: Clean separation of concerns between Next.js frontend, FastAPI backend, and PostgreSQL database. Modular services for GPA calculation and OCR parsing.
- **Scalability**: Stateless FastAPI workers and Supabase managed PostgreSQL enable effortless scaling across semesters.

### 4. Security & Compliance Perspective
- **Core Needs**: Zero unauthenticated PII exposure, prevention of IDOR and SQL injection, secure handling of PDF uploads via magic-byte validation, CSV export formula injection sanitization.

### 5. ML / OCR Engineer Perspective
- **Core Needs**: Handling 8 distinct PDF scan defects (skew, low contrast, multi-column tables, headers/footers), OpenCV preprocessing pipeline, Google GenAI VLM parsing, and staging workbench.

### 6. UI / UX Designer Perspective
- **Core Needs**: "Measured, archival, exact" aesthetic avoiding AI slop. Warm parchment light themes (`#F7F4EE`), charcoal dark themes (`#161513`), tabular numbers (`IBM Plex Mono`), and SUSL Crimson accents (`#8C1D2C`).

---
*GradeLens v2.0 — Architecture Documentation*
