import math
from collections.abc import Sequence
from dataclasses import dataclass
from statistics import fmean

from email_assistant.evaluation.categories import CATEGORIES, INVALID_CATEGORY, PREDICTED_LABELS


@dataclass(frozen=True, slots=True)
class CategoryScore:
    precision: float
    recall: float
    f1: float
    support: int


def _safe_ratio(numerator: float, denominator: float) -> float:
    return numerator / denominator if denominator else 0.0


def accuracy(expected: Sequence[str], predicted: Sequence[str]) -> float:
    correct_count = sum(
        expected_label == predicted_label
        for expected_label, predicted_label in zip(expected, predicted, strict=True)
    )
    return _safe_ratio(correct_count, len(expected))


def per_category_scores(
    expected: Sequence[str], predicted: Sequence[str]
) -> dict[str, CategoryScore]:
    """Precision, recall, F1 and support per category; a zero denominator scores 0.0."""
    label_pairs = list(zip(expected, predicted, strict=True))
    scores: dict[str, CategoryScore] = {}
    for category in CATEGORIES:
        true_positives = sum(
            expected_label == category and predicted_label == category
            for expected_label, predicted_label in label_pairs
        )
        predicted_count = sum(predicted_label == category for _, predicted_label in label_pairs)
        support = sum(expected_label == category for expected_label, _ in label_pairs)
        precision = _safe_ratio(true_positives, predicted_count)
        recall = _safe_ratio(true_positives, support)
        scores[category] = CategoryScore(
            precision=precision,
            recall=recall,
            f1=_safe_ratio(2 * precision * recall, precision + recall),
            support=support,
        )
    return scores


def macro_f1(expected: Sequence[str], predicted: Sequence[str]) -> float:
    """Unweighted mean F1 over the categories that occur in the expected or predicted labels."""
    observed_labels = set(expected) | set(predicted)
    scores = per_category_scores(expected, predicted)
    observed_f1_scores = [
        scores[category].f1 for category in CATEGORIES if category in observed_labels
    ]
    return fmean(observed_f1_scores) if observed_f1_scores else 0.0


def confusion_matrix(
    expected: Sequence[str], predicted: Sequence[str]
) -> dict[str, dict[str, int]]:
    """Case counts keyed by expected category (rows), then predicted label including INVALID."""
    matrix = {category: dict.fromkeys(PREDICTED_LABELS, 0) for category in CATEGORIES}
    for expected_label, predicted_label in zip(expected, predicted, strict=True):
        matrix[expected_label][predicted_label] += 1
    return matrix


def invalid_output_rate(predicted: Sequence[str]) -> float:
    return _safe_ratio(predicted.count(INVALID_CATEGORY), len(predicted))


def mean_latency(latencies_seconds: Sequence[float]) -> float:
    return fmean(latencies_seconds) if latencies_seconds else 0.0


def p95_latency(latencies_seconds: Sequence[float]) -> float:
    """95th percentile latency using the nearest-rank method, 0.0 when there are no samples."""
    if not latencies_seconds:
        return 0.0
    sorted_latencies = sorted(latencies_seconds)
    rank = math.ceil(95 * len(sorted_latencies) / 100)
    return sorted_latencies[rank - 1]
