---
trigger: always_on
---

# Git Branching & Documentation Rules

1. **Branching**: GitFlow structure:
   - `main`: Production-ready releases (tagged `v2.0.0`).
   - `develop`: Active integration branch.
   - Feature/chore/docs branches (`chore/*`, `feat/*`, `docs/*`) merged into `develop` with `--no-ff`.
2. **Commit Style**: Conventional Commits (`chore:`, `feat:`, `fix:`, `security:`, `docs:`, `test:`, `refactor:`). Keep commits focused, atomic, and meaningful.
3. **Documentation**: Maintain modular docs under `docs/` (`architecture/`, `security/`, `design/`, `api/`, `guides/`, `adr/`). Update `docs/README.md` whenever adding a new doc.
