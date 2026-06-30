# GradeLens — Agent & Engineering Rules

GradeLens is the central academic result registry, GPA ledger, and cohort ranking hub for Sabaragamuwa University of Sri Lanka (SUSL) Faculty of Computing (`BScHons in Information Systems` and `BScHons in Computing & Information Systems`).

## Quick Reference
- **Backend**: FastAPI + SQLAlchemy 2.0 + Alembic + Pydantic v2 + PyJWT (Supabase JWKS/HS256) + `google-genai` + OpenCV + `pypdfium2`.
- **Frontend**: Next.js 16 (App Router) + React 19 + TypeScript + Tailwind CSS v4 + `@supabase/ssr` + Recharts + Lucide icons.
- **Database**: SQLite for local offline dev (`gradelens_v2.db`), Supabase PostgreSQL + `pgvector` + RLS + private Storage in production.
- **Authoritative Policy Source**: `backend/knowledge/FOC-SHB-2022-2023.md` (SUSL FOC Student Handbook 2022/2023).

## Token-Saving Workflow
1. Always delegate bounded, well-scoped tasks to lower-tier subagents (`flash` / `flash_lite`) when parallelizing backend, OCR/ML, frontend, or documentation work.
2. Prefer concise, targeted file edits over rewriting large files unnecessarily.
3. Run the minimal relevant test suite after each change before full verification.

## Detailed Rule Modules
- Architecture & Security: [.agents/rules/architecture-and-security.md](.agents/rules/architecture-and-security.md)
- UI/UX & `/unslop` Design System: [.agents/rules/unslop-design-system.md](.agents/rules/unslop-design-system.md)
- Git Branching & Documentation: [.agents/rules/git-and-docs.md](.agents/rules/git-and-docs.md)
