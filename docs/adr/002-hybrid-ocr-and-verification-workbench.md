# ADR 002: Hybrid OCR & Verification Workbench

- **Status**: Accepted
- **Deciders**: GradeLens Core Engineering Team
- **Date**: 2026-12-20

---

## Context & Problem Statement
University result sheets (`Results/*.pdf`) exhibit complex formatting issues, skew, low contrast, and non-standard typography. Pure cloud OCR APIs present PII privacy risks and fail on academic table layouts.

## Decision Drivers
- High parsing accuracy required for official grades.
- Strict data privacy preventing unmasked PII transmission to external cloud OCR endpoints.
- Human-in-the-loop verification required before publishing results to official ledgers.

## Considered Options
1. Send raw PDFs to commercial cloud OCR APIs.
2. **Local OpenCV preprocessing combined with Google GenAI VLM parsing and human-in-the-loop staging (`ocr_batches`)**.

## Decision Outcome
**Chosen Option**: Local OpenCV preprocessing + Google GenAI VLM parsing with human-in-the-loop staging (`ocr_batches` & `ocr_staged_rows`). This ensures zero unencrypted data leakage outside secure boundaries while maintaining exceptional extraction accuracy.

---
*GradeLens v2.0 — Architecture Decision Record*
