# CareerMatch AI — Career, Interview & Learning Guide

## 1. Concise Project Description
CareerMatch AI is a local-first resume intelligence and job-matching web application built with FastAPI, ONNX Runtime (`all-MiniLM-L6-v2`), scikit-learn TF-IDF, SQLite/SQLAlchemy/Alembic, and React + TypeScript. It extracts PDF resume text and technical skills, evaluates conceptual and lexical alignment against target job descriptions, and provides evidence-backed skill gap reports and conservative resume bullet suggestions.

---

## 2. Three Resume Bullet Points (Factually Accurate)
- Built a local-first resume-to-job matching platform using FastAPI, React, TypeScript, and SQLite/Alembic, combining punctuation-preserving TF-IDF lexical scoring with CPU-only ONNX Runtime (`all-MiniLM-L6-v2`) semantic embeddings and automatic lexical fallback.
- Implemented tokenizer-aware overlapping document chunking (`254`-token windows), bounded SHA-256 embedding caching, and a context-aware regex/taxonomy skill extractor handling aliases, negations, learning mentions, and optional job requirements.
- Designed a dark-first split-view document workspace with verbatim evidence highlighting, atomic PDF/database deletion, 63 automated `pytest` tests, Playwright E2E verification, and a 26-pair synthetic ML evaluation harness.

---

## 3. Short LinkedIn Project Description
Built **CareerMatch AI**, a privacy-focused, local-first resume intelligence workspace using FastAPI, ONNX Runtime (`all-MiniLM-L6-v2`), scikit-learn TF-IDF, SQLite, and React + TypeScript. Instead of relying on external LLM APIs or black-box scores, the app combines exact technical token matching (`C++`, `C#`, `.NET`), token-aware chunked semantic embeddings on CPU, context-aware skill extraction (detecting negated and learning-only mentions), and conservative bullet-improvement diffs—verified with 63 backend tests, Playwright E2E tests, and a reproducible synthetic benchmark.

---

## 4. Interview Pitches

### 30-Second Introduction
> "I built CareerMatch AI, a local-first web application that helps candidates compare their PDF resumes against job descriptions without sending private data to external LLM APIs. The backend runs FastAPI with SQLite and Alembic, and combines two complementary scoring signals: a custom punctuation-preserving TF-IDF matcher for exact technical tokens, and a CPU-only ONNX Runtime `all-MiniLM-L6-v2` semantic encoder with overlapping token chunking. On the frontend, I built a React and TypeScript split-view workspace that highlights matched skills and bullet rewrites directly beside the extracted resume text."

### 2-Minute Technical Explanation
> "CareerMatch AI solves two common problems with naive resume matchers: keyword-only tools miss conceptual phrasing, while naive dense embeddings truncate long resumes at 256 tokens and struggle with negated skills like 'No experience with Kubernetes.'
>
> When a user uploads a PDF, FastAPI validates the file size, page count, and `%PDF-` signature, then runs PyMuPDF extraction in a threadpool so the async event loop isn't blocked. A regex-and-taxonomy `SkillExtractor` identifies skills, normalizes aliases like `k8s` to `Kubernetes`, and inspects the local clause to filter out negated or non-required skills while tagging learning or preferred mentions.
>
> For matching, the TF-IDF engine uses a custom technical tokenizer so `C++`, `C#`, `.NET`, and `Node.js` don't collapse. In parallel, the ONNX `SemanticMatcher` splits long documents into 254-token chunks with 32-token overlap, runs batched CPU inference with attention-mask mean pooling and L2 normalization, and aggregates chunk similarities using bidirectional coverage (`50%` job coverage, `30%` document centroid alignment, `20%` resume relevance). Those combine into a `40/60` hybrid score, with automatic fallback to TF-IDF if the model is unavailable.
>
> Everything—resumes, jobs, analyses, skill gaps, and improvement reports—is persisted in SQLite with Alembic migrations and atomic file-staging during deletion. I also built a 26-pair synthetic evaluation script (`86.8%` within-job pairwise accuracy for default hybrid, `89.5%` semantic-only, `76.3%` TF-IDF) and 63 `pytest` + Playwright E2E tests."

---

## 5. Application Walkthrough & Key Files

1. **Upload & Extraction**: `frontend/src/pages/NewAnalysisPage.tsx` -> `POST /api/v1/resumes/upload` (`backend/app/api/resumes.py`) -> `pdf_ingestion.py` + `storage.py` + `skill_extractor.py` -> SQLite `resumes` table.
2. **Job Analysis**: `POST /api/v1/jobs/analyze` (`jobs.py`) -> `job_service.py` (uses `context_mode="job"`) -> SQLite `job_descriptions`.
3. **Matching & Gaps**: `POST /api/v1/matching/analyze` (`matching.py`) -> `matching_service.py` -> `tfidf_matcher.py` + `semantic_matcher.py` + `matching_engine.py` + `skill_gap_analyzer.py` -> SQLite `matching_analyses` & `skill_gap_items`.
4. **Improvement Engine**: `POST /api/v1/improvements/analyze/{analysis_id}` (`improvements.py`) -> `resume_improver.py` -> SQLite `resume_improvement_reports`.
5. **Split-View UI**: `frontend/src/pages/MatchingResultsPage.tsx` renders `DocumentViewerPane.tsx` on the left and `ScoreBreakdownStrip.tsx` / `ResumeImprovementPanel.tsx` on the right.

---

## 6. Core Technical Concepts Explained Simply

- **TF-IDF & Cosine Similarity**: TF (term frequency) counts how often a word appears in a document; IDF (inverse document frequency) down-weights common words across documents. Each document becomes a vector, and **cosine similarity** measures the angle between them: $\cos(\theta) = \frac{A \cdot B}{\|A\|\|B\|}$.
- **Sentence Embeddings & MiniLM**: Unlike TF-IDF (which only matches exact words), a transformer model like `all-MiniLM-L6-v2` maps phrases with similar meaning (*"client-side UI"* and *"React frontend"*) to nearby 384-dimensional vectors.
- **Tokenization, Attention Masks & Mean Pooling**: `tokenizers` splits text into subword IDs (max `256`, including `[CLS]` and `[SEP]`), and creates an `attention_mask` (`1` for real tokens, `0` for padding). Mean pooling averages only the real token embeddings (multiplying by the mask and dividing by the mask sum), then L2-normalizes so dot product equals cosine similarity.
- **ONNX Runtime CPU**: Exporting the transformer to ONNX lets us run inference with `onnxruntime` (~53 ms/pair on CPU) without shipping multi-gigabyte PyTorch/CUDA libraries.

---

## 7. Bugs Discovered & How They Were Resolved

1. **Windows Application Control DLL Block**: `SQLAlchemy 2.1.9` binary wheel's `_collections_cy.pyd` was blocked by OS policy; resolved cleanly via SQLAlchemy's official pure-Python build (`DISABLE_SQLALCHEMY_CEXT=1`, `--no-binary sqlalchemy`).
2. **TF-IDF `C++` / `C#` / `.NET` Collisions**: Default `\b` word boundaries stripped `++`, `#`, and leading `.`; fixed with `tokenize_technical`.
3. **256-Token Truncation**: Long resumes silently dropped qualifications past token 256; fixed with `254`-token overlapping chunking and an explicit 24-chunk truncation notice.
4. **Negated Skills & Exaggerated Bullets**: `"No experience with Kubernetes"` was counted as a skill, and `"Worked on"` became `"Engineered and delivered"`; fixed with clause-level context rules and responsibility-preserving rewrites (`"Contributed to"` / `"Supported"`).
5. **Orphaned PDFs on Failed Delete**: DB rows were deleted before files; fixed with `.deleting` atomic staging before `db.commit()`.

---

## 8. 30 Project-Specific Interview Questions & Answers

1. **Why did you build CareerMatch AI?** To create a local-first, explainable resume analysis tool without relying on paid external LLM APIs or black-box scores.
2. **Why combine TF-IDF and semantic embeddings instead of using only one?** TF-IDF catches exact technical tokens (`C++`, `.NET`, `SQL`), while embeddings capture conceptual phrasing (`"distributed APIs"` vs `"microservices"`).
3. **Why did you switch from PyTorch/SentenceTransformers to ONNX Runtime?** ONNX Runtime reduces the Python environment footprint by gigabytes while producing equivalent CPU embeddings.
4. **How do you compute sentence embeddings from ONNX output?** We run `model.onnx` on `input_ids` and `attention_mask`, apply attention-mask-weighted mean pooling over token embeddings, and L2-normalize to 384-d unit vectors.
5. **What happens if the ONNX model fails to load or crashes at runtime?** `SemanticMatcher` raises `SemanticModelLoadError`, and `matching_service.py` falls back to TF-IDF (`lexical_only`), sets `semantic_score=None`, and shows a UI warning.
6. **How did you solve the 256-token limit of MiniLM?** By chunking text using `tokenizer.json` offsets into 254-token windows (reserving 2 tokens for `[CLS]`/`[SEP]`) with 32-token overlap, capped at 24 chunks.
7. **Why not just take the `max` similarity across chunks?** One matching sentence in a 1,000-word unrelated resume would score too high. We blend `50%` job chunk coverage, `30%` document centroid alignment, and `20%` resume relevance.
8. **What happens if a document exceeds 24 chunks?** `last_chunk_truncated` is set to `True`, a warning is logged, and an explicit note is added to `score_explanation`.
9. **Why did `C++` and `C#` collide in standard TF-IDF?** Regex `\b` treats `+` and `#` as non-word characters, so both truncated to `c`. Custom `tokenize_technical` preserves `+`, `#`, `.` (for `.NET` and `Node.js`), and `/`.
10. **What is a limitation of pairwise 2-document TF-IDF?** IDF weights depend only on the two texts being compared, so scores have limited comparability across different job descriptions.
11. **Does a high match score mean a high probability of getting hired?** No. Scores measure text/skill similarity only; the UI and API explicitly state this.
12. **How does `SkillExtractor` avoid matching `Java` inside `JavaScript`?** It sorts patterns longest-first, tracks occupied spans, and uses negative lookbehind/lookahead guards `(?<![A-Za-z0-9_+#])` / `(?![A-Za-z0-9_+#])`.
13. **How do you handle negated skills like `"No experience with Kubernetes"`?** `_classify_mention_context` checks the enclosing clause for negation cues and excludes `negated` mentions from positive resume skills.
14. **How are `"Currently learning Python"` and `"Redis is preferred"` handled?** They are tagged `mention_context="learning"` and `"preferred"` rather than required/demonstrated proficiency, and `preferred` missing skills map to `Low Priority`.
15. **How does the Resume Improvement Engine avoid hallucinating experience?** It uses deterministic rules, preserves original responsibility (`Worked on` -> `Contributed to`), keeps existing metrics, and inserts clearly marked optional placeholders when metrics are missing.
16. **Why separate Resume Quality Score from Match Score?** Quality measures structure, action verbs, metrics, and readability; Match Score measures alignment with a specific job.
17. **How is PDF upload security enforced?** Extension check, non-empty check, `10 MB` limit, `%PDF-` magic bytes, PyMuPDF encrypted check, `20`-page limit, `250,000`-char text limit, UUID filenames, and `resolve()` path-traversal checks.
18. **Why wrap `ingest_resume_pdf` in `run_in_threadpool`?** PyMuPDF extraction is synchronous CPU/IO work; running it in FastAPI's threadpool keeps the `async` event loop responsive.
19. **How do you prevent orphaned PDFs when deleting a resume?** `delete_resume` renames the PDF to `.deleting` before `db.commit()`. If renaming fails, the DB row is kept (HTTP 500); if DB commit fails, the file is restored.
20. **How are `JobDescription` rows managed when deleting analyses?** Unreferenced `JobDescription` rows are cleaned up when no remaining `MatchingAnalysis` references them, while shared job records are preserved.
21. **How does the embedding cache work safely with privacy?** An in-memory `OrderedDict` (max 64 entries) keyed by SHA-256 hash of chunk text—no raw resume text is stored in persistent embedding caches.
22. **How do you handle concurrency during ONNX inference?** A `threading.Lock` guards lazy model loading and cache writes, and a `threading.Semaphore(settings.max_concurrent_inference)` bounds concurrent ONNX runs.
23. **Why did you use SQLite + Alembic instead of a JSON file?** Relational foreign keys (`PRAGMA foreign_keys=ON`), cascading deletes, indexed search/sort/pagination, and repeatable schema migrations.
24. **How did you fix the Windows Application Control block on SQLAlchemy?** Installed pure-Python SQLAlchemy (`DISABLE_SQLALCHEMY_CEXT=1`, `--no-binary sqlalchemy`) without disabling any OS security controls.
25. **Why did you replace the permanent sidebar with a top bar?** A 52px top bar frees 256px of horizontal space for the side-by-side Split-View document inspector.
26. **How do you ensure document highlights don't fabricate evidence?** `DocumentViewerPane` only highlights verbatim substrings from `ExtractedSkill.matched_text` and `BulletImprovement.original_bullet`.
27. **How is frontend bundle size kept small?** Route-level `React.lazy` code splitting and replacing heavy charting components with lightweight CSS/HTML progress bars (`236 kB` entry JS / `73 kB` gzip).
28. **How do you test the frontend and backend without touching user data?** Backend `pytest` uses `tmp_path` SQLite DBs and upload dirs; Playwright E2E uses an isolated `CAREERMATCH_DATABASE_URL`.
29. **What did your synthetic ML evaluation reveal?** ONNX semantic (`89.5%` pairwise accuracy) outperformed TF-IDF (`76.3%`), while `40/60` hybrid (`86.8%`) balanced semantic recall with lower unrelated scores and exact token sensitivity.
30. **What was the biggest failure mode you found in evaluation?** Dense embeddings gave high scores to negated skills (`"No experience with Python..."`), proving why rule-based negation filtering is needed alongside embeddings.

---

## 9. Future Improvements & Practice Exercises

### Future Improvements
- Build an independently labeled, larger evaluation dataset (`100+` real-world anonymized resume–JD pairs).
- Add optional local OCR (e.g., Tesseract) for scanned PDFs.
- Support `.docx` resume ingestion alongside PDF.

### Small Practice Exercises
1. **Add a new skill alias**: Add `"Go"` (`"golang"`) to `backend/app/ml/skill_taxonomy.py` and write a unit test in `backend/tests/test_skills.py`.
2. **Test a new negation phrase**: Add `"unfamiliar with"` to `_NEGATED_BEFORE_RE` in `skill_extractor.py` and verify it via `scripts/evaluate_models.py`.
3. **Add a UI keyboard shortcut**: Extend `MatchingResultsPage.tsx` so pressing `d` toggles the `DocumentViewerPane` font between sans and monospace.
