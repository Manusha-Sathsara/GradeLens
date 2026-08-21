# Admin Handbook — GradeLens v2.0

The Admin Handbook guides faculty administrators through result ingestion, verification workflows, and student management in GradeLens v2.0.

---

## 📂 Result Ingestion & OCR Workbench

1. **PDF Upload**: Navigate to the Admin Dashboard and upload departmental result PDF sheets (e.g., from `Results/*.pdf`).
2. **Staging Review**: The OCR pipeline processes the PDF using OpenCV deskewing and VLM token extraction, populating `ocr_batches` and `ocr_staged_rows`.
3. **Human-in-the-Loop Verification**: Review flagged characters, low-confidence entries, and grade anomalies in the verification workbench.
4. **Publishing**: Click **Approve & Publish** to transfer verified results into the official `results` table, instantly updating student GPAs and leaderboards.

---

## 👥 Student Identity & Enrollment Management

- Manage student index numbers, initial-based display names, and degree program mappings (`IS` or `CIS`).
- Resolve identity claims when students link their Supabase Auth accounts to their institutional index numbers.

---
*GradeLens v2.0 — Admin Handbook*
