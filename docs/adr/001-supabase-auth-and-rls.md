# ADR 001: Supabase Auth & Row-Level Security (RLS)

- **Status**: Accepted
- **Deciders**: GradeLens Core Engineering Team
- **Date**: 2026-12-20

---

## Context & Problem Statement
GradeLens v1 relied on custom session tokens stored in local storage, creating significant security vulnerabilities regarding token theft, unauthenticated PII leakage, and lack of robust access control.

## Decision Drivers
- Need industry-standard JWT authentication with secure cookie storage.
- Requirement for granular database-level access control (Row-Level Security) to prevent IDOR attacks.
- Zero-maintenance user management supporting institutional email mapping.

## Considered Options
1. Custom FastAPI JWT session store + custom middleware.
2. **Supabase Auth + PostgreSQL Row-Level Security (RLS)**.

## Decision Outcome
**Chosen Option**: Supabase Auth + PostgreSQL Row-Level Security (RLS). Supabase provides battle-tested auth, secure HTTP-only cookies in Next.js via `@supabase/ssr`, and database-level RLS policies that guarantee students can only query their own records.

---
*GradeLens v2.0 — Architecture Decision Record*
