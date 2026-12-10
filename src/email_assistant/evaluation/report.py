import json
import logging
from collections.abc import Sequence
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from pathlib import Path

from email_assistant.evaluation.categories import PREDICTED_LABELS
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
from email_assistant.evaluation.runner import ClassificationResult

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class BenchmarkSummary:
    total_cases: int
    accuracy: float
    macro_f1: float
    invalid_output_rate: float
    failed_call_count: int
    mean_latency_seconds: float
    p95_latency_seconds: float
    per_category: dict[str, CategoryScore]
    confusion_matrix: dict[str, dict[str, int]]
    misclassified_ids: list[str]


def summarize_results(results: Sequence[ClassificationResult]) -> BenchmarkSummary:
    expected_categories = [result.expected_category for result in results]
    predicted_categories = [result.predicted_category for result in results]
    latencies_seconds = [result.latency_seconds for result in results]
    return BenchmarkSummary(
        total_cases=len(results),
        accuracy=accuracy(expected_categories, predicted_categories),
        macro_f1=macro_f1(expected_categories, predicted_categories),
        invalid_output_rate=invalid_output_rate(predicted_categories),
        failed_call_count=sum(result.error_type is not None for result in results),
        mean_latency_seconds=mean_latency(latencies_seconds),
        p95_latency_seconds=p95_latency(latencies_seconds),
        per_category=per_category_scores(expected_categories, predicted_categories),
        confusion_matrix=confusion_matrix(expected_categories, predicted_categories),
        misclassified_ids=[
            result.email_id
            for result in results
            if result.predicted_category != result.expected_category
        ],
    )


def _render_markdown(
    summary: BenchmarkSummary,
    results: Sequence[ClassificationResult],
    model_name: str,
    dataset_path: Path,
    generated_at: str,
) -> str:
    lines = [
        "# Classification benchmark",
        "",
        f"- Generated: {generated_at}",
        f"- Model: {model_name}",
        f"- Dataset: {dataset_path}",
        f"- Cases: {summary.total_cases}",
        "",
        "## Overall",
        "",
        "| Metric | Value |",
        "| --- | --- |",
        f"| Accuracy | {summary.accuracy:.3f} |",
        f"| Macro F1 | {summary.macro_f1:.3f} |",
        f"| Invalid output rate | {summary.invalid_output_rate:.3f} |",
        f"| Failed calls | {summary.failed_call_count} |",
        f"| Mean latency (s) | {summary.mean_latency_seconds:.2f} |",
        f"| p95 latency (s) | {summary.p95_latency_seconds:.2f} |",
        "",
        "## Per category",
        "",
        "| Category | Precision | Recall | F1 | Support |",
        "| --- | --- | --- | --- | --- |",
    ]
    lines.extend(
        f"| {category} | {score.precision:.3f} | {score.recall:.3f} | {score.f1:.3f} | {score.support} |"
        for category, score in summary.per_category.items()
    )

    lines.extend(
        [
            "",
            "## Confusion matrix",
            "",
            "Rows are expected categories, columns are predicted labels.",
            "",
            "| Expected | " + " | ".join(PREDICTED_LABELS) + " |",
            "| --- " * (len(PREDICTED_LABELS) + 1) + "|",
        ]
    )
    lines.extend(
        f"| {expected_category} | " + " | ".join(str(count) for count in row.values()) + " |"
        for expected_category, row in summary.confusion_matrix.items()
    )

    lines.extend(["", "## Misclassified", ""])
    misclassified_results = [
        result for result in results if result.predicted_category != result.expected_category
    ]
    if misclassified_results:
        lines.extend(["| Id | Expected | Predicted |", "| --- | --- | --- |"])
        lines.extend(
            f"| {result.email_id} | {result.expected_category} | {result.predicted_category} |"
            for result in misclassified_results
        )
    else:
        lines.append("None.")
    return "\n".join(lines) + "\n"


def write_report(
    summary: BenchmarkSummary,
    results: Sequence[ClassificationResult],
    output_dir: Path,
    model_name: str,
    dataset_path: Path,
) -> tuple[Path, Path]:
    """Write a JSON report and a Markdown summary into output_dir and return both paths."""
    generated_at = datetime.now(UTC)
    generated_at_text = generated_at.isoformat(timespec="seconds")
    report_stem = f"classification_{generated_at:%Y%m%dT%H%M%SZ}"
    output_dir.mkdir(parents=True, exist_ok=True)

    json_report = {
        "generated_at": generated_at_text,
        "model": model_name,
        "dataset": str(dataset_path),
        "summary": asdict(summary),
        "results": [asdict(result) for result in results],
    }
    json_path = output_dir / f"{report_stem}.json"
    json_path.write_text(json.dumps(json_report, indent=2) + "\n", encoding="utf-8")

    markdown_path = output_dir / f"{report_stem}.md"
    markdown_path.write_text(
        _render_markdown(summary, results, model_name, dataset_path, generated_at_text),
        encoding="utf-8",
    )

    logger.info("Benchmark report saved to %s and %s", json_path, markdown_path)
    return json_path, markdown_path
