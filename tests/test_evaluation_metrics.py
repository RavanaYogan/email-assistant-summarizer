import pytest

from email_assistant.evaluation.metrics import (
    CategoryScore,
    accuracy,
    confusion_matrix,
    invalid_output_rate,
    macro_f1,
    mean_latency,
    p95_latency,
    per_category_scores,
)

EXPECTED_LABELS = ["IMPORTANT", "IMPORTANT", "WORK", "WORK", "SPAM", "PERSONAL"]
PREDICTED_LABELS = ["IMPORTANT", "WORK", "WORK", "INVALID", "SPAM", "PERSONAL"]


def test_accuracy_counts_exact_matches() -> None:
    assert accuracy(EXPECTED_LABELS, PREDICTED_LABELS) == pytest.approx(4 / 6)


def test_accuracy_of_empty_input_is_zero() -> None:
    assert accuracy([], []) == 0.0


def test_metrics_reject_length_mismatch() -> None:
    with pytest.raises(ValueError):
        accuracy(["WORK"], [])


def test_per_category_scores() -> None:
    scores = per_category_scores(EXPECTED_LABELS, PREDICTED_LABELS)

    assert scores["IMPORTANT"] == CategoryScore(
        precision=1.0, recall=0.5, f1=pytest.approx(2 / 3), support=2
    )
    assert scores["WORK"] == CategoryScore(precision=0.5, recall=0.5, f1=0.5, support=2)
    assert scores["SPAM"] == CategoryScore(precision=1.0, recall=1.0, f1=1.0, support=1)
    assert scores["PROMOTION"] == CategoryScore(precision=0.0, recall=0.0, f1=0.0, support=0)


def test_macro_f1_averages_observed_categories_only() -> None:
    assert macro_f1(EXPECTED_LABELS, PREDICTED_LABELS) == pytest.approx((2 / 3 + 0.5 + 1 + 1) / 4)


def test_macro_f1_counts_categories_that_were_only_predicted() -> None:
    assert macro_f1(["WORK", "WORK"], ["WORK", "SPAM"]) == pytest.approx((2 / 3 + 0.0) / 2)


def test_confusion_matrix_includes_invalid_column() -> None:
    matrix = confusion_matrix(EXPECTED_LABELS, PREDICTED_LABELS)

    assert matrix["IMPORTANT"] == {
        "IMPORTANT": 1,
        "WORK": 1,
        "PERSONAL": 0,
        "PROMOTION": 0,
        "SPAM": 0,
        "INVALID": 0,
    }
    assert matrix["WORK"]["INVALID"] == 1
    assert sum(matrix["PROMOTION"].values()) == 0
    assert sum(sum(row.values()) for row in matrix.values()) == len(EXPECTED_LABELS)


def test_invalid_output_rate() -> None:
    assert invalid_output_rate(PREDICTED_LABELS) == pytest.approx(1 / 6)
    assert invalid_output_rate([]) == 0.0


def test_mean_latency() -> None:
    assert mean_latency([1.0, 2.0, 3.0]) == pytest.approx(2.0)
    assert mean_latency([]) == 0.0


def test_p95_latency_uses_nearest_rank() -> None:
    assert p95_latency([float(second) for second in range(20, 0, -1)]) == 19.0
    assert p95_latency([float(second) for second in range(1, 11)]) == 10.0
    assert p95_latency([0.5]) == 0.5
    assert p95_latency([]) == 0.0
