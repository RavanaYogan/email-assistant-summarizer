import json
from pathlib import Path

import pytest

from email_assistant.evaluation.report import summarize_results, write_report
from email_assistant.evaluation.runner import ClassificationResult

RESULTS = [
    ClassificationResult("case-1", "WORK", "WORK", "WORK", 1.0),
    ClassificationResult("case-2", "SPAM", "PROMOTION", "PROMOTION", 2.0),
    ClassificationResult("case-3", "PERSONAL", "INVALID", "", 3.0, error_type="TimeoutError"),
]


def test_summarize_results() -> None:
    summary = summarize_results(RESULTS)

    assert summary.total_cases == 3
    assert summary.accuracy == pytest.approx(1 / 3)
    assert summary.invalid_output_rate == pytest.approx(1 / 3)
    assert summary.failed_call_count == 1
    assert summary.mean_latency_seconds == pytest.approx(2.0)
    assert summary.p95_latency_seconds == 3.0
    assert summary.misclassified_ids == ["case-2", "case-3"]
    assert summary.confusion_matrix["SPAM"]["PROMOTION"] == 1


def test_write_report_saves_json_and_markdown(tmp_path: Path) -> None:
    summary = summarize_results(RESULTS)
    output_dir = tmp_path / "benchmarks"

    json_path, markdown_path = write_report(
        summary, RESULTS, output_dir, "test-model", Path("cases.jsonl")
    )

    assert json_path.parent == output_dir
    json_report = json.loads(json_path.read_text(encoding="utf-8"))
    assert json_report["model"] == "test-model"
    assert json_report["summary"]["per_category"]["WORK"]["f1"] == 1.0
    assert [result["email_id"] for result in json_report["results"]] == [
        "case-1",
        "case-2",
        "case-3",
    ]

    markdown = markdown_path.read_text(encoding="utf-8")
    assert "| Accuracy | 0.333 |" in markdown
    assert "| Expected | IMPORTANT | WORK | PERSONAL | PROMOTION | SPAM | INVALID |" in markdown
    assert "| SPAM | 0 | 0 | 0 | 1 | 0 | 0 |" in markdown
    assert "| case-2 | SPAM | PROMOTION |" in markdown
    assert "| case-1 |" not in markdown
