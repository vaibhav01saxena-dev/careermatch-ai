"""Intelligent Resume Improvement Engine using NLP, TF-IDF, and ONNX embeddings."""

import re
from collections import Counter

import numpy as np
from pydantic import BaseModel

from backend.app.core.config import Settings
from backend.app.ml.semantic_matcher import SemanticMatcher, SemanticModelLoadError
from backend.app.ml.skill_extractor import ExtractedSkill
from backend.app.ml.skill_gap_analyzer import (
    _LEARNING_GUIDE,
    SkillGapReport,
    SkillPriority,
    map_skill_to_gap_category,
)
from backend.app.ml.tfidf_matcher import compute_tfidf_similarity

_EMAIL_RE = re.compile(r"[A-Za-z0-9._%+-]+@[A-Za-z0-9.-]+\.[A-Za-z]{2,}")
_PHONE_RE = re.compile(r"(?:\+?\d{1,3}[\s.-]?)?(?:\(?\d{3}\)?[\s.-]?\d{3}[\s.-]?\d{4})")
_PROFILE_LINK_RE = re.compile(r"(?:linkedin\.com/in/|github\.com/)", re.IGNORECASE)

_SECTION_PATTERNS: dict[str, re.Pattern[str]] = {
    "summary": re.compile(r"\b(summary|professional\s+summary|profile|objective|about\s+me)\b", re.I),
    "education": re.compile(r"\b(education|academic|university|college|b\.?tech|b\.?s\.?|m\.?s\.?|bachelor|master)\b", re.I),
    "experience": re.compile(r"\b(experience|work\s+history|employment|career\s+history|internships?)\b", re.I),
    "projects": re.compile(r"\b(projects?|key\s+projects?|personal\s+projects?)\b", re.I),
    "skills": re.compile(r"\b(skills?|technical\s+skills?|core\s+competencies|technologies)\b", re.I),
    "certifications": re.compile(r"\b(certifications?|certificates?|licenses?|credentials)\b", re.I),
}

_STRONG_ACTION_VERBS: frozenset[str] = frozenset({
    "architected", "automated", "built", "created", "delivered", "designed",
    "developed", "engineered", "established", "executed", "implemented",
    "improved", "increased", "launched", "led", "mentored", "migrated",
    "optimized", "reduced", "refactored", "scaled", "spearheaded", "streamlined",
    "tested", "transformed",
})

_ASSIST_PHRASE_RE = re.compile(
    r"^(?:[-*•]\s*)?(?P<weak>helped\s+(?:with|to)?|assisted\s+(?:with|in)?|was\s+involved\s+in)\b\s*(?P<rest>.*)$",
    re.IGNORECASE,
)
_PARTICIPATION_PHRASE_RE = re.compile(
    r"^(?:[-*•]\s*)?(?P<weak>worked\s+on|did|made|tasked\s+with)\b\s*(?P<rest>.*)$",
    re.IGNORECASE,
)
_DUTY_PHRASE_RE = re.compile(
    r"^(?:[-*•]\s*)?(?P<weak>responsible\s+for|handled)\b\s*(?P<rest>.*)$",
    re.IGNORECASE,
)
_WEAK_PHRASE_RE = re.compile(
    r"^(?:[-*•]\s*)?(?P<weak>worked\s+on|helped\s+(?:with|to)?|responsible\s+for|assisted\s+(?:with|in)?|did|made|handled|was\s+involved\s+in|tasked\s+with)\b\s*(?P<rest>.*)$",
    re.IGNORECASE,
)

_NON_METRIC_PATTERNS: tuple[re.Pattern[str], ...] = (
    # Phone numbers (e.g. +1 555-123-4567, (555) 123-4567)
    _PHONE_RE,
    # Calendar dates & year ranges (e.g. 01/2025, 2024-05-01, Jan 2025, 2021 - 2024, 2024)
    re.compile(r"\b\d{1,2}/\d{1,2}/\d{2,4}\b"),
    re.compile(r"\b\d{1,2}/\d{4}\b"),
    re.compile(r"\b\d{4}-\d{2}-\d{2}\b"),
    re.compile(
        r"\b(?:jan|feb|mar|apr|may|jun|jul|aug|sep|sept|oct|nov|dec)[a-z]*\.?\s+\d{4}\b",
        re.IGNORECASE,
    ),
    re.compile(r"\b(?:19|20)\d{2}\s*[-–—]\s*(?:(?:19|20)\d{2}|present|current)\b", re.IGNORECASE),
    re.compile(r"\b(?:19|20)\d{2}\b"),
    # Software & library versions (e.g. v2.1.0, Python 3.13, React 18, HTTP/2, ES6, HTML5, CSS3)
    re.compile(r"\bv\d+(?:\.\d+){1,3}\b", re.IGNORECASE),
    re.compile(
        r"\b(?:python|node\.?js|node|react|next\.?js|angular|vue|django|flask|fastapi|java|c\+\+|c#|postgres(?:ql)?|mysql|redis|docker|kubernetes|ubuntu|windows|ios|android|typescript|sqlalchemy|onnx|http/?|es|html|css)\s*v?\d+(?:\.\d+)*\b",
        re.IGNORECASE,
    ),
)

_METRIC_MODIFIERS = (
    r"(?:daily|monthly|weekly|annual|yearly|active|concurrent|unique|total|production|"
    r"enterprise|internal|external|automated|core|new|avg\.?|average|peak|registered|"
    r"customer|client|backend|frontend|api|data|ml|cloud|unit|integration|e2e|end-to-end|"
    r"estimated|approx\.?|approximately|over|up\s+to|per-second|per-day)"
)

_METRIC_UNITS = (
    r"(?:users|customers|clients|subscribers|visitors|requests|req/s|req/sec|requests/day|"
    r"requests/sec|requests/s|requests/min|rps|qps|tps|rpm|transactions|events|records|"
    r"rows|documents|docs|files|queries|messages|jobs|tickets|deployments|builds|releases|"
    r"pipelines|repositories|repos|services|microservices|endpoints|apis|servers|nodes|"
    r"containers|clusters|models|datasets|features|tests|test\s+cases|engineers|developers|"
    r"team\s+members|teams|projects|applications|apps|products|accounts|orders|calls|"
    r"sessions|leads|pages|screens|components|ms|milliseconds|msec|secs?|seconds|mins?|"
    r"minutes|hrs?|hours|days|kb|mb|gb|tb|pb)"
)

_QUANTIFIABLE_RE = re.compile(
    rf"(?:"
    # Percentages and ranges: 35%, 99.9%, 15-25%, 20–30%
    rf"\b\d+(?:\.\d+)?(?:\s*[-–—]\s*\d+(?:\.\d+)?)?\s*%|"
    # Currency values & ranges: $50k, $1.2M, $12,000, $10k-$20k, €25k, £100k
    rf"[$€£]\s?\d+(?:,\d{{3}})*(?:\.\d+)?[kKmMbB]?\+?(?:\s*[-–—]\s*[$€£]?\s?\d+(?:,\d{{3}})*(?:\.\d+)?[kKmMbB]?\+?)?|"
    # Multipliers & ranges: 2x, 3.5x, 3x-5x
    rf"\b\d+(?:\.\d+)?[xX](?:\s*[-–—]\s*\d+(?:\.\d+)?[xX])?\b|"
    # Scale/throughput/latency counts with optional +, k/m/b suffix, range, and up to 2 modifiers:
    # e.g. "450+ daily requests", "10k+ monthly active users", "100-200 ms", "50000 requests per day"
    rf"\b\d+(?:,\d{{3}})*(?:\.\d+)?[kKmMbB]?\+?(?:\s*[-–—]\s*\d+(?:,\d{{3}})*(?:\.\d+)?[kKmMbB]?\+?)?"
    rf"(?:\s+{_METRIC_MODIFIERS}){{0,2}}\s+{_METRIC_UNITS}\b|"
    # Compact numeric latency seconds/ms: 2.5s, 120ms, 500GB
    rf"\b\d+(?:\.\d+)?\s*(?:ms|kb|mb|gb|tb|pb|rps|qps|tps|rpm)\b|"
    # Standalone compact throughput rate like "200/day" or "50/sec"
    rf"\b\d+(?:,\d{{3}})*\+?\s*/\s*(?:sec|second|min|minute|hr|hour|day|week|month|year)\b"
    rf")",
    re.IGNORECASE,
)

_NOT_REQUIRED_SENTENCE_RE = re.compile(
    r"\b(?:not\s+required|not\s+needed|not\s+necessary|optional\s*/\s*not\s+required)\b",
    re.IGNORECASE,
)
_OPTIONAL_SENTENCE_RE = re.compile(
    r"\b(?:preferred|nice\s+to\s+have|nice-to-have|bonus|optional|a\s+plus|good\s+to\s+have|desirable|not\s+required|not\s+needed|not\s+necessary)\b",
    re.IGNORECASE,
)
_CORE_REQUIRED_SENTENCE_RE = re.compile(
    r"\b(?:required|must\s+have|mandatory|essential|core\s+responsibility|responsibilities|you\s+will|will\s+design|will\s+build|will\s+lead)\b",
    re.IGNORECASE,
)


def _extract_quantifiable_metrics(text: str) -> list[str]:
    """Extract meaningful quantifiable achievement metrics while ignoring dates, phones, and versions."""
    if not text:
        return []
    sanitized = text
    for pattern in _NON_METRIC_PATTERNS:
        sanitized = pattern.sub(lambda m: " " * len(m.group(0)), sanitized)
    return [m.group(0).strip() for m in _QUANTIFIABLE_RE.finditer(sanitized)]

_STOPWORDS: frozenset[str] = frozenset({
    "the", "and", "for", "with", "that", "this", "from", "are", "was", "were",
    "have", "has", "had", "will", "can", "all", "not", "but", "our", "your",
    "using", "used", "into", "over", "across", "within", "including", "such",
})


class ScoreDimension(BaseModel):
    """Individual dimension in the transparent resume quality score."""

    dimension: str
    score: float
    weight: float
    weighted_contribution: float
    reason: str


class ImprovementRecommendation(BaseModel):
    """Actionable, evidence-backed resume improvement item."""

    priority: SkillPriority
    problem: str
    evidence: str
    why_it_matters: str
    suggested_action: str
    section: str


class BulletImprovement(BaseModel):
    """Side-by-side original and suggested resume bullet point."""

    original_bullet: str
    suggested_bullet: str
    reason: str
    uses_placeholder: bool


class LearningRoadmapItem(BaseModel):
    """Prioritized learning roadmap step for a missing job skill."""

    step_order: int
    skill: str
    priority: SkillPriority
    difficulty: str
    estimated_duration: str
    learning_objective: str
    practical_exercise: str
    mini_project: str


class ResumeImprovementData(BaseModel):
    """Complete structured output from the Resume Improvement Engine."""

    overall_quality_score: float
    score_breakdown: list[ScoreDimension]
    strengths: list[str]
    weaknesses: list[str]
    recommendations: list[ImprovementRecommendation]
    bullet_improvements: list[BulletImprovement]
    learning_roadmap: list[LearningRoadmapItem]
    scoring_methodology: str
    scoring_method: str


def _chunk_text(text: str, chunk_words: int = 180, overlap_words: int = 30) -> list[str]:
    """Split long text into overlapping word chunks so nothing is truncated."""
    words = text.split()
    if not words:
        return []
    if len(words) <= chunk_words:
        return [" ".join(words)]

    chunks: list[str] = []
    step = max(1, chunk_words - overlap_words)
    for start in range(0, len(words), step):
        segment = words[start : start + chunk_words]
        chunks.append(" ".join(segment))
        if start + chunk_words >= len(words):
            break
    return chunks


def _extract_candidate_bullets(resume_text: str) -> list[str]:
    """Extract bullet lines or experience-like lines for quality inspection."""
    lines = [line.strip() for line in resume_text.splitlines() if line.strip()]
    bullets: list[str] = []
    for line in lines:
        if line.startswith(("-", "*", "•")) or _WEAK_PHRASE_RE.match(line):
            cleaned = line.lstrip("-*• ").strip()
            if len(cleaned.split()) >= 4:
                bullets.append(cleaned)
    if not bullets:
        # Fallback: split sentences with >= 5 words excluding contact header lines.
        for sentence in re.split(r"[.;\n]+", resume_text):
            s = sentence.strip()
            if len(s.split()) >= 5 and not _EMAIL_RE.search(s):
                bullets.append(s)
    return bullets[:25]


def _rewrite_weak_bullet(bullet: str) -> BulletImprovement | None:
    """Detect a weak or unquantified bullet and propose a conservative, non-exaggerated rewrite.

    Preserves the candidate's original level of responsibility (e.g., participation or
    assistance is never upgraded to sole engineering ownership) and returns None when
    a factual improvement cannot be generated safely.
    """
    has_metric = bool(_extract_quantifiable_metrics(bullet))
    assist_match = _ASSIST_PHRASE_RE.match(bullet)
    part_match = _PARTICIPATION_PHRASE_RE.match(bullet)
    duty_match = _DUTY_PHRASE_RE.match(bullet)

    first_word = re.sub(r"[^a-zA-Z]", "", bullet.split()[0]).lower() if bullet.split() else ""
    has_strong_verb = first_word in _STRONG_ACTION_VERBS

    if has_strong_verb and has_metric:
        return None

    if assist_match:
        weak_phrase = assist_match.group("weak")
        rest = assist_match.group("rest").strip().rstrip(".")
        if len(rest.split()) < 2:
            return None
        suggested_core = f"Supported {rest}"
        reason = f"Replaces passive phrasing ('{weak_phrase}') while preserving collaborative scope."
    elif part_match:
        weak_phrase = part_match.group("weak")
        rest = part_match.group("rest").strip().rstrip(".")
        if len(rest.split()) < 2:
            return None
        suggested_core = f"Contributed to {rest}"
        reason = f"Replaces vague phrasing ('{weak_phrase}') without exaggerating project ownership."
    elif duty_match:
        weak_phrase = duty_match.group("weak")
        rest = duty_match.group("rest").strip().rstrip(".")
        if len(rest.split()) < 2:
            return None
        suggested_core = f"Maintained {rest}"
        reason = f"Replaces duty-style phrasing ('{weak_phrase}') while keeping original responsibility level."
    elif not has_strong_verb:
        # Preserve original wording when we cannot safely re-verb without guessing responsibility.
        suggested_core = bullet.rstrip(".")
        if has_metric:
            return None
        reason = "Lacks a measurable outcome; original phrasing preserved."
    else:
        suggested_core = bullet.rstrip(".")
        reason = "Includes an action verb but lacks a measurable outcome."

    uses_placeholder = not has_metric
    if uses_placeholder:
        suggested_bullet = (
            f"{suggested_core} [add measurable outcome (optional, requires confirmation), e.g., X% improvement or N users]."
        )
    else:
        suggested_bullet = f"{suggested_core}."

    return BulletImprovement(
        original_bullet=bullet,
        suggested_bullet=suggested_bullet,
        reason=reason,
        uses_placeholder=uses_placeholder,
    )


def _compute_chunked_relevance(
    resume_text: str,
    job_description: str | None,
    semantic_matcher: SemanticMatcher | None,
) -> tuple[float, str, list[str]]:
    """Compute experience relevance (0-100) via broad chunk coverage (hybrid or TF-IDF fallback).

    Uses mean-max bidirectional chunk coverage rather than a single max-chunk score so one
    matching passage cannot dominate overall relevance.
    """
    if not job_description or not job_description.strip():
        return 70.0, "lexical_only", []

    resume_chunks = _chunk_text(resume_text)
    if not resume_chunks:
        return 0.0, "lexical_only", []

    jd_chunks = _chunk_text(job_description)
    jd_sentences = [
        s.strip()
        for s in re.split(r"[.\n]+", job_description)
        if len(s.strip().split()) >= 5
        and not (
            _OPTIONAL_SENTENCE_RE.search(s)
            and not _CORE_REQUIRED_SENTENCE_RE.search(
                _NOT_REQUIRED_SENTENCE_RE.sub(" ", s)
            )
        )
    ][:10]

    # Broad lexical coverage across resume and JD chunks.
    tfidf_pair_scores = [
        [compute_tfidf_similarity(rc, jc) for jc in jd_chunks]
        for rc in resume_chunks
    ]
    if tfidf_pair_scores and jd_chunks:
        jd_lex_cov = sum(
            max(tfidf_pair_scores[r_i][j_i] for r_i in range(len(resume_chunks)))
            for j_i in range(len(jd_chunks))
        ) / len(jd_chunks)
        res_lex_cov = sum(max(row) for row in tfidf_pair_scores) / len(resume_chunks)
        lexical_relevance = round(0.6 * jd_lex_cov + 0.4 * res_lex_cov, 2)
    else:
        lexical_relevance = 0.0

    unaddressed: list[str] = []
    if semantic_matcher is not None:
        try:
            all_texts = resume_chunks + jd_chunks + jd_sentences
            embeddings = semantic_matcher.encode_texts(all_texts)

            r_embs = embeddings[: len(resume_chunks)]
            j_embs = embeddings[len(resume_chunks) : len(resume_chunks) + len(jd_chunks)]
            s_embs = embeddings[len(resume_chunks) + len(jd_chunks) :]

            sim_matrix = np.clip(np.matmul(r_embs, j_embs.T), 0.0, 1.0)
            if sim_matrix.size:
                jd_sem_cov = float(np.mean(np.max(sim_matrix, axis=0)))
                res_sem_cov = float(np.mean(np.max(sim_matrix, axis=1)))
                semantic_relevance = (0.6 * jd_sem_cov + 0.4 * res_sem_cov) * 100.0
            else:
                semantic_relevance = 0.0

            hybrid_relevance = round(
                max(0.0, min(100.0, 0.4 * lexical_relevance + 0.6 * semantic_relevance)),
                2,
            )

            for idx, sent in enumerate(jd_sentences):
                sent_sims = np.matmul(r_embs, s_embs[idx])
                if float(np.max(sent_sims)) < 0.35:
                    unaddressed.append(sent)

            return hybrid_relevance, "hybrid", unaddressed[:3]
        except Exception:
            pass

    for sent in jd_sentences:
        if compute_tfidf_similarity(resume_text, sent) < 12.0:
            unaddressed.append(sent)
    return lexical_relevance, "lexical_only", unaddressed[:3]


def _build_learning_roadmap(
    gap_report: SkillGapReport | None,
) -> list[LearningRoadmapItem]:
    """Generate a prioritized, non-fabricated learning roadmap for missing skills."""
    if gap_report is None or not gap_report.priority_details:
        return []

    roadmap: list[LearningRoadmapItem] = []
    for idx, detail in enumerate(gap_report.priority_details, start=1):
        category = map_skill_to_gap_category(detail.skill)
        topic, project = _LEARNING_GUIDE.get(
            detail.skill,
            (
                f"Core concepts and practical workflows for {detail.skill}",
                f"Build a small end-to-end sample project using {detail.skill}",
            ),
        )
        if detail.priority == SkillPriority.HIGH:
            duration = "Approx. 2-3 weeks (focused practice)"
            difficulty = "Intermediate" if category in {"AI / Machine Learning", "Cloud / DevOps"} else "Beginner-Intermediate"
        elif detail.priority == SkillPriority.MEDIUM:
            duration = "Approx. 1-2 weeks"
            difficulty = "Beginner-Intermediate"
        else:
            duration = "Approx. 3-7 days"
            difficulty = "Beginner"

        roadmap.append(
            LearningRoadmapItem(
                step_order=idx,
                skill=detail.skill,
                priority=detail.priority,
                difficulty=difficulty,
                estimated_duration=duration,
                learning_objective=f"Understand {topic.lower()} in the context of {category}.",
                practical_exercise=f"Complete a hands-on exercise covering: {topic}.",
                mini_project=project,
            )
        )
    return roadmap


def analyze_and_improve_resume(
    resume_text: str,
    resume_skills: list[ExtractedSkill],
    settings: Settings,
    job_description: str | None = None,
    job_title: str | None = None,
    gap_report: SkillGapReport | None = None,
    semantic_matcher: SemanticMatcher | None = None,
    job_skills: list[ExtractedSkill] | None = None,
) -> ResumeImprovementData:
    """Evaluate resume quality, compute transparent scores, and generate improvements."""
    cleaned_text = resume_text.strip()
    words = re.findall(r"[A-Za-z0-9+#.-]+", cleaned_text)
    word_count = len(words)

    # 1. Structure & Contact Completeness
    has_email = bool(_EMAIL_RE.search(cleaned_text))
    has_phone = bool(_PHONE_RE.search(cleaned_text))
    has_profile = bool(_PROFILE_LINK_RE.search(cleaned_text))
    found_sections = {
        name: bool(pattern.search(cleaned_text))
        for name, pattern in _SECTION_PATTERNS.items()
    }
    core_sections = ["summary", "education", "experience", "projects", "skills"]
    present_core = sum(1 for s in core_sections if found_sections[s])

    contact_score = (40.0 if has_email else 0.0) + (30.0 if has_phone else 0.0) + (30.0 if has_profile else 0.0)
    section_score = (present_core / len(core_sections)) * 100.0
    structure_score = round(0.4 * contact_score + 0.6 * section_score, 2)

    # 2. Skills Alignment (distinguish required/core skills from preferred/optional skills)
    preferred_names: set[str] = set()
    if job_skills:
        preferred_names = {
            s.name for s in job_skills if s.mention_context == "preferred"
        }
    elif gap_report is not None:
        preferred_names = {
            d.skill
            for d in gap_report.priority_details
            if "preferred/optional" in d.reason.lower()
        }

    skills_reason_extra = ""
    if gap_report is not None:
        all_job_skills = set(gap_report.matching_skills) | set(gap_report.missing_skills)
        core_job_skills = all_job_skills - preferred_names
        if all_job_skills:
            if core_job_skills:
                core_matched = len(set(gap_report.matching_skills) & core_job_skills)
                pref_total = len(preferred_names & all_job_skills)
                pref_matched = len(set(gap_report.matching_skills) & preferred_names)
                denom = len(core_job_skills) + 0.25 * pref_total
                numer = core_matched + 0.25 * pref_matched
                skills_score = round((numer / denom) * 100.0, 2)
                if pref_total > 0:
                    skills_reason_extra = (
                        f" Matched {core_matched}/{len(core_job_skills)} required/core "
                        f"and {pref_matched}/{pref_total} preferred/optional skills."
                    )
                else:
                    skills_reason_extra = (
                        f" Matched {core_matched}/{len(core_job_skills)} detected job skills."
                    )
            else:
                # Job only lists preferred/optional skills
                pref_matched = len(gap_report.matching_skills)
                skills_score = round((pref_matched / len(all_job_skills)) * 100.0, 2)
                skills_reason_extra = (
                    f" Matched {pref_matched}/{len(all_job_skills)} preferred/optional skills."
                )
        else:
            skills_score = min(100.0, round(len(resume_skills) * 12.5, 2))
    else:
        skills_score = min(100.0, round(len(resume_skills) * 12.5, 2))

    # 3. Experience Relevance (chunked ONNX semantic or TF-IDF fallback)
    relevance_score, scoring_method, unaddressed_responsibilities = _compute_chunked_relevance(
        resume_text=cleaned_text,
        job_description=job_description,
        semantic_matcher=semantic_matcher,
    )
    if not found_sections["experience"] and not found_sections["projects"]:
        relevance_score = round(relevance_score * 0.5, 2)

    # 4. Achievement Clarity (action verbs + quantifiable metrics)
    bullets = _extract_candidate_bullets(cleaned_text)
    strong_verb_hits = sum(
        1 for w in words if w.lower() in _STRONG_ACTION_VERBS
    )
    metric_hits = len(_extract_quantifiable_metrics(cleaned_text))
    verb_score = min(100.0, strong_verb_hits * 20.0)
    metric_score = min(100.0, metric_hits * 25.0)
    achievement_score = round(0.5 * verb_score + 0.5 * metric_score, 2)

    # 5. Readability & Basic ATS Structural Indicators
    lower_tokens = [
        w.lower() for w in words if len(w) > 3 and w.lower() not in _STOPWORDS
    ]
    token_counts = Counter(lower_tokens)
    repeated_keywords = [
        word for word, cnt in token_counts.items() if cnt >= 6 and word_count > 60
    ]
    length_score = (
        100.0
        if 150 <= word_count <= 1200
        else 65.0
        if 60 <= word_count < 150 or 1200 < word_count <= 1800
        else 30.0
        if word_count > 0
        else 0.0
    )
    extractability_score = 100.0 if word_count >= 20 else (20.0 if word_count > 0 else 0.0)
    repetition_penalty = min(30.0, len(repeated_keywords) * 10.0)
    readability_score = round(
        max(0.0, 0.6 * length_score + 0.4 * extractability_score - repetition_penalty),
        2,
    )

    # Weighted Overall Quality Score
    weights = {
        "Structure & Completeness": (structure_score, settings.quality_weight_structure, f"Detected {present_core}/5 core sections and {'complete' if contact_score >= 70 else 'partial'} contact details."),
        "Skills Alignment": (skills_score, settings.quality_weight_skills, f"Based on {len(resume_skills)} detected skills" + (f" vs {job_title or 'target job'}." + skills_reason_extra if gap_report else ".")),
        "Experience Relevance": (relevance_score, settings.quality_weight_experience, f"Evaluated via {'chunked semantic + lexical' if scoring_method == 'hybrid' else 'chunked TF-IDF lexical'} alignment."),
        "Achievement Clarity": (achievement_score, settings.quality_weight_achievements, f"Found {strong_verb_hits} strong action verb{'' if strong_verb_hits == 1 else 's'} and {metric_hits} quantifiable metric{'' if metric_hits == 1 else 's'}."),
        "Readability & Formatting": (readability_score, settings.quality_weight_readability, f"Word count: {word_count}; basic extractability and keyword repetition check."),
    }

    total_w = sum(w for _, w, _ in weights.values())
    breakdown: list[ScoreDimension] = []
    overall_score = 0.0
    for dim_name, (dim_score, dim_weight, dim_reason) in weights.items():
        norm_w = dim_weight / total_w if total_w > 0 else 0.2
        contrib = round(dim_score * norm_w, 2)
        overall_score += contrib
        breakdown.append(
            ScoreDimension(
                dimension=dim_name,
                score=dim_score,
                weight=round(norm_w, 2),
                weighted_contribution=contrib,
                reason=dim_reason,
            )
        )
    overall_score = round(max(0.0, min(100.0, overall_score)), 2)

    # Strengths & Weaknesses
    strengths: list[str] = []
    weaknesses: list[str] = []
    if has_email and (has_phone or has_profile):
        strengths.append("Contact information is present for recruiter follow-up.")
    else:
        weaknesses.append("Incomplete contact information (missing email, phone, or profile link).")

    if present_core >= 4:
        strengths.append(f"Well-structured resume with {present_core}/5 core sections detected.")
    else:
        missing_secs = [s.title() for s in core_sections if not found_sections[s]]
        weaknesses.append(f"Missing core resume sections: {', '.join(missing_secs)}.")

    if strong_verb_hits >= 3:
        strengths.append(f"Uses {strong_verb_hits} strong action verbs across descriptions.")
    else:
        weaknesses.append("Limited use of strong action verbs in experience or project bullets.")

    if metric_hits >= 2:
        strengths.append(f"Includes {metric_hits} quantifiable achievement indicators.")
    elif metric_hits == 1:
        strengths.append("Includes 1 quantifiable achievement indicator.")
        weaknesses.append("Only 1 quantifiable metric detected; adding verified metrics to additional bullets would strengthen evidence of impact.")
    else:
        weaknesses.append("No quantifiable metrics detected (%, $, scale, or latency improvements).")

    if repeated_keywords:
        weaknesses.append(f"Excessive repetition of keywords: {', '.join(repeated_keywords[:5])}.")

    # Prioritized Recommendations
    recommendations: list[ImprovementRecommendation] = []
    if not has_email:
        recommendations.append(
            ImprovementRecommendation(
                priority=SkillPriority.HIGH,
                problem="Missing email address",
                evidence="No email pattern detected in extracted resume text.",
                why_it_matters="Recruiters and ATS parsers rely on a clear email address for candidate contact.",
                suggested_action="Add a professional email address in the header section.",
                section="Header / Contact",
            )
        )
    missing_secs = [s.title() for s in core_sections if not found_sections[s]]
    if missing_secs:
        recommendations.append(
            ImprovementRecommendation(
                priority=SkillPriority.HIGH if "Experience" in missing_secs or "Skills" in missing_secs else SkillPriority.MEDIUM,
                problem=f"Missing standard resume sections: {', '.join(missing_secs)}",
                evidence=f"Section headings for {', '.join(missing_secs)} were not detected.",
                why_it_matters="Clear section headings improve readability and basic ATS parsing reliability.",
                suggested_action=f"Add clearly labeled {', '.join(missing_secs)} section(s) with concise bullet points.",
                section=", ".join(missing_secs),
            )
        )
    if metric_hits < 2:
        recommendations.append(
            ImprovementRecommendation(
                priority=SkillPriority.HIGH,
                problem="Insufficient quantifiable achievements",
                evidence=f"Detected {metric_hits} measurable metric{'' if metric_hits == 1 else 's'} across {word_count} words.",
                why_it_matters="Quantified outcomes demonstrate concrete engineering impact rather than generic duties.",
                suggested_action="Add verified metrics (e.g., latency reduction, test coverage %, or user scale) to key bullets.",
                section="Experience / Projects",
            )
        )
    if gap_report and gap_report.missing_skills:
        high_missing = gap_report.priority_classification.get(SkillPriority.HIGH.value, [])
        if high_missing:
            recommendations.append(
                ImprovementRecommendation(
                    priority=SkillPriority.HIGH,
                    problem=f"Missing high-priority job skills: {', '.join(high_missing)}",
                    evidence=f"Required or repeated in '{job_title or 'target job'}' description but absent from resume.",
                    why_it_matters="Closing core skill gaps improves technical alignment with the target role.",
                    suggested_action="Learn these skills or highlight any genuine, unlisted experience using them.",
                    section="Skills / Projects",
                )
            )
    if unaddressed_responsibilities:
        recommendations.append(
            ImprovementRecommendation(
                priority=SkillPriority.MEDIUM,
                problem="Job responsibilities not clearly reflected in resume",
                evidence=f"Low alignment with JD statement: \"{unaddressed_responsibilities[0][:140]}\"",
                why_it_matters="Aligning project bullets with core job responsibilities helps reviewers see direct relevance.",
                suggested_action="If you have relevant experience, explicitly describe it in your Experience or Projects bullets.",
                section="Experience / Projects",
            )
        )
    single_mention_skills = [s.name for s in resume_skills if s.occurrences == 1][:4]
    if single_mention_skills and found_sections["experience"]:
        recommendations.append(
            ImprovementRecommendation(
                priority=SkillPriority.LOW,
                problem="Relevant skills appear only once",
                evidence=f"Skills mentioned once: {', '.join(single_mention_skills)}.",
                why_it_matters="Demonstrating skills inside project/experience bullets carries more weight than listing them once.",
                suggested_action="Reference these technologies in the bullets where you actually applied them.",
                section="Experience / Projects",
            )
        )

    # Bullet Improvements (max 6)
    bullet_improvements: list[BulletImprovement] = []
    for bullet in bullets:
        improved = _rewrite_weak_bullet(bullet)
        if improved is not None:
            bullet_improvements.append(improved)
        if len(bullet_improvements) >= 6:
            break

    # Learning Roadmap
    roadmap = _build_learning_roadmap(gap_report)

    methodology = (
        "Heuristic resume quality score (0-100) is a weighted sum of Structure & Completeness "
        f"({settings.quality_weight_structure:.0%}), Skills Alignment ({settings.quality_weight_skills:.0%}), "
        f"Experience Relevance ({settings.quality_weight_experience:.0%}), Achievement Clarity "
        f"({settings.quality_weight_achievements:.0%}), and Readability & Formatting "
        f"({settings.quality_weight_readability:.0%}). These heuristic indicators have limited "
        "comparability across different jobs, are separate from job matching scores, and do not "
        "guarantee ATS compatibility or predict hiring outcomes."
    )

    return ResumeImprovementData(
        overall_quality_score=overall_score,
        score_breakdown=breakdown,
        strengths=strengths,
        weaknesses=weaknesses,
        recommendations=recommendations,
        bullet_improvements=bullet_improvements,
        learning_roadmap=roadmap,
        scoring_methodology=methodology,
        scoring_method=scoring_method,
    )
