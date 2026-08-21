# ADR 003: SUSL Weighted FGPA & Curriculum Modeling

- **Status**: Accepted
- **Deciders**: GradeLens Core Engineering Team
- **Date': 2026-12-20

---

## Context & Problem Statement
Sabaragamuwa University Faculty of Computing regulations specify precise year weightings for Final GPA ($0.2, 0.2, 0.3, 0.3$), repeat grade capping at $C$ ($2.00$), and exclusion of Non-GPA modules.

## Decision Drivers
- Absolute compliance with `FOC-SHB-2022-2023`.
- Automated calculation of SGPA, CGPA, and weighted FGPA.

## Considered Options
1. Generic flat GPA calculation across all completed modules.
2. **Strict SUSL rule engine modeling year weights, C-capping, and Non-GPA exclusions**.

## Decision Outcome
**Chosen Option**: Strict SUSL rule engine in `backend/services/gpa_calculator.py` implementing exact FOC handbook regulations.

---
*GradeLens v2.0 — Architecture Decision Record*
