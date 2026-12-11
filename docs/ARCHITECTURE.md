# CareerMatch AI — System Architecture

## 1. High-Level System Overview

CareerMatch AI is a single-user, local-first web application separating a **React + TypeScript** client from a **FastAPI** inference and persistence backend.

```mermaid
flowchart TB
    subgraph Frontend["Frontend (React 19 + Vite + Tailwind v4)"]
        Layout["DashboardLayout\n(52px Top Bar + Theme)"]
        Pages["Workspace | NewAnalysis | MatchingResults\nResumeLibrary | History | Settings"]
        State["useCareerMatchState\n(sessionStorage + Axios)"]
        Split["Split-View Inspector\nDocumentViewerPane + ScoreBreakdownStrip + ImprovementPanel"]
        Layout --> Pages --> State
        Pages --> Split
    end

    subgraph Backend["Backend (FastAPI on 127.0.0.1)"]
        API["API Routers\nresumes | jobs | matching | improvements"]
        Services["Service Layer\npdf_ingestion | skill | job | matching | skill_gap | history | improvement"]
        ML["ML / NLP Engines\nSkillExtractor | TfidfMatcher | SemanticMatcher | SkillGapAnalyzer | ResumeImprover"]
        API --> Services --> ML
    end

    subgraph Storage["Local Persistence & Model Cache"]
        DB[("SQLite + WAL\n(SQLAlchemy ORM + Alembic)")]
        Uploads[("data/uploads/*.pdf")]
        ONNX[("data/models/all-MiniLM-L6-v2\nonnx/model.onnx + tokenizer.json")]
    end

    State -->|HTTP/JSON| API
    Services --> DB
    Services --> Uploads
    ML --> ONNX
```

---

## 2. Frontend Component Architecture

- **Lazy Route Splitting** (`frontend/src/App.tsx`): All 6 page views and `ResumeImprovementPanel` are loaded via `React.lazy` + `Suspense`, keeping the initial JS entry chunk small (`236.08 kB` / `73.23 kB` gzip).
- **Dark-First Design System** (`frontend/src/index.css`): CSS custom properties (`--bg-canvas: #101214`, `--bg-surface: #191c20`, `--bg-elevated: #22262b`, `--accent: #5ec4a7`) with optional light mode (`--bg-canvas: #f6f7f9`, `--accent: #0f766e`).
- **Document-First Split-View** (`MatchingResultsPage.tsx`):
  - Left pane (`DocumentViewerPane.tsx`): Sticky plain-text viewer (`h-fit`) highlighting only exact verbatim matches from `ExtractedSkill.matched_text` or `BulletImprovement.original_bullet`—never inventing character offsets.
  - Right pane (`ScoreBreakdownStrip.tsx`, `SkillBadgeList.tsx`, `ResumeImprovementPanel.tsx`): Keyboard-navigable `tablist` (`ArrowLeft`/`ArrowRight`/`Home`/`End`), horizontal score breakdown bars, and diff-style (`- Original` / `+ Suggested`) bullet cards with `Locate` and `Copy`.

---

## 3. Backend Route & Service Architecture

| Router (`backend/app/api/`) | Service (`backend/app/services/`) | Responsibility |
|---|---|---|
| `resumes.py` | `pdf_ingestion.py`, `storage.py`, `skill_service.py`, `history_service.py` | PDF upload validation (via `run_in_threadpool`), skill extraction, library listing, atomic deletion, read-only orphan inspection |
| `jobs.py` | `job_service.py` | Job title/description validation, JD skill extraction (`context_mode="job"`), DB persistence |
| `matching.py` | `matching_service.py`, `skill_gap_service.py`, `history_service.py` | Model readiness, hybrid/fallback matching, skill gap retrieval, searchable/paginated history |
| `improvements.py` | `improvement_service.py` | 5-dimension quality scoring, bullet rewrites, learning roadmap generation & persistence |

---

## 4. PDF Ingestion Pipeline

1. **Upload Validation** (`validate_pdf_upload`): Checks `.pdf` extension, non-empty payload, `<= 10 MB` (`max_file_size_bytes`), and `%PDF-` magic signature.
2. **Threadpool Extraction** (`extract_text_from_pdf_bytes` via `run_in_threadpool`): Opens bytes in PyMuPDF (`pymupdf.open(stream=...)`), rejects encrypted PDFs, enforces `<= 20` pages (`max_page_count`), and enforces `<= 250,000` extracted characters (`max_extracted_text_chars`, HTTP `413`).
3. **Safe Storage** (`store_validated_pdf`): Generates UUID-based `<document_id>.pdf` inside resolved `data/uploads/` (blocking path traversal), writes via `NamedTemporaryFile` + atomic `os.replace`.

---

## 5. NLP Skill Extraction & Context Classification

`SkillExtractor` (`backend/app/ml/skill_extractor.py`) compiles `DEFAULT_SKILL_TAXONOMY` canonical terms and aliases longest-first using boundary guards `(?<![A-Za-z0-9_+#])` and `(?![A-Za-z0-9_+#])` so `Java` does not match inside `JavaScript` and `C++`/`C#` remain distinct.

Each match is classified within its enclosing clause (delimited by `.`, `;`, `\n`):
- `not_required`: e.g., `"Docker is not required"` (excluded in `job` mode)
- `negated`: e.g., `"No experience with Kubernetes"`, `"did not use MongoDB"` (excluded from positive skills)
- `learning`: e.g., `"Currently learning Python"` (retained with `mention_context="learning"`, not treated as proficiency)
- `preferred` / `required` (in `job` mode): e.g., `"Redis experience is preferred"` -> classified `Low Priority` in `SkillGapAnalyzer`
- `ambiguous`: when a skill has mixed positive and negated/learning mentions

---

## 6. Matching & Scoring Pipelines

### TF-IDF Lexical Pipeline (`tfidf_matcher.py`)
`tokenize_technical` preserves leading dots (`.net`), trailing symbols (`c++`, `c#`), dotted names (`node.js`), and slashes (`ci/cd`) while stripping sentence punctuation and filtering `ENGLISH_STOP_WORDS`. `TfidfVectorizer` computes `(1, 2)`-ngram cosine similarity scaled to `[0, 100]`.

### ONNX Semantic Pipeline (`semantic_matcher.py`)
- **Model & Thread Safety**: Singleton `SemanticMatcher` cached per process via `@lru_cache`, lazy-loaded under `threading.Lock`, with inference concurrency bounded by `threading.Semaphore(settings.max_concurrent_inference)`.
- **Tokenizer-Aware Chunking**: `_OnnxSentenceEncoder.chunk_text_with_status` uses `tokenizer.json` offsets to split documents exceeding `254` tokens (`256 - 2` for `[CLS]`/`[SEP]`) into `32`-token overlapping chunks, capped at `24` chunks (`last_chunk_truncated=True` surfaces an explicit note in `score_explanation`).
- **Pooling & Normalization**: Executes `onnxruntime.InferenceSession(..., providers=["CPUExecutionProvider"])`, performs attention-mask-weighted mean pooling over token embeddings, and L2-normalizes to 384-d unit vectors.
- **Bounded Cache**: `OrderedDict` (max `64` entries) keyed by SHA-256 hash of chunk text.
- **Broad-Coverage Aggregation**: Computes `0.5 * mean_j(max_i S[i,j]) + 0.3 * clip(cos(mean_R, mean_J), 0, 1) + 0.2 * mean_i(max_j S[i,j])` so late qualifications contribute while preventing a single chunk from dominating.
- **Error Handling & Fallback**: Both model load errors and runtime inference errors raise `SemanticModelLoadError`, triggering `lexical_only` TF-IDF fallback with `semantic_score=None` and an explicit `fallback_warning`.

### Hybrid & Resume Quality Scoring
- **Hybrid Matching** (`matching_engine.py`): `0.4 * tfidf_score + 0.6 * semantic_score`.
- **Resume Quality Score** (`resume_improver.py`): Weighted sum of Structure (`25%`), Skills Alignment (`25%`), Experience Relevance (`20%` chunked hybrid or TF-IDF fallback), Achievement Clarity (`15%`), and Readability (`15%`).

---

## 7. Database Schema & File Lifecycle

```mermaid
erDiagram
    resumes ||--o{ matching_analyses : "has"
    resumes ||--o{ resume_improvement_reports : "has"
    job_descriptions ||--o{ matching_analyses : "evaluated_in"
    matching_analyses ||--o{ skill_gap_items : "details"
    matching_analyses ||--o| resume_improvement_reports : "improves"

    resumes {
        string id PK
        string original_filename
        string stored_filename
        string content_hash
        text extracted_text
        json pages_json
        int page_count
        json extracted_skills
        string processing_status
        datetime created_at
    }
    job_descriptions {
        string id PK
        string title
        string company
        text description_text
        json extracted_skills
        datetime created_at
    }
    matching_analyses {
        string id PK
        string resume_id FK
        string job_id FK
        float tfidf_score
        float semantic_score
        float combined_score
        string scoring_method
        bool semantic_available
        json matching_skills
        json missing_skills
        datetime created_at
    }
    skill_gap_items {
        int id PK
        string analysis_id FK
        string missing_skill
        string skill_category
        string priority
        json learning_suggestions
    }
    resume_improvement_reports {
        string id PK
        string resume_id FK
        string analysis_id FK
        float overall_quality_score
        json score_breakdown
        json bullet_improvements
        json learning_roadmap
    }
```

- **SQLite Configuration** (`session.py`): Enables `PRAGMA foreign_keys=ON`, `WAL` journal mode, and `check_same_thread=False`. Runs pure-Python `SQLAlchemy 2.1.9` (`DISABLE_SQLALCHEMY_CEXT=1`) to remain compatible with Windows Application Control.
- **Atomic Deletion** (`history_service.py`): `delete_resume` stages `<id>.pdf` -> `<id>.pdf.deleting` before `db.commit()`. If staging fails (e.g., file lock/permission error), HTTP `500` is returned and the DB record is preserved. If DB commit fails, the staged file is restored. Unreferenced `JobDescription` rows are cleaned up on resume/analysis deletion while preserving shared job records.
