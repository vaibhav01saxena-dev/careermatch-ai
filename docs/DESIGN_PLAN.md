# CareerMatch AI — Frontend Design Plan

**Status:** Design Planning Only (No production code modified)  
**Target Scope:** `frontend/` (React 19, TypeScript, Tailwind CSS v4, Vite, Lucide React, Recharts)  
**Inspiration:** Linear (precision & hierarchy), Notion (calm paper surfaces), Grammarly (document-first split critique), Vercel (restrained monochrome + single accent)

---

## 1. Critical Assessment of the Current Interface

The current frontend (`DashboardLayout.tsx`, `DashboardPage.tsx`, `NewAnalysisPage.tsx`, `MatchingResultsPage.tsx`, `ResumeLibraryPage.tsx`, `HistoryPage.tsx`, `SettingsPage.tsx`) is functionally solid and well-integrated with the FastAPI backend, but visually it reads as a generic AI SaaS template:

1. **Generic Visual Identity & Color Clichés**
   - Relies on a dark navy sidebar (`bg-slate-900`), indigo/violet active states (`bg-indigo-600`, `border-violet-600`), and `Sparkles` iconography—visual tropes common to boilerplate AI dashboards.
   - Heavy rounded cards with soft shadows and saturated pill badges create visual noise rather than editorial focus.

2. **Dashboard-First Instead of Document-First**
   - `DashboardPage.tsx` leads with a generic welcome banner, four equal-weight KPI cards (`StatCard.tsx`), and a Recharts `AreaChart` trend graph. For a resume intelligence tool, users rarely open the app to admire aggregate KPIs—they open it to **tailor a resume against a specific role** or **inspect a past critique**.
   - In `MatchingResultsPage.tsx`, the user's actual resume text (`extracted_text`) is absent from the results view. Skill gaps and bullet rewrites appear in isolated cards rather than anchored beside the document they critique.

3. **Permanent Sidebar Tax on Horizontal Space**
   - `DashboardLayout.tsx` reserves `256px` (`w-64`) on desktop for a 6-item navigation list. That permanent chrome steals horizontal room needed for side-by-side resume inspection, job description comparison, and readable tabular data.

4. **Badge & Card Repetition**
   - Skills, priorities, and statuses are rendered as repeated rounded pills inside nested bordered boxes, diluting visual hierarchy so everything looks equally urgent.

---

## 2. Proposed Product Identity

**Product Positioning:** A **quiet, evidence-driven resume intelligence workspace** built for engineers and technical candidates.

- **Editorial Paper Aesthetic:** Warm off-white surfaces in light mode and neutral charcoal surfaces in dark mode, paired with crisp `1px` hairline borders instead of heavy drop shadows.
- **Document-First Workflow:** The uploaded resume and target job description are first-class citizens—visible, scannable, and directly linked to extracted skills and bullet rewrites.
- **Restrained Telemetry:** Replace circular score rings and decorative gradients with compact horizontal breakdown bars, `tabular-nums` typography, and explicit evidence (`matched_text`, `original_bullet` vs. `suggested_bullet` diffs).
- **One Disciplined Accent:** Deep Forest Teal replaces indigo/violet, signaling clarity and precision without "AI magic" hype.

---

## 3. Colour Palette (Exact Values)

All colors are defined as CSS custom properties in `frontend/src/index.css` and mapped into Tailwind v4 `@theme` tokens.

### Light Mode (Warm Paper & Charcoal Ink)

| Token | Hex | Usage | Contrast Notes |
|---|---|---|---|
| `--bg-canvas` | `#FAF9F6` | Primary application background | Base canvas |
| `--bg-surface` | `#F3F1EC` | Secondary panels, table headers, subtle strips | Subtle step from canvas |
| `--bg-elevated` | `#FFFFFF` | Document sheet, active cards, modals, inputs | Crisp paper surface |
| `--border-subtle` | `#E6E4DD` | Default `1px` structural hairlines | Non-distracting divider |
| `--border-strong` | `#CFCBC0` | Input borders, hover dividers, active tabs | Clear interactive edge |
| `--text-primary` | `#18181B` | Headings, body copy, document text | `16.4:1` on `#FAF9F6` (AAA) |
| `--text-secondary` | `#52525B` | Metadata, helper text, table subheaders | `7.1:1` on `#FAF9F6` (AAA) |
| `--text-muted` | `#71717A` | Placeholders, timestamps, disabled labels | `4.6:1` on `#FFFFFF` (AA) |
| `--accent-primary` | `#0F5E54` | Primary CTA buttons, active nav indicator, focus ring | `7.4:1` with `#FFFFFF` text (AAA) |
| `--accent-hover` | `#0B473F` | Primary CTA hover state | `9.6:1` with `#FFFFFF` text |
| `--accent-tint` | `#EAF3F1` | Subtle active row fill, selected option background | Pair with `#0F5E54` text (`6.8:1`) |

### Dark Mode (Neutral Charcoal & Warm Bone Ink)

| Token | Hex | Usage | Contrast Notes |
|---|---|---|---|
| `--bg-canvas` | `#111110` | Primary application background | Low-glare neutral charcoal |
| `--bg-surface` | `#181816` | Secondary panels, table headers, top bar | Subtle elevation |
| `--bg-elevated` | `#1F1F1C` | Document sheet, modals, inputs | Clear surface separation |
| `--border-subtle` | `#2B2B27` | Default `1px` structural hairlines | Clean dark-mode division |
| `--border-strong` | `#3F3F39` | Input borders, hover dividers | Distinct control edge |
| `--text-primary` | `#F4F4F0` | Headings, body copy, document text | `16.8:1` on `#111110` (AAA) |
| `--text-secondary` | `#A1A1AA` | Metadata, table subheaders | `7.4:1` on `#111110` (AAA) |
| `--text-muted` | `#808088` | Timestamps, secondary labels | `4.7:1` on `#181816` (AA) |
| `--accent-primary` | `#2D9D8F` | Active nav underline, focus ring, primary links | `6.1:1` on `#111110` (AA Large / UI) |
| `--accent-button-bg` | `#1B7A6E` | Solid CTA fill in dark mode | `5.0:1` with `#FFFFFF` text (AA) |
| `--accent-hover` | `#229284` | Solid CTA hover in dark mode | `4.6:1` with `#FFFFFF` text (AA) |
| `--accent-tint` | `#142926` | Subtle active row fill, selected background | Pair with `#5EEAD4` or `#F4F4F0` |

### Semantic Status Tokens (Both Modes)

| Semantic State | Light Text / Bg / Border | Dark Text / Bg / Border | Usage |
|---|---|---|---|
| **Matched / Strong** | `#166534` / `#ECFDF5` / `#BBF7D0` | `#4ADE80` / `#10261A` / `#1E4631` | Matched skills, high score, `Semantic AI Ready` |
| **Partial / Caution** | `#9A3412` / `#FFF7ED` / `#FED7AA` | `#FBBF24` / `#281E0E` / `#4D3816` | Partial matches, `Lexical Mode`, medium priority |
| **Missing / Gap** | `#991B1B` / `#FEF2F2` / `#FECACA` | `#F87171` / `#2A1414` / `#522323` | High-priority missing skills, delete actions |
| **Neutral / Extra** | `#3F3F46` / `#F4F4F5` / `#E4E4E7` | `#D4D4D8` / `#242422` / `#383834` | Additional skills, secondary metadata |

---

## 4. Typography System

- **UI & Prose Sans:** `'Inter', -apple-system, BlinkMacSystemFont, 'Segoe UI', sans-serif`
- **Monospace (Metrics, Codes, Skill Diffs):** `'JetBrains Mono', ui-monospace, SFMono-Regular, Menlo, monospace`
- **Numeric Rule:** Apply `font-variant-numeric: tabular-nums` on all scores, percentages, dates, page counts, and table columns.

| Role | Size / Line Height | Weight | Tracking | Usage |
|---|---|---|---|---|
| **Page Title** | `22px / 28px` (`1.375rem`) | `600` | `-0.02em` | Top of each view (`Workspace`, `Analysis Results`, etc.) |
| **Section Heading** | `15px / 22px` (`0.9375rem`) | `600` | `-0.01em` | Panel headers, critique section titles |
| **Card / Row Title** | `14px / 20px` (`0.875rem`) | `500` | `0` | Table primary cell, bullet improvement heading |
| **Body / Document** | `14px / 22px` (`0.875rem`) | `400` | `0` | Resume extracted text, descriptions, recommendations |
| **Compact UI / Meta** | `12.5px / 18px` (`0.78125rem`) | `400–500` | `0` | Table metadata, secondary labels, nav links |
| **Micro Label** | `11px / 16px` (`0.6875rem`) | `600` | `0.04em` | Uppercase section eyebrows (`MATCHED`, `ORIGINAL`, `SUGGESTED`) |
| **Hero Score Metric** | `28px / 32px` (`1.75rem`) | `600` | `-0.02em` | Combined Match Score & Resume Quality Score (`tabular-nums`) |

---

## 5. Spacing & Surface System

- **Base Grid:** `4px` (`0.25rem`). All spacing uses multiples of `4px`: `4, 8, 12, 16, 20, 24, 32, 48`.
- **Container Widths:**
  - Standard views (`Workspace`, `Resume Library`, `History`): `max-w-[1240px]` centered with `px-4 sm:px-6 lg:px-8`.
  - Split-view (`MatchingResultsPage`, `NewAnalysisPage`): `max-w-[1440px]` centered so both panes have comfortable reading measure (`60–75ch` for the resume document).
  - Settings: `max-w-[760px]` centered single-column sheet.
- **Border Radius:**
  - Panels & document sheets: `8px` (`rounded-lg`)
  - Buttons, inputs, inline highlights, compact tags: `6px` (`rounded-md`)
  - Status dots: `9999px` (`rounded-full`)
- **Elevation:** Flat `1px solid var(--border-subtle)` by default. Reserve subtle shadow (`0 1px 2px rgba(0,0,0,0.05)`) strictly for dropdowns, modals (`ConfirmDialog`), and toast notifications.

---

## 6. Component Design Specifications

1. **Buttons**
   - **Primary:** Solid `--accent-primary` (`#0F5E54` light / `#1B7A6E` dark), white text, `h-9 px-3.5 text-[13px] font-medium rounded-md`.
   - **Secondary:** `--bg-elevated` fill, `1px solid var(--border-strong)`, `--text-primary`, hover `--bg-surface`.
   - **Ghost:** Transparent fill, `--text-secondary`, hover `--bg-surface` and `--text-primary`.
   - **Destructive:** Text `--text-primary` or `#991B1B` in `ConfirmDialog` confirm button (`#991B1B` fill, white text).

2. **Hairline Panel (`Panel` — evolved `Card.tsx`)**
   - Background `--bg-elevated`, `1px solid var(--border-subtle)`, `rounded-lg`, zero drop shadow.
   - Optional header strip (`px-4 py-3 border-b border-[var(--border-subtle)]`) with title on left and compact action/metric on right.

3. **Score Breakdown Strip (Replaces Circular Score Ring)**
   - Displays the hero `Combined Match Score` (`tabular-nums`, e.g., `78.4%`) alongside a crisp `8px`-tall segmented horizontal bar and three inline sub-metrics: `Semantic` (`all-MiniLM-L6-v2` / ONNX), `Lexical` (`TF-IDF`), and `Skill Coverage`.
   - Includes a subtle mode label (`Hybrid (TF-IDF + Semantic AI)` or `Lexical Mode`) without oversized gradient banners.

4. **Inline Document Viewer & Evidence Highlights (`DocumentViewerPane`)**
   - Renders `extracted_text` inside a clean paper container (`font-sans` or `font-mono` toggle, `leading-relaxed`, `max-w-[68ch]`).
   - **Strict Evidence Integrity:** Highlighting is applied **only** where exact substring evidence exists in `api.ts` responses:
     - `ExtractedSkill.matched_text` strings (case-insensitive exact token/phrase match).
     - `BulletImprovement.original_bullet` strings (verbatim substring match).
   - Never fabricate character offsets or highlight inferred sentences that lack verbatim backend evidence.
   - Clicking a skill in the critique pane or clicking "Locate in Resume" on a bullet card smoothly scrolls to and pulses the matching highlight in the left pane.

5. **Bullet Improvement Diff Card (`BulletDiffCard`)**
   - Inspired by code/editorial diffs:
     - Top strip: Reason / Impact note + optional subtle `"Placeholder metrics"` indicator when `uses_placeholder === true`.
     - `Original` block: muted `-` prefix, subtle warm/neutral tint, verbatim `original_bullet`.
     - `Suggested` block: `+` prefix, `--accent-tint` / matched green hairline left border, `suggested_bullet` + single `Copy` / `Copied` button.

6. **Restrained Skill Tokens (`SkillBadgeList`)**
   - Compact `22px`-tall inline chips (`px-2 py-0.5 text-[12px] rounded-md border`) with at most 3 visual states: Matched (subtle green), Missing High Priority (subtle red), Neutral/Additional (neutral surface). Avoid multi-badge clutter inside table rows—tables show plain text counts (`14 skills`) instead of 14 pill badges.

7. **Compact Ledger Tables (`ResumeLibraryPage`, `HistoryPage`, `WorkspacePage`)**
   - `44px` row height, `1px` bottom border, hover `--bg-surface`, single-line truncation with `tabular-nums` right-aligned numeric columns and clean inline text/icon actions (`Open Report`, `Use for Analysis`, `Delete`).

---

## 7. Navigation Architecture

### Evaluation: Permanent Sidebar vs. Top Utility Bar

| Criterion | Current Permanent Sidebar (`256px`) | Proposed Top Utility Bar (`52px`) |
|---|---|---|
| **Horizontal Viewport** | Consumes 256px continuously, squeezing split-view panes on `1280px`–`1440px` laptops. | Reclaims 100% horizontal width for Split-View Document + Critique inspection. |
| **Visual Identity** | Dark navy sidebar immediately signals generic B2B SaaS admin template. | Warm-paper / neutral top bar feels like a focused editorial/developer tool (Vercel/Linear). |
| **Nav Item Count** | Only 6 top-level items—far too few to justify a dedicated vertical rail. | 5–6 links fit comfortably in a single horizontal bar with zero wrapping. |

**Decision:** Replace the permanent sidebar with a **sticky `52px` Top Utility Bar** (`WorkspaceLayout.tsx`):
- **Left:** Minimal geometric CareerMatch AI mark + wordmark (`CareerMatch`), followed by horizontal text navigation links with a `2px` bottom `--accent-primary` indicator on the active route:
  - `Workspace` (`dashboard`)
  - `New Analysis` (`new-analysis`)
  - `Resumes` (`resumes`)
  - `History` (`history`)
  - `Settings` (`settings`)
  - *(Contextual `Results` link appears when an active analysis report is loaded in memory.)*
- **Right:**
  - Compact runtime status indicator: `8px` status dot + `Semantic AI Ready` (or `Lexical Mode`) linking to `Settings`.
  - Light / Dark theme toggle button (`Sun` / `Moon`, `32px x 32px`).
  - Quick primary CTA button `New Analysis` (hidden when already on `new-analysis`).
- **Mobile (`< 768px`):** Brand + status dot + Menu toggle button opening a clean full-width dropdown drawer.

---

## 8. Detailed Wireframes for All Six Screens

### Screen 1: Workspace (`dashboard` route)
Replaces the generic KPI + AreaChart dashboard with an actionable launchpad and recent ledger.

```text
+-----------------------------------------------------------------------------------+
| [CM] CareerMatch   Workspace  New Analysis  Resumes  History  Settings  (*) AI  O |
+-----------------------------------------------------------------------------------+
|                                                                                   |
|  Resume & Job Matching Overview                        [ + Start New Analysis ]   |
|  Workspace · 12 resumes · 28 analyses · 74.2% avg score                           |
|                                                                                   |
|  +- Quick Start ----------------------------------------------------------------+ |
|  |  Compare a resume against a job description to inspect skill gaps & rewrites | |
|  |  [ Upload PDF or Pick Existing Resume v ]   [ Paste Target JD -> ]  [ Go ]   | |
|  +------------------------------------------------------------------------------+ |
|                                                                                   |
|  Recent Analyses                                                    View all ->   |
|  +------------------------------------------------------------------------------+ |
|  | Role / Company              | Resume              | Score | Method  | Action | |
|  |-----------------------------+---------------------+-------+---------+--------| |
|  | Senior Backend Engineer     | alex_cv_2026.pdf    | 82.4% | Hybrid  | Open   | |
|  | ML Platform Engineer        | alex_cv_2026.pdf    | 71.0% | Hybrid  | Open   | |
|  | Staff Python Developer      | resume_v2.pdf       | 64.5% | Lexical | Open   | |
|  +------------------------------------------------------------------------------+ |
|                                                                                   |
|  Matching Score Trend (Collapsible / Compact Strip)   | Frequently Missing Skills |
|  [ Subtle 140px-tall hairline Recharts spark/line ]    | · Kubernetes (5)          |
|                                                       | · Terraform (4)           |
+-----------------------------------------------------------------------------------+
```

### Screen 2: New Analysis (`new-analysis` route)
Focused two-column intake preserving the deterministic 4-step workflow (`Resume -> Review Skills -> Job Details -> Run AI Match`) without heavy wizard chrome.

```text
+-----------------------------------------------------------------------------------+
|  New Analysis                                            Step 2 of 4: Job Details |
|  1. Resume  -->  2. Review Skills  -->  3. Job Details  -->  4. Run Match         |
+-----------------------------------------------------------------------------------+
|  LEFT COLUMN (58%)                       |  RIGHT COLUMN (42%)                    |
|  +- Target Job Description ------------+ |  +- Active Resume -------------------+ |
|  | Job Title                           | |  | alex_cv_2026.pdf · 2 pages        | |
|  | [ Senior Backend Engineer         ] | |  | Extracted Skills (18)             | |
|  |                                     | |  | [Python] [FastAPI] [PostgreSQL]   | |
|  | Company (optional)                  | |  | [Docker] [SQLAlchemy] ...         | |
|  | [ Acme Corp                       ] | |  +-----------------------------------+ |
|  |                                     | |                                        |
|  | Job Description                     | |  +- Readiness -----------------------+ |
|  | [ Paste full job description...   ] | |  | [x] Resume text extracted         | |
|  | [                                 ] | |  | [x] 18 skills identified          | |
|  | [                                 ] | |  | [ ] Job description analyzed      | |
|  |                                     | |  +-----------------------------------+ |
|  |        [ Analyze Job & Continue ]   | |                                        |
|  +-------------------------------------+ |                                        |
+-----------------------------------------------------------------------------------+
```

### Screen 3: Analysis Results — Split-View (`matching` route)
The signature workspace view: resume document on the left, structured match & improvement critique on the right.

```text
+-----------------------------------------------------------------------------------+
|  <- History   Senior Backend Engineer · alex_cv_2026.pdf      [ New Analysis ]    |
+-----------------------------------------------------------------------------------+
|  SCORE SUMMARY BAR                                                                |
|  Combined Match Score: 82.4%   [==================|------]  Hybrid (TF-IDF +      |
|  Semantic: 84.1% · Lexical: 78.2% · Skills: 14/18 matched   Semantic AI)          |
+-----------------------------------------------------------------------------------+
|  LEFT PANE (55% - Sticky Scroll)         |  RIGHT PANE (45% - Critique Inspector) |
|  +- Resume Document -------------------+ |  [ Match & Skill Gaps ]                |
|  | Highlight: (o) Skills  ( ) Bullets  | |  [ Resume Improvement & Roadmap ]      |
|  |-------------------------------------| |  ------------------------------------- |
|  | ALEX MERCER                         | |  HIGH PRIORITY GAPS (4)              |
|  | Senior Software Engineer            | |  [Kubernetes] [gRPC] [Redis] [Go]    |
|  |                                     | |                                        |
|  | EXPERIENCE                          | |  MATCHED SKILLS (14)                 |
|  | Acme Systems (2022–Present)         | |  [Python] [FastAPI] [PostgreSQL] ... |
|  | • Built ==FastAPI== microservices   | |                                        |
|  |   handling 12k req/s with ==Docker==| |  (Tab 2: Resume Improvement & Roadmap) |
|  | • Reduced query latency via ==SQL== | |  Resume Quality Score: 76/100          |
|  |   indexing and connection pooling.  | |  [ Generate Improvement Report ]       |
|  |                                     | |  BULLET POINT IMPROVEMENTS             |
|  | (Highlighted verbatim via           | |  - Original: Built FastAPI services... |
|  |  matched_text / original_bullet)    | |  + Suggested: Architected FastAPI...   |
|  |                                     | |    [ Locate ]  [ Copy ]              |
|  +-------------------------------------+ |  PERSONALIZED LEARNING ROADMAP         |
|                                          |  1. Kubernetes (High · 2–3 weeks)      |
+------------------------------------------+----------------------------------------+
```

### Screen 4: Resume Library (`resumes` route)

```text
+-----------------------------------------------------------------------------------+
|  Resume Library                                                [ + Upload New ]   |
|  Persisted PDF documents available for instant matching                           |
+-----------------------------------------------------------------------------------+
|  [ Search filename...                                          ]   Showing 1–8    |
|  +------------------------------------------------------------------------------+ |
|  | Filename            | Pages | Skills | Status    | Uploaded   | Actions      | |
|  |---------------------+-------+--------+-----------+------------+--------------| |
|  | alex_cv_2026.pdf    |     2 |     18 | Extracted | 2026-11-28 | Use · Delete | |
|  | ml_resume_v3.pdf    |     1 |     14 | Extracted | 2026-11-25 | Use · Delete | |
|  +------------------------------------------------------------------------------+ |
|  Empty state: "No Persisted Resumes Found" + [ Upload Resume ]                    |
+-----------------------------------------------------------------------------------+
```

### Screen 5: Analysis History (`history` route)

```text
+-----------------------------------------------------------------------------------+
|  Analysis History                                                                 |
|  Permanent log of resume-to-job evaluations                                       |
+-----------------------------------------------------------------------------------+
|  [ Search role, company, or resume... ]  [ All Methods v ]  [ Sort: Newest v ]    |
|  +------------------------------------------------------------------------------+ |
|  | Target Role / Company        | Resume           | Score | Method  | Actions  | |
|  |------------------------------+------------------+-------+---------+----------| |
|  | Senior Backend Engineer      | alex_cv_2026.pdf | 82.4% | Hybrid  | Open · X | |
|  | Data Platform Lead           | ml_resume_v3.pdf | 68.1% | Lexical | Open · X | |
|  +------------------------------------------------------------------------------+ |
+-----------------------------------------------------------------------------------+
```

### Screen 6: Settings (`settings` route)

```text
+-----------------------------------------------------------------------------------+
|  Settings (max-w-[760px] centered)                                                |
+-----------------------------------------------------------------------------------+
|  Appearance & Theme                                                               |
|  Surface Theme:   [ Light (Paper) ]   [ Dark (Charcoal) ]                         |
|                                                                                   |
|  Backend & AI Engine                                                              |
|  API Endpoint:    http://127.0.0.1:8000                              Connected    |
|  Semantic Model:  all-MiniLM-L6-v2 (ONNX Runtime CPU)                Ready        |
|  Fallback Mode:   TF-IDF Lexical Scoring                             Available    |
|                                                                                   |
|  Local Data & Privacy                                                             |
|  Resumes, extracted text, and analysis reports are stored locally in SQLite.      |
+-----------------------------------------------------------------------------------+
```

---

## 9. Desktop and Mobile Layout Specifications

| Breakpoint | Navigation | Split-View (`MatchingResultsPage` / `NewAnalysisPage`) | Tables (`Resumes` / `History`) |
|---|---|---|---|
| **Desktop (`>= 1280px`)** | Full `52px` top bar with inline links + status dot + CTA | Side-by-side (`55%` sticky left document pane `max-h-[calc(100vh-180px)] overflow-y-auto`, `45%` right inspector) | Full multi-column table with right-aligned `tabular-nums` |
| **Laptop (`1024px–1279px`)** | Full `52px` top bar (compact link spacing) | Side-by-side (`50% / 50%`) | Full table; secondary columns (`Pages`) slightly tighter |
| **Tablet (`640px–1023px`)** | Top bar with condensed links or slide-down menu | Stacked vertical panes with sticky segmented switcher (`Document` \| `Critique`) | Hide low-priority columns (`Pages`) or wrap metadata under title |
| **Mobile (`< 640px`)** | Compact `52px` header + hamburger drawer (`>= 44px` tap targets) | Segmented toggle (`Resume Document` \| `Analysis Critique`) so user never scrolls past a 900-word resume to reach scores | Card-list fallback rows with clear title, score, and full-width action buttons |

---

## 10. Existing Components: Retain, Modify, or Remove

| File | Decision | Rationale & Changes |
|---|---|---|
| `layouts/DashboardLayout.tsx` | **Modify / Rename** (`WorkspaceLayout.tsx` or keep path) | Replace permanent `w-64` dark-navy sidebar with `52px` sticky top utility bar + mobile drawer. |
| `components/Card.tsx` | **Modify** | Replace `shadow-sm` / indigo accents with flat `--bg-elevated` + `1px solid var(--border-subtle)` hairline panel. |
| `components/Badge.tsx` | **Modify** | Update variants (`success`, `warning`, `danger`, `neutral`, `accent`) to use muted semantic palette (`#0F5E54` instead of indigo). |
| `components/StatCard.tsx` | **Remove (from Dashboard)** | Replace 4-card KPI grid on `DashboardPage` with a compact single-line workspace summary strip. |
| `components/SkillBadgeList.tsx` | **Modify** | Restrained `22px` flat chips; add optional `onSkillClick(skillName)` callback to jump to highlights in `DocumentViewerPane`. |
| `components/ResumeImprovementPanel.tsx` | **Modify** | Upgrade bullet rewrites into `Original` (`-`) / `Suggested` (`+`) diff cards; add `"Locate"` button when `original_bullet` matches `extracted_text`. |
| `components/ConfirmDialog.tsx` | **Retain (Restyle)** | Keep focus-trapped accessible modal logic; update buttons/borders to paper/charcoal tokens. |
| `components/ToastContainer.tsx` | **Retain (Restyle)** | Keep toast queue logic; align border/background tokens. |
| `components/EmptyState.tsx` | **Retain (Restyle)** | Remove purple icon halos; use crisp neutral icon container. |
| `components/Skeleton.tsx` | **Retain (Restyle)** | Match `--bg-surface` shimmer colors for light/dark modes. |
| `components/ErrorBoundary.tsx` | **Retain** | Keep unchanged. |
| *New:* `components/DocumentViewerPane.tsx` | **Add** | Renders `extracted_text` with deterministic exact-substring highlights (`matched_text` / `original_bullet`) and scroll-to-match ref API. |
| *New:* `components/ScoreBreakdownStrip.tsx` | **Add** | Compact horizontal segmented bar + `tabular-nums` breakdown replacing the circular SVG score ring. |

---

## 11. Accessibility Considerations

1. **Color Contrast:** Every text/surface pair meets **WCAG 2.1 AA** (`>= 4.5:1` normal text, `>= 3:1` large text/UI components); primary body text on paper/charcoal exceeds **AAA (`> 16:1`)**.
2. **Non-Color Encoding:** Status indicators (`Semantic AI Ready`, `Matched`, `High Priority Gaps`, `Original` vs `Suggested`) pair color with explicit text labels, `+`/`-` prefixes, or Lucide icons—never color alone.
3. **Keyboard & Focus Management:**
   - Visible `2px solid var(--accent-primary)` focus ring with `2px` offset on all interactive elements (`:focus-visible`).
   - Top navigation uses `<nav aria-label="Primary">` with `aria-current="page"` on the active route.
   - `ConfirmDialog` traps focus and closes on `Escape`.
   - Split-view tabs (`Match & Skill Gaps`, `Resume Improvement & Roadmap`) use proper `role="tablist"`, `role="tab"`, `aria-selected`, and `role="tabpanel"`.
4. **Reduced Motion:** Respect `@media (prefers-reduced-motion: reduce)` for scroll-to-highlight transitions and drawer animations.
5. **Touch Targets:** Minimum `44px x 44px` hit areas on mobile nav triggers, table row actions, and tab buttons.

---

## 12. Frontend Implementation Plan & E2E Compatibility

### Phased Rollout (After User Approval)

1. **Phase 1 — Design Tokens & Typography (`frontend/src/index.css`, `index.html`)**
   - Define `:root` (light) and `.dark` (dark) CSS variables, `tabular-nums` utility, and `Inter` / `JetBrains Mono` font stack.
2. **Phase 2 — Navigation Shell & Core Primitives**
   - Refactor `DashboardLayout.tsx` to the `52px` top utility bar + mobile drawer.
   - Update `Card.tsx`, `Badge.tsx`, `ConfirmDialog.tsx`, `ToastContainer.tsx`, `EmptyState.tsx`, `Skeleton.tsx`.
3. **Phase 3 — Workspace & New Analysis**
   - Redesign `DashboardPage.tsx` as the document-first Workspace (retaining compact `Matching Score Trend` section).
   - Redesign `NewAnalysisPage.tsx` as the two-column intake with live skill preview.
4. **Phase 4 — Split-View Analysis Results**
   - Build `DocumentViewerPane.tsx` and `ScoreBreakdownStrip.tsx`.
   - Update `MatchingResultsPage.tsx` to fetch/use `extracted_text` (`GET /api/v1/resumes/{document_id}` when opening from History) and display the sticky split-view alongside `ResumeImprovementPanel.tsx`.
5. **Phase 5 — Library, History & Settings**
   - Refine `ResumeLibraryPage.tsx`, `HistoryPage.tsx`, and `SettingsPage.tsx` to the hairline ledger and `760px` settings sheet.
6. **Phase 6 — Automated Verification**
   - Run `npm run build` (`tsc -b && vite build`) and `npm run test:e2e` (Playwright) against the live FastAPI backend.

### Playwright E2E Selector Compatibility (`frontend/e2e/careermatch.spec.ts`)

To preserve 100% compatibility with existing end-to-end tests without weakening assertions, the redesigned UI **must retain** the following exact visible labels, headings, and button texts:

- Header / Status: `"Semantic AI Ready"`
- Navigation & Headings: `"Resume & Job Matching Overview"`, `"New Analysis"`, `"Resume Library"`, `"Analysis History"`, `"Matching Score Trend"`, `"Appearance & Theme"`, `"No Persisted Resumes Found"`
- New Analysis Flow Buttons: `"Continue to Job Details"`, `"Analyze Job & Continue"`, `"Run AI Matching"`
- Matching Results & Improvement Labels: `"Combined Match Score"`, `"Hybrid (TF-IDF + Semantic AI)"`, `"High Priority Gaps"`, `"Resume Improvement & Roadmap"`, `"Generate Improvement Report"`, `"Resume Quality Score"`, `"Bullet Point Improvements"`, `"Personalized Learning Roadmap"`, `"Copy"`, `"Copied"`
- Library & History Actions: `"Use for Analysis"`, `"Open Report"`
