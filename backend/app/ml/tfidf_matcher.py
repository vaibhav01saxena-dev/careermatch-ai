"""TF-IDF lexical similarity matcher for resume and job description text."""

import re

from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer

from backend.app.ml.skill_extractor import preprocess_text

# Match technical tokens while preserving leading dots (.NET), trailing/internal
# symbols (C++, C#, F#), dotted names (Node.js, ASP.NET), and slashes (CI/CD).
_TECHNICAL_TOKEN_RE = re.compile(
    r"(?<![A-Za-z0-9_.+#/-])(?:\.[A-Za-z0-9][A-Za-z0-9+#.-]*|[A-Za-z0-9][A-Za-z0-9+#./-]*)"
)


def tokenize_technical(text: str) -> list[str]:
    """Tokenize text while preserving technical punctuation (C++, C#, .NET, Node.js)."""
    if not text:
        return []
    cleaned = preprocess_text(text).lower()
    tokens: list[str] = []
    for raw in _TECHNICAL_TOKEN_RE.findall(cleaned):
        # Strip trailing sentence punctuation without harming C++, C#, or leading .NET
        token = raw.rstrip(".-/")
        if not token or token in ENGLISH_STOP_WORDS:
            continue
        tokens.append(token)
    return tokens


def preprocess_for_tfidf(text: str) -> str:
    """Normalize text for TF-IDF vectorization while keeping technical tokens."""
    return " ".join(tokenize_technical(text))


def compute_tfidf_similarity(resume_text: str, job_text: str) -> float:
    """Compute normalized TF-IDF cosine similarity on a 0 to 100 scale.

    Note on comparability:
        Pairwise 2-document TF-IDF computes IDF weights from the vocabulary of
        the specific resume and job description pair. As a result, scores are
        useful for inspecting lexical overlap within a pair, but have limited
        comparability across different job descriptions. This score does not
        represent a probability of getting hired.
    """
    clean_resume = preprocess_text(resume_text)
    clean_job = preprocess_text(job_text)
    if not clean_resume or not clean_job:
        return 0.0

    vectorizer = TfidfVectorizer(
        tokenizer=tokenize_technical,
        token_pattern=None,
        lowercase=False,
        ngram_range=(1, 2),
    )

    try:
        tfidf_matrix = vectorizer.fit_transform([clean_resume, clean_job])
    except ValueError:
        # Occurs when both documents contain only stop words or no valid tokens.
        return 0.0

    # TfidfVectorizer outputs L2-normalized rows by default, so dot product equals cosine similarity.
    similarity = float((tfidf_matrix[0] @ tfidf_matrix[1].T).toarray()[0, 0])
    clamped = max(0.0, min(1.0, similarity))
    return round(clamped * 100.0, 2)
