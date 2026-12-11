# CareerMatch AI — Lightweight ML & NLP Evaluation

> **Disclaimer:** All benchmark pairs and relevance labels in `evaluation/benchmark_dataset.json` and `evaluation/skill_benchmark.json` are **author-defined synthetic examples** designed for deterministic regression testing and comparative algorithm inspection. They are **not** independently validated human hiring judgments, and similarity scores do **not** represent hiring probabilities.

---

## 1. Evaluation Objectives

1. Compare **TF-IDF lexical matching**, **ONNX CPU semantic matching**, and **Hybrid matching** (`40%` lexical / `60%` semantic default, plus `30/70`, `50/50`, `60/40` variants) on the same controlled synthetic dataset.
2. Verify that technical token fixes (`C++` vs `C#`, `.NET`, `Java` vs `JavaScript`, `Node.js`) and tokenizer-aware semantic chunking (`254` content tokens + `32` overlap tokens) behave as intended.
3. Measure controlled-vocabulary **Skill Extraction** precision, recall, F1, negation exclusion, and context classification (`positive`, `learning`, `required`, `preferred`, `not_required`, `ambiguous`).
4. Document concrete failure modes, runtime latency, and explicit limits (such as the 24-chunk document cap and pairwise TF-IDF comparability).

---

## 2. Dataset Composition & Labeling Methodology

- **Matching Benchmark** (`evaluation/benchmark_dataset.json`): **26 synthetic resume-job pairs** grouped across **6 target job descriptions** (`3` in `dev` split, `3` in `test` held-out split):
  - `dev` split: Backend Engineering (`4` pairs), Frontend Development (`4` pairs), AI/ML Engineering (`5` pairs).
  - `test` split: Data Engineering (`4` pairs), Cloud & DevOps (`5` pairs), Entry-Level SWE (`4` pairs).
  - Challenging cases included: technical token collisions (`C++`/`C#`/`.NET`, `Java`/`JavaScript`), synonyms/aliases (`k8s`, `Amazon Web Services`, `continuous integration`), negated skills, learning-only skills, optional vs mandatory JD skills, late-resume qualifications past 256 tokens (`ml_02_long_late`), high-keyword/weak-relevance (`ml_03_high_kw_weak`), and low-keyword/high-semantic (`fe_02_low_kw_semantic`).
- **Author-Defined Relevance Rubric**:
  - `3` — **Strong relevance:** meets core role requirements and domain experience.
  - `2` — **Partial relevance:** shares fundamentals or adjacent stack but lacks key requirements.
  - `1` — **Weak / tangential:** isolated keyword overlap, negated/learning-only mentions, or mismatched stack.
  - `0` — **Unrelated:** different domain and technical stack.
- **Skill Extraction Benchmark** (`evaluation/skill_benchmark.json`): **8 synthetic text cases** (`24` expected context labels, `5` expected negation/not-required exclusions) covering aliases, negation, learning contexts, job requirement priorities, and mixed/ambiguous mentions.

---

## 3. Scoring Formulas

### TF-IDF Lexical Similarity (`0–100`)
Uses `TfidfVectorizer(tokenizer=tokenize_technical, ngram_range=(1, 2))` on the `(resume, job)` pair and returns `round(clamp(cosine_similarity, 0, 1) * 100, 2)`.
- **Limitation:** Pairwise 2-document TF-IDF computes IDF weights from the vocabulary of that specific pair; scores have limited comparability across different job descriptions.

### ONNX Semantic Similarity (`0–100`)
Uses `sentence-transformers/all-MiniLM-L6-v2` (ONNX Runtime CPU, 384-d L2-normalized mean pooling). Documents exceeding `254` tokens (`256 - 2` special tokens `[CLS]`/`[SEP]`) are split into overlapping chunks (`32`-token overlap, capped at `24` chunks; if exceeded, `last_chunk_truncated` is flagged and surfaced in `score_explanation`).

Given resume chunk embeddings $R \in \mathbb{R}^{m \times d}$, job chunk embeddings $J \in \mathbb{R}^{n \times d}$, and clipped cosine matrix $S = \text{clip}(R J^\top, 0, 1)$:

$$\text{job\_coverage} = \frac{1}{n} \sum_{j=1}^{n} \max_{i} S_{ij}, \quad \text{resume\_relevance} = \frac{1}{m} \sum_{i=1}^{m} \max_{j} S_{ij}$$

$$\text{doc\_alignment} = \text{clip}\left(\cos(\bar{r}, \bar{j}), 0, 1\right)$$

$$\text{semantic\_score} = 100 \times \left(0.5 \cdot \text{job\_coverage} + 0.3 \cdot \text{doc\_alignment} + 0.2 \cdot \text{resume\_relevance}\right)$$

### Hybrid Matching (`0–100`)

$$\text{combined\_score} = \frac{w_{\text{tfidf}} \cdot \text{tfidf\_score} + w_{\text{sem}} \cdot \text{semantic\_score}}{w_{\text{tfidf}} + w_{\text{sem}}}$$

Default weights: $w_{\text{tfidf}} = 0.4$, $w_{\text{sem}} = 0.6$.

---

## 4. Matching Algorithm Comparison (Observed Results)

### Overall (26 pairs, 38 within-job ordered pairs)

| Scoring Variant | Spearman $\rho$ | Within-Job Pairwise Acc | Mean (`0`) | Mean (`1`) | Mean (`2`) | Mean (`3`) |
|---|---:|---:|---:|---:|---:|---:|
| `tfidf_only` | `+0.6438` | `29/38` (`76.3%`) | `0.00` | `12.35` | `5.99` | `17.75` |
| `semantic_only` | `+0.8033` | `34/38` (`89.5%`) | `15.74` | `44.07` | `49.77` | `67.12` |
| `hybrid_30_70` | `+0.7821` | `34/38` (`89.5%`) | `11.02` | `34.55` | `36.64` | `52.31` |
| **`hybrid_40_60_default`** | `+0.7559` | `33/38` (`86.8%`) | `9.44` | `31.38` | `32.26` | `47.37` |
| `hybrid_50_50` | `+0.7516` | `33/38` (`86.8%`) | `7.87` | `28.21` | `27.88` | `42.43` |
| `hybrid_60_40` | `+0.7339` | `32/38` (`84.2%`) | `6.30` | `25.04` | `23.50` | `37.50` |

### `dev` vs. Held-Out `test` Split

| Scoring Variant | `dev` $\rho$ | `dev` Pairwise | `test` $\rho$ | `test` Pairwise |
|---|---:|---:|---:|---:|
| `tfidf_only` | `+0.5678` | `66.7%` | `+0.7621` | `85.0%` |
| `semantic_only` | `+0.7816` | `88.9%` | `+0.8455` | `90.0%` |
| `hybrid_30_70` | `+0.7466` | `88.9%` | `+0.8455` | `90.0%` |
| **`hybrid_40_60_default`** | `+0.6941` | `83.3%` | `+0.8085` | `90.0%` |
| `hybrid_50_50` | `+0.6766` | `83.3%` | `+0.8085` | `90.0%` |
| `hybrid_60_40` | `+0.6766` | `83.3%` | `+0.7885` | `85.0%` |

### Default Weight Decision
We **retain the existing `40% lexical / 60% semantic` default weights**. On the held-out `test` split, `hybrid_40_60` matches `semantic_only` and `hybrid_30_70` (`90.0%` pairwise ordering accuracy) while keeping unrelated `0`-label mean scores low (`9.44` vs `15.74` for `semantic_only`) and preserving exact technical token sensitivity (`C++`, `.NET`, `k8s`).

### Technical Token Regression Checks (TF-IDF)
- `C++ systems developer` vs `C# backend developer`: **`11.23%`** (shared `"developer"` only; `c++` and `c#` remain distinct).
- `Enterprise .NET engineer` vs `Seeking .NET developer`: **`11.23%`** (`.net` matched) vs `Seeking Java developer`: **`0.00%`**.
- `Enterprise Java developer` vs `Frontend JavaScript developer`: **`11.23%`** (shared `"developer"` only; `java` and `javascript` remain distinct).

---

## 5. Skill Extraction Evaluation (`evaluation/skill_benchmark.json`)

| Metric | Result |
|---|---:|
| Skill Identification Precision | **`1.0000`** (`25/25`) |
| Skill Identification Recall | **`1.0000`** (`25/25`) |
| Skill Identification F1 | **`1.0000`** |
| Context Classification Accuracy | **`24/24`** (`100%`) |
| Negation / Not-Required Exclusion | **`5/5`** (`100%`) |

---

## 6. Failure Analysis & System Limitations

1. **Negation Blindness in Dense Embeddings (`de_03_negated_k8s`, `fe_04_negated`)**:
   - `"No experience with Python, SQL, PostgreSQL, Linux, or Docker data pipelines"` scored `63.78%` semantically (`48.0%` hybrid), ranking above a partial `SQLite` analyst (`29.53%` semantic). Both bag-of-words TF-IDF and `all-MiniLM-L6-v2` embeddings have weak polarity sensitivity; this is why `SkillExtractor` excludes negated skills from `matching_skills` and surfaces them separately.
2. **Buzzword-Stuffed Weak Resume vs. Long Resume (`ml_03_high_kw_weak` vs `ml_02_long_late`)**:
   - `ml_03` (`40.02%` hybrid) slightly outscored `ml_02` (`39.29%` hybrid) because 80% of `ml_02` is unrelated retail filler (which `doc_alignment` and `resume_relevance` intentionally penalize), whereas `ml_03` is a short single chunk packed with exact JD terms.
3. **Learning-Only Overlap (`swe_03_learning` vs `swe_02_partial`)**:
   - `"currently learning Python syntax and introductory SQL"` outscored `"Java console programs, Git"` (`36.17%` vs `32.99%` hybrid) because `Python` and `SQL` both appear in the Entry-Level JD. `SkillExtractor` tags these as `mention_context="learning"` rather than demonstrated experience.
4. **24-Chunk Cap & Negative Cosine Clamping**:
   - Documents exceeding 24 chunks (~5,300+ tokens) cap semantic encoding at 24 chunks and set `last_chunk_truncated=True`, appending an explicit notice in `score_explanation`. Negative centroid/chunk cosine similarities are clamped to `0.0` so scores remain in `[0, 100]`.
5. **Taxonomy & Clause-Level Negation Limits**:
   - `SkillExtractor` only recognizes skills in `DEFAULT_SKILL_TAXONOMY` and classifies negation within single clauses (`.` / `;` / `\n` boundaries); multi-sentence negations are not resolved.

---

## 7. Runtime Measurements (CPU)

- **ONNX Model Cold Load (`all-MiniLM-L6-v2`)**: `351.10 ms`
- **TF-IDF Mean Latency / Pair**: `2.27 ms`
- **ONNX Semantic Mean Latency / Pair**: `53.04 ms`

---

## 8. Reproducing the Evaluation

```powershell
.\.venv\Scripts\python.exe scripts\evaluate_models.py
```

Machine-readable results are written to `evaluation/results.json`.
