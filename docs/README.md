# GradeLens v2.0 Documentation Index

Welcome to the comprehensive documentation repository for **GradeLens v2.0**, the official academic result registry, GPA ledger, and cohort ranking hub for the Sabaragamuwa University of Sri Lanka (SUSL) Faculty of Computing.

---

## 📑 Documentation Structure

### 1. Architecture & Design
- **[System Overview](architecture/system-overview.md)**: Architectural diagrams, request lifecycle, and multi-perspective evaluation (Student, Admin, Architect, Security, ML/OCR, UI/UX).
- **[Database Schema](architecture/database-schema.md)**: Complete Entity-Relationship diagram, tables (`users`, `students`, `modules`, `results`, `ocr_batches`, `audit_logs`, etc.), 3-way identity resolution, and RLS policies.
- **[Academic Rules & Curriculum](architecture/academic-rules.md)**: Official SUSL FOC-SHB-2022-2023 grading scale, repeat C-capping, weighted FGPA ($0.2/0.2/0.3/0.3$), Award of Classes, and complete 139-credit curriculum table.
- **[OCR & ML Pipeline](architecture/ocr-ml-pipeline.md)**: Handling PDF scan defects, OpenCV preprocessing, VLM extraction, HuggingFace Spaces ocr-worker integration, and Handbook RAG architecture.

### 2. Security & Compliance
- **[Security Audit & Model](security/security-audit-and-model.md)**: Threat modeling, vulnerability mitigations (IDOR, PII leaks, CSV formula injection, magic-byte upload validation), and immutable audit logging.

### 3. Design System
- **[Unslop Design System](design/design-system.md)**: The "Archival Academic Ledger" aesthetic, parchment/charcoal tokens, typography (`Newsreader`, `Instrument Sans`, `IBM Plex Mono`), and Modern Web Guidance primitives.

### 4. API Reference
- **[API Reference](api/api-reference.md)**: Comprehensive specification of `/api/v1/*` endpoints, request/response payloads, authentication scopes, and error handling.

### 5. Operational Guides
- **[Setup & Deployment Guide](guides/setup-and-deployment.md)**: Local development instructions, Supabase setup, and free-tier production deployment (Vercel + Render/Railway + HuggingFace Spaces).
- **[Admin Handbook](guides/admin-handbook.md)**: Guide for faculty administrators managing OCR ingestion, student identity claims, and result publishing.
- **[Student Guide](guides/student-guide.md)**: Guide for students viewing transcripts, checking GPA, simulating What-If scenarios, and accessing advisor context.

### 6. Architecture Decision Records (ADRs)
- **[ADR 001: Supabase Auth & RLS](adr/001-supabase-auth-and-rls.md)**: Choosing Supabase Auth with RLS over custom session stores.
- **[ADR 002: Hybrid OCR & Verification Workbench](adr/002-hybrid-ocr-and-verification-workbench.md)**: Implementing OpenCV + VLM with human-in-the-loop staging (`ocr_batches`).
- **[ADR 003: SUSL Weighted FGPA & Curriculum](adr/003-susl-weighted-fgpa-and-curriculum.md)**: Modeling SUSL FOC 139-credit curriculum and weighted FGPA calculations.
- **[ADR 004: Archival Academic Ledger UI](adr/004-archival-academic-ledger-ui.md)**: Adopting the archival parchment ledger design system to eliminate AI slop.

---
*GradeLens v2.0 — SUSL Faculty of Computing*
