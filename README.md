# CareerMatch AI

A local-first resume intelligence and job-matching workspace built with **FastAPI**, **ONNX Runtime (`all-MiniLM-L6-v2`)**, **scikit-learn TF-IDF**, **SQLite / SQLAlchemy / Alembic**, and **React + TypeScript + Tailwind CSS**.

CareerMatch AI helps software engineers compare PDF resumes against target job descriptions using lexical overlap, token-aware semantic embeddings, context-aware skill extraction, and conservative, evidence-backed resume improvement suggestions.

- **Live Public App (Vercel)**: <https://careermatch-ai-theta.vercel.app>
- **Live Backend API (Render Free)**: <https://careermatch-ai-api-x5nc.onrender.com>
- **Source Code (AGPL-3.0)**: <https://github.com/vaibhav01saxena-dev/careermatch-ai>

> **Public Hosting Note**: The backend runs on Render's Free tier (`512 MB` RAM) and sleeps after inactivity (~30–60s cold start on the first request). Uploaded resumes and analysis records are isolated to your signed anonymous session and automatically expire after `60 minutes` (or immediately via **Delete Session Data**).

---

## Problem Statement

Generic keyword matchers miss conceptual phrasing (e.g., *"client-side component interfaces"* vs. *"React"*), collapse technical punctuation (`C++` vs. `C#`, `.NET`), and truncate long resumes. Conversely, raw dense embeddings struggle with negated phrases (*"No experience with Kubernetes"*) and give candidates no actionable breakdown of *why* a resume differs from a role.

CareerMatch AI combines:
1. **Punctuation-preserving TF-IDF** (`1–2` n-grams) for exact technical token matching.
2. **Token-aware chunked ONNX semantic embeddings** (`all-MiniLM-L6-v2` on CPU) for full-document conceptual coverage.
3. **Context-aware NLP skill extraction** separating positive, negated, learning, required, and preferred mentions.
4. **Responsibility-preserving resume improvement** with side-by-side bullet diffs and a prioritized learning roadmap.

---

## Screenshots

### Workspace Overview
![CareerMatch AI Workspace](docs/screenshots/workspace.png)

### Document-First Split-View Analysis
![Split-View Matching Results](docs/screenshots/matching-results.png)

### Resume Improvement & Evidence Highlighting
![Resume Improvement Workspace](docs/screenshots/resume-improvement.png)

### Personalized Learning Roadmap & History
| Learning Roadmap | Analysis History |
|---|---|
| ![Learning Roadmap](docs/screenshots/learning-roadmap.png) | ![Analysis History](docs/screenshots/analysis-history.png) |

---

## Core Features

- **PDF Ingestion & Validation**: PyMuPDF (`pymupdf`) page-by-page extraction with extension, magic-byte (`%PDF-`), file-size (`10 MB`), page-count (`20`), encrypted-PDF, and extracted-text-length (`250,000` chars) enforcement, run off the async event loop.
- **Context-Aware Skill Extraction**: Controlled-vocabulary taxonomy with alias normalization (`cpp` -> `C++`, `k8s` -> `Kubernetes`, `llms` -> `Large Language Models`), negation exclusion (`"No experience with Kubernetes"`, `"Docker is not required"`), learning-context tagging (`"Currently learning Python"`), and job requirement priority detection (`required` vs. `preferred`).
- **Hybrid Matching Engine**:
  - **TF-IDF Lexical Matcher**: Custom `tokenize_technical` preserving `C++`, `C#`, `.NET`, `Node.js`, `Java`, `JavaScript`, and `CI/CD`.
  - **ONNX Semantic Matcher**: CPU-only `sentence-transformers/all-MiniLM-L6-v2` with `254`-token overlapping chunks (`32`-token overlap, capped at `24` chunks with explicit truncation notice), L2-normalized mean pooling, and bounded SHA-256 in-memory caching.
  - **Graceful Lexical Fallback**: Automatically falls back to TF-IDF (`lexical_only`) with a clear UI warning if the semantic model cannot load or fails inference.
- **Intelligent Resume Improvement Engine**:
  - Separate 5-dimension heuristic quality score (`Structure & Completeness`, `Skills Alignment`, `Experience Relevance`, `Achievement Clarity`, `Readability & Formatting`).
  - Conservative bullet rewriting that preserves the candidate's original responsibility level (`Worked on` -> `Contributed to`, `Helped with` -> `Supported`) and marks optional metric placeholders rather than inventing numbers.
- **Persistent SQLite History & Atomic File Lifecycle**:
  - Resumes, jobs, matching analyses, skill gaps, and improvement reports persisted in SQLite via SQLAlchemy + Alembic.
  - Atomic `.deleting` file staging prevents orphaned PDFs on failed filesystem cleanup and cleans up unreferenced job descriptions.

---

## Architecture

```mermaid
flowchart LR
    UI["React + Vite + TypeScript\n(Dark-First Workspace)"] -->|Axios REST| API["FastAPI Backend\n(127.0.0.1:8000)"]
    API --> PDF["PyMuPDF Ingestion\n(Threadpool + Validation)"]
    API --> SK["SkillExtractor\n(Regex + Clause Context)"]
    API --> TF["TF-IDF Matcher\n(tokenize_technical)"]
    API --> ONNX["ONNX Runtime CPU\n(all-MiniLM-L6-v2, 254-tok chunks)"]
    API --> IMP["Resume Improver\n(5-Dim Quality + Safe Bullets)"]
    API --> DB[("SQLite + Alembic\n(ORM + Cascade)")]
    PDF --> FS[("Local PDF Storage\n(data/uploads)")]
```

Detailed diagrams and module breakdowns are available in [docs/ARCHITECTURE.md](docs/ARCHITECTURE.md).

---

## Scoring Methodology

1. **TF-IDF Lexical Score (`0–100`)**: Cosine similarity over `(1, 2)`-ngrams tokenized via `tokenize_technical`. Pairwise 2-document TF-IDF scores reflect overlap within that pair and have limited comparability across different job descriptions.
2. **ONNX Semantic Score (`0–100`)**: Given resume chunk embeddings $R$ and job chunk embeddings $J$ with clipped cosine matrix $S = \text{clip}(R J^\top, 0, 1)$:
   $$\text{semantic\_score} = 100 \times \left(0.5 \cdot \frac{1}{n}\sum_j \max_i S_{ij} + 0.3 \cdot \text{clip}(\cos(\bar{r}, \bar{j}), 0, 1) + 0.2 \cdot \frac{1}{m}\sum_i \max_j S_{ij}\right)$$
3. **Hybrid Combined Score (`0–100`)**:
   $$\text{combined\_score} = \frac{0.4 \cdot \text{tfidf\_score} + 0.6 \cdot \text{semantic\_score}}{1.0}$$

> **Note:** Similarity scores and heuristic quality scores measure lexical/conceptual alignment and structural completeness. They are **not** hiring probabilities and do **not** guarantee ATS compatibility.

---

## Synthetic ML Evaluation Summary

Evaluated on **26 author-labeled synthetic resume–job pairs** across 6 roles (`dev` and `test` splits) and **8 synthetic skill extraction cases** (`scripts/evaluate_models.py`, full report in [docs/ML_EVALUATION.md](docs/ML_EVALUATION.md)):

| Approach | Spearman $\rho$ | Within-Job Pairwise Acc | Mean Latency / Pair |
|---|---:|---:|---:|
| `tfidf_only` | `+0.6438` | `29/38` (`76.3%`) | `2.27 ms` |
| `semantic_only` (ONNX CPU) | `+0.8033` | `34/38` (`89.5%`) | `53.04 ms` |
| **`hybrid_40_60` (Default)** | `+0.7559` | `33/38` (`86.8%`) | `~55.3 ms` |

- **Skill Extraction (synthetic suite)**: Precision `1.0000`, Recall `1.0000`, F1 `1.0000`, Context Classification `24/24`, Negation Exclusion `5/5`. *(Note: two clause-level rules were refined using these benchmark cases.)*
- **Important Limitation**: Results reflect a small, author-defined synthetic benchmark rather than independent real-world hiring validation.

---

## Technology Stack

- **Backend**: Python 3.13, FastAPI `0.165.0`, Uvicorn `0.55.0`, Pydantic `2.14.4`, SQLAlchemy `2.1.9` (pure-Python wheel), Alembic `1.20.1`, PyMuPDF `2.2`
- **ML / NLP**: ONNX Runtime `1.32.0` (CPU), Hugging Face `tokenizers` `0.23.3`, `scikit-learn` `1.9.1`, `numpy` `2.5.5`
- **Frontend**: React `19`, TypeScript `5.7`, Vite `6`, Tailwind CSS `4`, Axios, Lucide React
- **Testing**: `pytest`, `httpx` TestClient, Playwright E2E, GitHub Actions CI

---

## Installation & Startup (Windows PowerShell)

### 1. Clone and Run Automated Setup

```powershell
git clone <your-repo-url>
cd CareerMatch-AI
.\scripts\setup.ps1 -WithDev -WithFrontend
```

`setup.ps1` automatically:
1. Creates `.venv` with Python 3.13.
2. Installs pinned dependencies with `DISABLE_SQLALCHEMY_CEXT=1` and `--no-binary sqlalchemy` (official pure-Python SQLAlchemy configuration compatible with Windows Application Control).
3. Downloads only the required pinned ONNX files for `sentence-transformers/all-MiniLM-L6-v2` into `data/models/all-MiniLM-L6-v2` via `scripts/download_model.py`.
4. Runs `alembic upgrade head` to initialize `data/db/careermatch.db`.
5. Runs `npm ci` inside `frontend/`.

### 2. Start the Application

```powershell
.\scripts\start.ps1
```

To avoid port conflicts with other local services, pass custom ports:

```powershell
.\scripts\start.ps1 -BackendPort 8001 -FrontendPort 5173
```

Then open `http://localhost:5173` in your browser.

### Environment Variables

| Variable | Default | Purpose |
|---|---|---|
| `CAREERMATCH_DATABASE_URL` | `sqlite:///.../data/db/careermatch.db` | SQLite database path |
| `CAREERMATCH_CORS_ORIGINS` | `http://localhost:5173,http://127.0.0.1:5173` | Allowed frontend origins |
| `VITE_API_BASE_URL` | `http://127.0.0.1:8000` (in `frontend/.env.example`) | FastAPI base URL for Axios |
| `HF_HUB_OFFLINE` | unset (`1` for offline mode) | Run ONNX inference completely offline |

---

## API Endpoints

Interactive OpenAPI docs are available at `http://127.0.0.1:8000/docs` when running locally.

- `GET /` & `GET /health` — Service metadata and health check
- `GET /api/v1/matching/model-status` — ONNX semantic model readiness & cache status
- `POST /api/v1/resumes/upload` — Upload PDF, extract text & skills, persist to SQLite
- `GET /api/v1/resumes`, `GET /api/v1/resumes/{id}`, `DELETE /api/v1/resumes/{id}` — Resume library & atomic deletion
- `GET /api/v1/resumes/diagnostics/orphans` — Read-only orphaned PDF and unreferenced job inspection
- `POST /api/v1/jobs/analyze` — Extract required/preferred skills and persist job description
- `POST /api/v1/matching/analyze` — Compute TF-IDF, ONNX semantic (or lexical fallback), and combined score
- `GET /api/v1/matching/history`, `GET /api/v1/matching/{id}`, `DELETE /api/v1/matching/{id}` — Searchable, filterable, paginated analysis history
- `GET /api/v1/matching/{id}/skill-gaps` — Categorized skill gaps, priorities, and practical project suggestions
- `POST /api/v1/improvements/analyze/{analysis_id}`, `GET /api/v1/improvements/analysis/{analysis_id}` — Quality score, bullet rewrites, and learning roadmap

---

## Testing & Evaluation Commands

```powershell
# Backend test suite (63 tests, isolated tmp_path DBs, real ONNX integration)
.\.venv\Scripts\python.exe -m pytest -v

# Reproducible ML & skill extraction benchmark
.\.venv\Scripts\python.exe scripts\evaluate_models.py

# Frontend TypeScript check & production build
cd frontend
npm.cmd run build

# Playwright end-to-end tests (with backend on 8000/8001 and frontend on 5173)
npm.cmd run test:e2e
```

---

## Cloud Deployment & Public Mode (Vercel + Render)

CareerMatch AI supports zero-cost public portfolio deployment with an isolated, backend-enforced public session mode (`CAREERMATCH_DEMO_MODE=true`) while preserving full local functionality:

- **Frontend (`frontend/vercel.json`)**: Deployed on Vercel Hobby (<https://careermatch-ai-theta.vercel.app>) as a static Vite SPA build (`frontend` root directory, `dist` output) with `VITE_API_BASE_URL=https://careermatch-ai-api-x5nc.onrender.com`.
- **Backend (`render.yaml`)**: Deployed on Render Free (<https://careermatch-ai-api-x5nc.onrender.com>) using single-worker Uvicorn/FastAPI (`--workers 1`, `OMP_NUM_THREADS=2`, `CAREERMATCH_MAX_CONCURRENT_INFERENCE=2`) and minimal ONNX CPU dependencies (`requirements.txt`). During build, `scripts/download_model.py` fetches only the pinned ONNX model and tokenizer files.
- **Personal Resume Uploads + Sample Resumes**: Public visitors can upload their own PDF resumes (up to `5 MB` and `10 pages`) or select one of three shared read-only synthetic sample resumes (`demo_backend_jordan`, `demo_ml_priya`, `demo_fullstack_sam`).
- **Signed Anonymous Sessions**: Every private resource endpoint requires a server-issued HMAC-SHA256 signed `X-Demo-Session` credential backed by the `demo_sessions` table. Client-invented or forged session tokens are rejected with HTTP `401`.
- **Temporary Retention & Immediate Deletion**: Public uploads, extracted text, job descriptions, matching analyses, and improvement reports expire automatically after `CAREERMATCH_DEMO_SESSION_TTL_MINUTES` (default `60` minutes) via periodic background cleanup and request-time purging. Visitors can also delete all their session data immediately via `DELETE /api/v1/sessions/current` or the **Delete Session Data** button in the Resume Library.
- **Public Resource Limits**: Enforces per-session resume caps (`5`), per-session analysis caps (`20`), global upload storage caps (`100 MB`), and separate rate limits for session creation, PDF uploads, and inference operations.
- **Public Privacy Limitations**: Uploaded resumes in public mode are processed on the hosted backend (not client-only) and stored temporarily on ephemeral disk; resume text is never sent to external generative AI APIs. Free-tier instances sleep after inactivity (~30–60s cold start) and reset ephemeral `/tmp` storage on redeploy.
- **Required Cloud Environment Variables**:
  - Backend (Render): `CAREERMATCH_DEMO_MODE=true`, `CAREERMATCH_DEMO_SESSION_SECRET`, `CAREERMATCH_CORS_ORIGINS=https://careermatch-ai-theta.vercel.app`, `CAREERMATCH_DATABASE_URL`, `CAREERMATCH_UPLOAD_DIR`, `CAREERMATCH_MODEL_CACHE_DIR`, `OMP_NUM_THREADS=2`, `CAREERMATCH_MAX_CONCURRENT_INFERENCE=2`.
  - Frontend (Vercel): `VITE_API_BASE_URL=https://careermatch-ai-api-x5nc.onrender.com`.

---

## Licensing & Third-Party Notices

- **License**: CareerMatch AI is licensed under the **GNU Affero General Public License v3.0 (AGPL-3.0)**. See [LICENSE](LICENSE) for full terms.
- **Accessible Source Code (AGPL-3.0 §13)**: Public source code for any hosted instance is available at <https://github.com/vaibhav01saxena-dev/careermatch-ai>.
- **Third-Party Notices**: See [THIRD_PARTY_NOTICES.md](THIRD_PARTY_NOTICES.md) for license details covering PyMuPDF (AGPL-3.0), `sentence-transformers/all-MiniLM-L6-v2` (Apache-2.0), FastAPI/SQLAlchemy/React/Tailwind/Vite (MIT), and Lucide Icons (ISC).

---

## Privacy & Known Limitations

- **Local-First Privacy**: Binds to `127.0.0.1` by default with no external LLM API calls. Uploaded PDFs (`data/uploads/`), SQLite databases (`data/db/`), model weights (`data/models/`), and `.env` files are excluded via `.gitignore`.
- **Single-User Local Tool (Local Mode)**: Local mode has no authentication and is intended for single-user localhost use; public deployment should always enable `CAREERMATCH_DEMO_MODE=true`.
- **Chunk & Taxonomy Limits**: Semantic evaluation caps at `24` overlapping chunks (`~5,300` tokens) and surfaces an explicit note when exceeded. Skill extraction relies on a curated regex/alias taxonomy (`DEFAULT_SKILL_TAXONOMY`) and single-clause negation rules.
- **No OCR**: Scanned/image-only PDFs return a clear warning rather than OCR text extraction.
