# API Reference — GradeLens v2.0

All API endpoints are hosted under `/api/v1/` and require Supabase JWT authentication via Bearer tokens (`Authorization: Bearer <token>`) unless otherwise specified.

---

## 📋 Endpoints Specification Table

| Endpoint | Method | Access Role | Description |
| :--- | :--- | :--- | :--- |
| `/api/v1/auth/login` | `POST` | Public | Authenticate user credentials and return JWT session |
| `/api/v1/auth/me` | `GET` | Authenticated | Retrieve current user profile and role |
| `/api/v1/students` | `GET` | Admin | List all registered students |
| `/api/v1/students/{id}` | `GET` | Student / Admin | Retrieve student profile and academic summary |
| `/api/v1/students/{id}/gpa` | `GET` | Student / Admin | Calculate SGPA, CGPA, and weighted FGPA |
| `/api/v1/modules` | `GET` | Authenticated | List all curriculum modules |
| `/api/v1/enrollment` | `POST` | Admin | Bulk upload and register student enrollments |
| `/api/v1/upload/pdf` | `POST` | Admin | Upload result PDF for OCR parsing & staging |
| `/api/v1/upload/verify/{id}` | `POST` | Admin | Verify and publish staged OCR batch results |
| `/api/v1/leaderboard` | `GET` | Public / Authenticated | Retrieve sanitized cohort leaderboard ranked by CGPA |

---

## 📦 Request & Response Payloads

### GPA Calculation Response (`GET /api/v1/students/{id}/gpa`)
```json
{
  "index_number": "IS/2023/001",
  "full_name": "Perera A.B.",
  "cgpa": 3.75,
  "weighted_fgpa": 3.80,
  "total_credits": 64.0,
  "sgpa_by_semester": [
    { "semester": 1, "sgpa": 3.70, "credits": 30.0 },
    { "semester": 2, "sgpa": 3.80, "credits": 34.0 }
  ]
}
```

### Leaderboard Response (`GET /api/v1/leaderboard`)
```json
[
  {
    "rank": 1,
    "index_number": "IS/2023/042",
    "degree_program_code": "IS",
    "batch_year": 2023,
    "cgpa": 3.92,
    "weighted_fgpa": 3.95,
    "total_credits": 64.0
  }
]
```

---
*GradeLens v2.0 — API Reference Documentation*
