"""NLP-based controlled-vocabulary skill extraction engine with context awareness."""

import re
import unicodedata
from collections import defaultdict
from dataclasses import dataclass
from enum import Enum
from typing import Sequence

from pydantic import BaseModel

from backend.app.ml.skill_taxonomy import DEFAULT_SKILL_TAXONOMY, SkillDefinition

_WHITESPACE_RE = re.compile(r"\s+")
_PUNCT_SPACING_RE = re.compile(r"\s*([,;:|()])\s*")

# Context classification patterns applied to the enclosing clause around a match.
_NOT_REQUIRED_RE = re.compile(
    r"\b(?:not\s+required|not\s+needed|not\s+necessary|no\s+[A-Za-z0-9_.+#/-]+\s+(?:required|needed)|optional\s*/\s*not\s+required)\b",
    re.IGNORECASE,
)
_NEGATED_BEFORE_RE = re.compile(
    r"\b(?:no\s+experience\s+(?:with|in)|no\s+prior\s+experience|no\s+knowledge\s+of|not\s+familiar\s+with|never\s+used|without|lack(?:ing|s)?|haven't\s+used|hasn't\s+used|don't\s+use|didn't\s+use|did\s+not\s+use|do\s+not\s+use|no)\b[^.;\n]{0,40}$",
    re.IGNORECASE,
)
_NEGATED_AFTER_RE = re.compile(
    r"^\s*(?:is|are|was|were)?\s*(?:not\s+used|not\s+applicable|never\s+used)\b",
    re.IGNORECASE,
)
_LEARNING_RE = re.compile(
    r"\b(?:currently\s+learning|learning|studying|exploring|beginner\s+in|novice\s+in|basic\s+(?:knowledge|exposure|familiarity)|limited\s+experience|introductory|coursework\s+in|getting\s+started\s+with)\b",
    re.IGNORECASE,
)
_PREFERRED_RE = re.compile(
    r"\b(?:preferred|nice\s+to\s+have|nice-to-have|bonus|a\s+plus|optional|desirable|desired|good\s+to\s+have)\b",
    re.IGNORECASE,
)
_REQUIRED_RE = re.compile(
    r"\b(?:required|must\s+have|mandatory|essential|strong\s+experience|proficient\s+in)\b",
    re.IGNORECASE,
)


class SkillContext(str, Enum):
    """Context classification for a detected skill mention."""

    POSITIVE = "positive"
    NEGATED = "negated"
    LEARNING = "learning"
    REQUIRED = "required"
    PREFERRED = "preferred"
    NOT_REQUIRED = "not_required"
    AMBIGUOUS = "ambiguous"


class ExtractedSkill(BaseModel):
    """Evidence-backed skill extraction record."""

    name: str
    category: str
    matched_text: list[str]
    occurrences: int
    pages: list[int]
    mention_context: str = SkillContext.POSITIVE.value
    evidence_snippets: list[str] = []


@dataclass(frozen=True)
class _CompiledPattern:
    """Internal compiled regex pattern mapped to a canonical skill."""

    canonical_name: str
    category: str
    pattern: re.Pattern[str]
    term_length: int


def preprocess_text(text: str) -> str:
    """Normalize unicode, whitespace, and surrounding punctuation while keeping technical tokens."""
    if not text:
        return ""
    normalized = unicodedata.normalize("NFKC", text)
    # Normalize common bullet/separator characters to spaces without stripping +, ., /, -
    normalized = normalized.replace("\u2022", " ").replace("\u00b7", " ")
    normalized = _PUNCT_SPACING_RE.sub(r" \1 ", normalized)
    normalized = _WHITESPACE_RE.sub(" ", normalized)
    return normalized.strip()


def _build_boundary_regex(term: str) -> re.Pattern[str]:
    """Build a case-insensitive, token-boundary-aware regex for a skill term."""
    escaped = re.escape(term)
    # Allow flexible whitespace between multi-word terms.
    escaped = escaped.replace(r"\ ", r"\s+")
    # Allow optional spaces around '/' in terms like CI/CD.
    escaped = escaped.replace(r"/", r"\s*/\s*")

    # Guard against partial alphanumeric/symbol matches (e.g., Java vs JavaScript, C vs C# / C++).
    left_guard = r"(?<![A-Za-z0-9_+#])"
    right_guard = r"(?![A-Za-z0-9_+#])"
    return re.compile(f"{left_guard}{escaped}{right_guard}", re.IGNORECASE)


def _extract_clause(text: str, start: int, end: int) -> tuple[str, str, str]:
    """Return (full_clause, before_match_in_clause, after_match_in_clause)."""
    clause_start = 0
    for sep in (".", ";", "\n"):
        idx = text.rfind(sep, 0, start)
        if idx != -1 and idx + 1 > clause_start:
            clause_start = idx + 1

    clause_end = len(text)
    for sep in (".", ";", "\n"):
        idx = text.find(sep, end)
        if idx != -1 and idx < clause_end:
            clause_end = idx

    before = text[clause_start:start]
    after = text[end:clause_end]
    clause = text[clause_start:clause_end].strip()
    return clause, before, after


def _extract_subclause(text: str, start: int, end: int) -> str:
    """Return the narrowest local sub-clause split on contrast conjunctions or commas."""
    sub_start = 0
    for sep in (".", ";", "\n", ","):
        idx = text.rfind(sep, 0, start)
        if idx != -1 and idx + 1 > sub_start:
            sub_start = idx + 1

    # Also split on contrast conjunctions before the match (e.g. "Python is required, but Redis is preferred").
    contrast_before = list(
        re.finditer(r"\b(?:but|though|although|however|while)\b", text[sub_start:start], re.IGNORECASE)
    )
    if contrast_before:
        sub_start += contrast_before[-1].end()

    sub_end = len(text)
    for sep in (".", ";", "\n", ","):
        idx = text.find(sep, end)
        if idx != -1 and idx < sub_end:
            sub_end = idx

    contrast_after = re.search(
        r"\b(?:but|though|although|however|while)\b", text[end:sub_end], re.IGNORECASE
    )
    if contrast_after:
        sub_end = end + contrast_after.start()

    return text[sub_start:sub_end].strip()


def _has_affirmative_required(scope: str) -> bool:
    """Return True if scope contains a required cue outside 'not required/needed/necessary'."""
    stripped = _NOT_REQUIRED_RE.sub(" ", scope)
    return bool(_REQUIRED_RE.search(stripped))


def _classify_mention_context(
    text: str,
    start: int,
    end: int,
    context_mode: str = "resume",
) -> tuple[SkillContext, str]:
    """Classify the local clause context of a skill mention conservatively."""
    clause, before, after = _extract_clause(text, start, end)

    if context_mode == "job":
        # Check narrow local sub-clause first so mixed clauses like
        # "Python is required, but Redis is preferred" classify each skill accurately.
        subclause = _extract_subclause(text, start, end)
        for scope in (subclause, clause):
            has_preferred = bool(_PREFERRED_RE.search(scope))
            has_not_required = bool(_NOT_REQUIRED_RE.search(scope))
            has_required = _has_affirmative_required(scope)

            if has_preferred and has_not_required:
                # e.g. "Redis and Kubernetes are preferred but not required" -> stay in comparison as PREFERRED
                return SkillContext.PREFERRED, clause[:160]
            if has_not_required and not has_required:
                # Look at full clause too in case "not required" and "preferred" were separated by a comma/conjunction
                # directly qualifying the same skill phrase (e.g. "optional, not required").
                if (
                    scope is subclause
                    and _PREFERRED_RE.search(clause)
                    and not _has_affirmative_required(clause)
                ):
                    return SkillContext.PREFERRED, clause[:160]
                return SkillContext.NOT_REQUIRED, clause[:160]
            if has_preferred and not has_required:
                return SkillContext.PREFERRED, clause[:160]
            if has_required and not has_preferred and not has_not_required:
                return SkillContext.REQUIRED, clause[:160]
            if has_required and has_preferred:
                # Mixed cues on the exact same scope without contrast separator -> treat conservatively as ambiguous
                return SkillContext.AMBIGUOUS, clause[:160]

        if _NEGATED_BEFORE_RE.search(before) or _NEGATED_AFTER_RE.search(after):
            return SkillContext.NEGATED, clause[:160]
        if _LEARNING_RE.search(clause):
            return SkillContext.LEARNING, clause[:160]
        return SkillContext.POSITIVE, clause[:160]

    if _NOT_REQUIRED_RE.search(clause):
        return SkillContext.NOT_REQUIRED, clause[:160]

    if _NEGATED_BEFORE_RE.search(before) or _NEGATED_AFTER_RE.search(after):
        return SkillContext.NEGATED, clause[:160]

    if _LEARNING_RE.search(clause):
        return SkillContext.LEARNING, clause[:160]

    return SkillContext.POSITIVE, clause[:160]


class SkillExtractor:
    """Extracts, normalizes, and categorizes skills from resume and job text."""

    def __init__(
        self,
        taxonomy: Sequence[SkillDefinition] = DEFAULT_SKILL_TAXONOMY,
    ) -> None:
        self._taxonomy = tuple(taxonomy)
        self._patterns: list[_CompiledPattern] = self._compile_taxonomy(self._taxonomy)

    @staticmethod
    def _compile_taxonomy(
        taxonomy: Sequence[SkillDefinition],
    ) -> list[_CompiledPattern]:
        """Compile all canonical names and aliases, ordered longest-first."""
        compiled: list[_CompiledPattern] = []
        for skill in taxonomy:
            terms = (skill.canonical_name, *skill.aliases)
            for term in terms:
                compiled.append(
                    _CompiledPattern(
                        canonical_name=skill.canonical_name,
                        category=skill.category,
                        pattern=_build_boundary_regex(term),
                        term_length=len(term),
                    )
                )
        compiled.sort(key=lambda item: item.term_length, reverse=True)
        return compiled

    def _find_matches_in_text(
        self,
        text: str,
        context_mode: str = "resume",
    ) -> list[tuple[str, str, str, SkillContext, str]]:
        """Return non-overlapping (canonical_name, category, matched_text, context, snippet) tuples."""
        cleaned = preprocess_text(text)
        if not cleaned:
            return []

        occupied_spans: list[tuple[int, int]] = []
        raw_matches: list[tuple[int, str, str, str, SkillContext, str]] = []

        for entry in self._patterns:
            for match in entry.pattern.finditer(cleaned):
                start, end = match.span()
                if any(
                    not (end <= occ_start or start >= occ_end)
                    for occ_start, occ_end in occupied_spans
                ):
                    continue
                occupied_spans.append((start, end))
                ctx, snippet = _classify_mention_context(
                    cleaned, start, end, context_mode=context_mode
                )
                raw_matches.append(
                    (
                        start,
                        entry.canonical_name,
                        entry.category,
                        match.group(0),
                        ctx,
                        snippet,
                    )
                )

        raw_matches.sort(key=lambda item: item[0])
        return [
            (name, cat, text_hit, ctx, snippet)
            for _, name, cat, text_hit, ctx, snippet in raw_matches
        ]

    @staticmethod
    def _resolve_aggregate_context(contexts: list[SkillContext]) -> SkillContext:
        """Resolve a dominant SkillContext across multiple mentions of one skill."""
        unique = set(contexts)
        if len(unique) == 1:
            return contexts[0]
        if unique == {SkillContext.PREFERRED, SkillContext.NOT_REQUIRED}:
            return SkillContext.PREFERRED
        if SkillContext.NEGATED in unique or SkillContext.NOT_REQUIRED in unique:
            return SkillContext.AMBIGUOUS
        if SkillContext.AMBIGUOUS in unique:
            return SkillContext.AMBIGUOUS
        if SkillContext.REQUIRED in unique and SkillContext.PREFERRED in unique:
            return SkillContext.REQUIRED
        if SkillContext.POSITIVE in unique and SkillContext.REQUIRED in unique:
            return SkillContext.REQUIRED
        if SkillContext.POSITIVE in unique and SkillContext.PREFERRED in unique:
            return SkillContext.PREFERRED
        if SkillContext.POSITIVE in unique and SkillContext.LEARNING in unique:
            return SkillContext.AMBIGUOUS
        return contexts[0]

    def analyze_mentions(
        self,
        text: str,
        context_mode: str = "resume",
    ) -> list[ExtractedSkill]:
        """Return all skill mentions including negated/not-required for inspection."""
        return self.extract_from_pages(
            [(None, text)],
            context_mode=context_mode,
            include_excluded=True,
        )

    def extract_from_text(
        self,
        text: str,
        context_mode: str = "resume",
        include_excluded: bool = False,
    ) -> list[ExtractedSkill]:
        """Extract deduplicated skills from plain text (no page numbers)."""
        return self.extract_from_pages(
            [(None, text)],
            context_mode=context_mode,
            include_excluded=include_excluded,
        )

    def extract_from_pages(
        self,
        pages: Sequence[tuple[int | None, str]],
        context_mode: str = "resume",
        include_excluded: bool = False,
    ) -> list[ExtractedSkill]:
        """Extract deduplicated, context-aware skills with occurrence counts and page numbers."""
        counts: dict[str, int] = defaultdict(int)
        categories: dict[str, str] = {}
        matched_variants: dict[str, list[str]] = defaultdict(list)
        page_numbers: dict[str, set[int]] = defaultdict(set)
        contexts_by_skill: dict[str, list[SkillContext]] = defaultdict(list)
        all_contexts_by_skill: dict[str, list[SkillContext]] = defaultdict(list)
        snippets_by_skill: dict[str, list[str]] = defaultdict(list)

        for page_num, page_text in pages:
            for canonical_name, category, matched_str, ctx, snippet in self._find_matches_in_text(
                page_text, context_mode=context_mode
            ):
                all_contexts_by_skill[canonical_name].append(ctx)
                if not include_excluded and ctx in (
                    SkillContext.NEGATED,
                    SkillContext.NOT_REQUIRED,
                ):
                    continue
                counts[canonical_name] += 1
                categories[canonical_name] = category
                contexts_by_skill[canonical_name].append(ctx)
                if matched_str not in matched_variants[canonical_name]:
                    matched_variants[canonical_name].append(matched_str)
                if snippet and snippet not in snippets_by_skill[canonical_name]:
                    if len(snippets_by_skill[canonical_name]) < 3:
                        snippets_by_skill[canonical_name].append(snippet)
                if page_num is not None:
                    page_numbers[canonical_name].add(page_num)

        results: list[ExtractedSkill] = [
            ExtractedSkill(
                name=name,
                category=categories[name],
                matched_text=matched_variants[name],
                occurrences=counts[name],
                pages=sorted(page_numbers[name]),
                mention_context=self._resolve_aggregate_context(
                    all_contexts_by_skill[name]
                ).value,
                evidence_snippets=snippets_by_skill[name],
            )
            for name in counts
        ]
        results.sort(key=lambda item: (-item.occurrences, item.name))
        return results
