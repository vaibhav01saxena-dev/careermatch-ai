# Changelog

All notable changes to CareerMatch AI are documented in this file.

## [1.0.0] — Initial Portfolio Release

### Added
- **FastAPI Backend**: REST API for PDF resume upload, skill extraction, job analysis, hybrid/fallback matching, skill gap reports, resume improvement analysis, and history management.
- **PDF Ingestion & Security**: PyMuPDF text extraction offloaded via `run_in_threadpool`, enforcing `.pdf` extension, `%PDF-` signature, `10 MB` file size, `20`-page, and `250,000`-character limits, encrypted-PDF rejection, and UUID filenames.
- **NLP Skill Extraction**: Controlled-vocabulary taxonomy with alias normalization, punctuation-safe boundaries, clause-level context classification (`positive`, `negated`, `learning`, `required`, `preferred`, `not_required`, `ambiguous`), and evidence snippets.
- **Hybrid Matching Engine**: Punctuation-preserving TF-IDF (`C++`, `C#`, `.NET`, `Node.js`) combined (`40/60`) with CPU-only ONNX Runtime `all-MiniLM-L6-v2` embeddings using `254`-token overlapping chunks (`24`-chunk cap with explicit truncation notice), bounded SHA-256 cache, and automatic `lexical_only` fallback.
- **Resume Improvement Engine**: Five-dimension heuristic quality scoring, responsibility-preserving bullet rewrites with optional metric placeholders, and prioritized learning roadmaps.
- **SQLite & Alembic Persistence**: Relational schema (`resumes`, `job_descriptions`, `matching_analyses`, `skill_gap_items`, `resume_improvement_reports`) with cascading deletes, atomic `.deleting` file staging, and read-only orphan inspection (`GET /api/v1/resumes/diagnostics/orphans`).
- **Dark-First React Workspace**: Top-bar navigation, Workspace overview, 4-step New Analysis flow, Split-View Analysis Workspace with verbatim document evidence highlighting, Resume Library, searchable/filterable History, Settings diagnostics, and optional Light Mode.
- **Evaluation, CI & Tests**: 63 `pytest` tests, 2 Playwright E2E tests, 26-pair synthetic ML benchmark (`scripts/evaluate_models.py`, `docs/ML_EVALUATION.md`), GitHub Actions CI (`.github/workflows/ci.yml`), and Windows setup/start/cleanup scripts.
