"""Combined weighted matching score calculation."""


def combine_scores(
    tfidf_score: float,
    semantic_score: float,
    tfidf_weight: float = 0.4,
    semantic_weight: float = 0.6,
) -> float:
    """Compute a configurable weighted average of TF-IDF and semantic scores.

    Calculation:
        combined = (tfidf_score * tfidf_weight + semantic_score * semantic_weight)
                   / (tfidf_weight + semantic_weight)

    Weights are configurable heuristics reflecting relative emphasis on lexical
    keyword overlap versus semantic similarity; they do not represent a
    scientifically optimal formula or predict hiring outcomes.
    """
    if tfidf_weight < 0 or semantic_weight < 0:
        raise ValueError("Matching weights must be non-negative.")

    total_weight = tfidf_weight + semantic_weight
    if total_weight <= 0:
        raise ValueError("Sum of matching weights must be greater than zero.")

    weighted = (tfidf_score * tfidf_weight + semantic_score * semantic_weight) / total_weight
    clamped = max(0.0, min(100.0, weighted))
    return round(clamped, 2)
