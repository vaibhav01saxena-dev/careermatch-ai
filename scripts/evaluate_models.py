"""Reproducible evaluation script for CareerMatch AI matching and skill extraction."""

import json
import sys
import time
from collections import defaultdict
from pathlib import Path

from scipy.stats import spearmanr

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT) not in sys.path:
    sys.path.insert(0, str(ROOT))

from backend.app.core.config import get_settings
from backend.app.ml.matching_engine import combine_scores
from backend.app.ml.semantic_matcher import SemanticMatcher
from backend.app.ml.skill_extractor import SkillExtractor
from backend.app.ml.tfidf_matcher import compute_tfidf_similarity


def _pairwise_ordering_accuracy(
    pairs_for_job: list[dict],
    score_key: str,
) -> tuple[int, int, list[dict]]:
    """Compare all (higher_label, lower_label) pairs within the same job."""
    correct = 0
    total = 0
    errors: list[dict] = []
    for i, a in enumerate(pairs_for_job):
        for j, b in enumerate(pairs_for_job):
            if i == j or a["relevance_label"] <= b["relevance_label"]:
                continue
            total += 1
            if a[score_key] > b[score_key]:
                correct += 1
            else:
                errors.append(
                    {
                        "job_id": a["job_id"],
                        "higher_pair": a["pair_id"],
                        "higher_label": a["relevance_label"],
                        "higher_score": a[score_key],
                        "lower_pair": b["pair_id"],
                        "lower_label": b["relevance_label"],
                        "lower_score": b[score_key],
                    }
                )
    return correct, total, errors


def evaluate_matching(dataset: dict) -> dict:
    settings = get_settings()
    # Fresh uncached SemanticMatcher so we can measure cold load + warm per-pair latency.
    t_load_start = time.perf_counter()
    matcher = SemanticMatcher(
        model_name=settings.embedding_model_name,
        local_model_path=settings.embedding_local_path,
        model_cache_dir=settings.model_cache_dir,
        device=settings.embedding_device,
    )
    readiness = matcher.check_readiness()
    model_load_ms = round((time.perf_counter() - t_load_start) * 1000.0, 2)
    if not readiness.ready:
        raise RuntimeError(f"ONNX semantic model not ready: {readiness.message}")

    jobs_by_id = {j["job_id"]: j for j in dataset["jobs"]}
    weight_configs = [
        ("tfidf_only", 1.0, 0.0),
        ("semantic_only", 0.0, 1.0),
        ("hybrid_30_70", 0.3, 0.7),
        ("hybrid_40_60_default", 0.4, 0.6),
        ("hybrid_50_50", 0.5, 0.5),
        ("hybrid_60_40", 0.6, 0.4),
    ]

    scored_pairs: list[dict] = []
    tfidf_latencies_ms: list[float] = []
    semantic_latencies_ms: list[float] = []

    for pair in dataset["pairs"]:
        job = jobs_by_id[pair["job_id"]]
        t0 = time.perf_counter()
        tfidf_score = compute_tfidf_similarity(pair["resume_text"], job["description"])
        tfidf_latencies_ms.append((time.perf_counter() - t0) * 1000.0)

        t1 = time.perf_counter()
        semantic_score = matcher.compute_similarity(pair["resume_text"], job["description"])
        semantic_latencies_ms.append((time.perf_counter() - t1) * 1000.0)

        row = {
            "pair_id": pair["pair_id"],
            "job_id": pair["job_id"],
            "split": pair["split"],
            "role": job["role"],
            "relevance_label": pair["relevance_label"],
            "category": pair["category"],
            "tags": pair["tags"],
            "tfidf_only": tfidf_score,
            "semantic_only": semantic_score,
        }
        for name, w_lex, w_sem in weight_configs:
            if name in ("tfidf_only", "semantic_only"):
                continue
            row[name] = combine_scores(tfidf_score, semantic_score, w_lex, w_sem)
        scored_pairs.append(row)

    def summarize_subset(subset: list[dict]) -> dict:
        by_job: dict[str, list[dict]] = defaultdict(list)
        for item in subset:
            by_job[item["job_id"]].append(item)

        metrics: dict[str, dict] = {}
        labels_all = [p["relevance_label"] for p in subset]

        for name, _, _ in weight_configs:
            scores_all = [p[name] for p in subset]
            rho, _ = spearmanr(labels_all, scores_all)

            total_correct = 0
            total_pairs = 0
            all_errors: list[dict] = []
            for jid, j_pairs in by_job.items():
                c, t, errs = _pairwise_ordering_accuracy(j_pairs, name)
                total_correct += c
                total_pairs += t
                all_errors.extend(errs)

            means_by_label: dict[str, float] = {}
            for lbl in sorted({p["relevance_label"] for p in subset}):
                vals = [p[name] for p in subset if p["relevance_label"] == lbl]
                means_by_label[str(lbl)] = round(sum(vals) / len(vals), 2)

            metrics[name] = {
                "spearman_rho": round(float(rho), 4),
                "within_job_pairwise_accuracy": round(
                    (total_correct / total_pairs) if total_pairs else 0.0, 4
                ),
                "pairwise_correct": total_correct,
                "pairwise_total": total_pairs,
                "mean_by_label": means_by_label,
                "ranking_errors": all_errors,
            }
        return metrics

    tech_checks = {
        "cpp_vs_csharp_tfidf": compute_tfidf_similarity(
            "C++ systems developer", "C# backend developer"
        ),
        "dotnet_vs_dotnet_tfidf": compute_tfidf_similarity(
            "Enterprise .NET engineer", "Seeking .NET developer"
        ),
        "dotnet_vs_java_tfidf": compute_tfidf_similarity(
            "Enterprise .NET engineer", "Seeking Java developer"
        ),
        "java_vs_javascript_tfidf": compute_tfidf_similarity(
            "Enterprise Java developer", "Frontend JavaScript developer"
        ),
    }

    return {
        "dataset_size": len(scored_pairs),
        "num_jobs": len(jobs_by_id),
        "model_load_ms": model_load_ms,
        "latency_ms": {
            "tfidf_mean": round(sum(tfidf_latencies_ms) / len(tfidf_latencies_ms), 2),
            "semantic_mean": round(
                sum(semantic_latencies_ms) / len(semantic_latencies_ms), 2
            ),
            "semantic_p95": round(
                sorted(semantic_latencies_ms)[
                    min(len(semantic_latencies_ms) - 1, int(0.95 * len(semantic_latencies_ms)))
                ],
                2,
            ),
        },
        "overall_metrics": summarize_subset(scored_pairs),
        "dev_split_metrics": summarize_subset(
            [p for p in scored_pairs if p["split"] == "dev"]
        ),
        "test_split_metrics": summarize_subset(
            [p for p in scored_pairs if p["split"] == "test"]
        ),
        "technical_token_checks": tech_checks,
        "scored_pairs": scored_pairs,
    }


def evaluate_skills(skill_dataset: dict) -> dict:
    extractor = SkillExtractor()
    tp = fp = fn = 0
    context_correct = context_total = 0
    exclusion_correct = exclusion_total = 0
    case_results: list[dict] = []

    for case in skill_dataset["cases"]:
        extracted = extractor.extract_from_text(
            case["text"], context_mode=case["context_mode"]
        )
        predicted_map = {s.name: s for s in extracted}
        predicted_set = set(predicted_map.keys())
        expected_set = set(case["expected_skills"])

        case_tp = len(predicted_set & expected_set)
        case_fp = len(predicted_set - expected_set)
        case_fn = len(expected_set - predicted_set)
        tp += case_tp
        fp += case_fp
        fn += case_fn

        for skill_name, expected_ctx in case.get("expected_contexts", {}).items():
            context_total += 1
            if skill_name in predicted_map and predicted_map[skill_name].mention_context == expected_ctx:
                context_correct += 1

        for excl_skill in case.get("expected_excluded", []):
            exclusion_total += 1
            if excl_skill not in predicted_set:
                exclusion_correct += 1

        case_results.append(
            {
                "case_id": case["case_id"],
                "predicted": sorted(predicted_set),
                "expected": sorted(expected_set),
                "contexts": {k: v.mention_context for k, v in predicted_map.items()},
                "tp": case_tp,
                "fp": case_fp,
                "fn": case_fn,
            }
        )

    precision = tp / (tp + fp) if (tp + fp) else 0.0
    recall = tp / (tp + fn) if (tp + fn) else 0.0
    f1 = (2 * precision * recall / (precision + recall)) if (precision + recall) else 0.0

    return {
        "cases_evaluated": len(skill_dataset["cases"]),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "precision": round(precision, 4),
        "recall": round(recall, 4),
        "f1": round(f1, 4),
        "context_classification_accuracy": round(
            context_correct / context_total if context_total else 0.0, 4
        ),
        "context_correct": context_correct,
        "context_total": context_total,
        "negation_exclusion_accuracy": round(
            exclusion_correct / exclusion_total if exclusion_total else 0.0, 4
        ),
        "exclusion_correct": exclusion_correct,
        "exclusion_total": exclusion_total,
        "case_results": case_results,
    }


def main() -> None:
    eval_dir = ROOT / "evaluation"
    benchmark = json.loads((eval_dir / "benchmark_dataset.json").read_text(encoding="utf-8"))
    skill_bench = json.loads((eval_dir / "skill_benchmark.json").read_text(encoding="utf-8"))

    matching_results = evaluate_matching(benchmark)
    skill_results = evaluate_skills(skill_bench)

    output = {
        "matching": matching_results,
        "skill_extraction": skill_results,
    }
    out_path = eval_dir / "results.json"
    out_path.write_text(json.dumps(output, indent=2), encoding="utf-8")

    print("=== Matching Evaluation (26 synthetic pairs, 6 jobs) ===")
    for name, m in matching_results["overall_metrics"].items():
        print(
            f"  {name:22s} | rho={m['spearman_rho']:+.4f} | "
            f"pairwise={m['pairwise_correct']}/{m['pairwise_total']} ({m['within_job_pairwise_accuracy']:.1%}) | "
            f"means={m['mean_by_label']}"
        )
    print(f"Latency: TF-IDF={matching_results['latency_ms']['tfidf_mean']}ms, "
          f"ONNX={matching_results['latency_ms']['semantic_mean']}ms (load={matching_results['model_load_ms']}ms)")
    print(
        f"Skill Extraction: P={skill_results['precision']:.4f}, "
        f"R={skill_results['recall']:.4f}, F1={skill_results['f1']:.4f}, "
        f"Context={skill_results['context_correct']}/{skill_results['context_total']}, "
        f"NegationExcl={skill_results['exclusion_correct']}/{skill_results['exclusion_total']}"
    )
    print(f"Saved machine-readable results to {out_path}")


if __name__ == "__main__":
    main()
