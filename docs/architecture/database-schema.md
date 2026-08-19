# Database Schema & ER Diagram — GradeLens v2.0

GradeLens v2.0 utilizes PostgreSQL (with SQLite for local development) adhering to strict relational integrity, Supabase Auth integration, and Row-Level Security (RLS).

---

## 📊 Entity-Relationship Diagram

```mermaid
erDiagram
    Users {
        int id PK
        string username UK
        string password_hash
        string role "admin | student"
        datetime created_at
    }

    Students {
        int id PK
        string index_number UK
        string initials
        string full_name
        int batch_year
        boolean is_enrolled
        int user_id FK "Nullable -> Users.id"
        datetime created_at
    }

    Modules {
        int id PK
        string code UK "e.g. IS1101"
        string name
        float credits
        datetime created_at
    }

    Results {
        int id PK
        int student_id FK
        int module_id FK
        string grade "A+, A, A-, B+, B, B-, C+, C, C-, D+, D, E, AB"
        int semester
        datetime uploaded_at
    }

    OCRBatches {
        int id PK
        string filename
        string status "pending | verified | published"
        int uploaded_by FK
        datetime created_at
    }

    OCRStagedRows {
        int id PK
        int batch_id FK
        string raw_text
        json parsed_data
        boolean is_valid
    }

    AuditLogs {
        int id PK
        int user_id FK
        string action
        string details
        datetime timestamp
    }

    Users ||--o{ Students : "links"
    Students ||--o{ Results : "earns"
    Modules ||--o{ Results : "contains"
    OCRBatches ||--|{ OCRStagedRows : "contains"
    Users ||--o{ AuditLogs : "generates"
```

---

## 🗄️ Core Tables Specification

1. **`users`**: Authentication credentials and role mappings (`student`, `admin`).
2. **`students`**: Academic profile linking index numbers (`index_number`), batch years, and user accounts.
3. **`modules`**: Course catalog (e.g. `IS1101` Fundamentals of IS, credits).
4. **`results`**: Official grades earned by students in specific modules and semesters. Unique constraint on `(student_id, module_id)`.
5. **`ocr_batches` & `ocr_staged_rows`**: Staging tables for processing raw PDF result scans with human-in-the-loop verification before publishing to `results`.
6. **`audit_logs`**: Immutable record of all administrative actions, grading overrides, and data exports.

---

## 🔐 3-Way Identity Resolution & RLS Overview

- **3-Way Identity Resolution**: Matches student records across Supabase Auth users, institutional index numbers (`IS2023xxxx`), and institutional email addresses during onboarding.
- **Row-Level Security (RLS)**: 
  - Students can `SELECT` only their own records in `results` and `students` where `students.user_id = auth.uid()`.
  - Admins have full `ALL` access across tables via role verification claims.
  - Public leaderboards query aggregated views that exclude PII columns (`full_name`, `initials`, `email`).

---
*GradeLens v2.0 — Database Schema Documentation*
