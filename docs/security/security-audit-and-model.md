# Security Audit & Threat Model — GradeLens v2.0

Security is paramount in GradeLens v2.0, ensuring absolute integrity of academic transcripts, strict privacy of student PII, and role-based operational safety.

---

## 🛑 Original v1 Vulnerabilities Addressed

1. **Unauthenticated PII Exposure**: v1 endpoints leaked student names, emails, and full transcripts without authorization headers. **Resolved in v2**: Mandatory JWT validation and role checks on all student-data routes.
2. **Insecure Direct Object Reference (IDOR)**: Students could alter URL parameters (`/api/students/105/transcript`) to view peers' records. **Resolved in v2**: Enforced server-side checks verifying `auth.uid()` matches the requested student's bound user ID.
3. **Unvalidated File Uploads**: Arbitrary file uploads risked RCE or path traversal. **Resolved in v2**: Strict magic-byte validation (`%PDF-`) and size caps on all PDF ingestion.
4. **CSV Formula Injection**: Exported spreadsheets were vulnerable to malicious formula execution (`=HYPERLINK(...)`). **Resolved in v2**: Automatic prefix sanitization (`=`, `+`, `-`, `@`, `\t`, `\r`) on all CSV exports.

---

## 🛡️ v2 Threat Model & Controls

| Threat Vector | Risk Level | Mitigation Control in v2 |
| :--- | :--- | :--- |
| **Unauthorized Transcript Access** | Critical | Supabase Auth JWKS verification + Row Level Security (RLS) |
| **Leaderboard PII Scraping** | High | Sanitized public DTOs exposing only anonymized ranks, index numbers, and GPAs |
| **Malicious PDF Ingestion** | High | Magic-byte checks, isolated parsing container, sandboxed OpenCV processing |
| **Admin Privilege Escalation** | Critical | Strict RBAC claims enforcement (`role = 'admin'`) in FastAPI middleware |
| **Audit Trail Tampering** | Medium | Immutable append-only `audit_logs` table with cryptographic hashing |

---

## 📝 Immutable Audit Logging

Every administrative action—including OCR batch approvals, manual grade overrides, and student enrollment modifications—is recorded in the `audit_logs` table with timestamp, user ID, action description, and client IP address.

---
*GradeLens v2.0 — Security Audit & Threat Model*
