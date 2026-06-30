---
trigger: always_on
---

# Architecture & Security Rules

1. **Zero Unauthenticated PII**: Every endpoint returning student names, emails, transcripts, individual module results, OCR scans, or audit logs MUST enforce JWT authentication and RBAC (`student`, `admin`, `super_admin`).
2. **Prevent IDOR**: Students may ONLY access their own `student_id` / `index_number` transcript, GPA, What-If simulations, and Advisor context.
3. **Leaderboard Privacy**: Public/cohort leaderboard responses must NEVER include `full_name`, `initials`, or `email`. Only expose `rank`, `display_id` (index number or opt-in anonymous alias), `degree_program_code`, `batch_year`, `cgpa`, `weighted_fgpa`, and `total_gpa_credits`.
4. **No `localStorage` Auth Tokens in Production**: Use `@supabase/ssr` HTTP-only/SSR cookies in Next.js. Local dev auth tokens are strictly gated behind `ENV=development` and `DEV_AUTH_MODE=true`.
5. **No Secrets or PII in Git**: Never commit `.env`, `.env.local`, `*.db`, `Results/*.pdf`, or `storage/`.
6. **File & CSV Safety**: Validate uploaded files by magic bytes and size cap before reading. Sanitize all CSV exports against formula injection (`=`, `+`, `-`, `@`, `\t`, `\r` prefixes).
7. **Official SUSL Academic Rules**:
   - Repeat attempts capped at `C` (`2.00`) for `attempt_number >= 2` (max 2 repeats / 3 total attempts).
   - Weighted Final GPA (`FGPA`) = `0.2*Y1 + 0.2*Y2 + 0.3*Y3 + 0.3*Y4`, rounded to 2 decimal places.
   - Classes: First (`3.70–4.00`), 2nd Upper (`3.30–3.69`), 2nd Lower (`2.70–3.29`), Pass (`2.00–2.69`).
   - Non-GPA modules (`IS1110`, `IS1111`, `IS2112`, `IS-EGP-*`, `IS-EAP-*`, `IS-EBP-*`) are excluded from GPA numerator/denominator.
   - `HOLD` and `MEDICAL` statuses are excluded from GPA denominator until resolved; `AB` is preserved as absent (`0.00`).
8. **Human-in-the-Loop OCR**: Result PDFs ALWAYS enter `ocr_batches` staging for Admin verification before publishing to `results`.
