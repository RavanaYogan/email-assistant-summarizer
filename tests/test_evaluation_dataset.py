import json
from collections import Counter
from pathlib import Path

import pytest

from email_assistant.evaluation.categories import CATEGORIES
from email_assistant.evaluation.dataset import load_dataset
from email_assistant.models.exceptions import DatasetError

BUNDLED_DATASET_PATH = (
    Path(__file__).resolve().parent.parent / "benchmarks" / "datasets" / "classification.jsonl"
)
RESERVED_DOMAIN_SUFFIXES = (".example.com", ".example.org", ".example.net")


def _valid_case(case_id: str = "case-1", expected_category: str = "WORK") -> dict[str, str]:
    return {
        "id": case_id,
        "sender": "Ana <ana@example.com>",
        "subject": "Standup moved",
        "snippet": "Standup is at 10 tomorrow.",
        "expected_category": expected_category,
    }


def _write_jsonl(dataset_path: Path, lines: list[str]) -> Path:
    dataset_path.write_text("\n".join(lines) + "\n", encoding="utf-8")
    return dataset_path


def test_load_dataset_reads_cases_and_skips_blank_lines(tmp_path: Path) -> None:
    dataset_path = _write_jsonl(
        tmp_path / "cases.jsonl",
        [
            json.dumps(_valid_case("case-1", "WORK")),
            "",
            json.dumps(_valid_case("case-2", "SPAM")),
        ],
    )

    labeled_emails = load_dataset(dataset_path)

    assert [labeled_email.email.id for labeled_email in labeled_emails] == ["case-1", "case-2"]
    assert labeled_emails[0].email.sender == "Ana <ana@example.com>"
    assert labeled_emails[1].expected_category == "SPAM"


@pytest.mark.parametrize("line_separator", ["\u2028", "\u2029", "\u0085"])
def test_load_dataset_keeps_unicode_line_separators_inside_strings(
    tmp_path: Path, line_separator: str
) -> None:
    case_with_separator = _valid_case()
    case_with_separator["snippet"] = f"Line one{line_separator}Line two"
    dataset_path = _write_jsonl(
        tmp_path / "cases.jsonl", [json.dumps(case_with_separator, ensure_ascii=False)]
    )

    [labeled_email] = load_dataset(dataset_path)

    assert labeled_email.email.snippet == f"Line one{line_separator}Line two"


def test_load_dataset_accepts_byte_order_mark_and_crlf(tmp_path: Path) -> None:
    dataset_path = tmp_path / "cases.jsonl"
    dataset_path.write_bytes(
        b"\xef\xbb\xbf"
        + "\r\n".join(
            [json.dumps(_valid_case("case-1")), json.dumps(_valid_case("case-2"))]
        ).encode("utf-8")
        + b"\r\n"
    )

    labeled_emails = load_dataset(dataset_path)

    assert [labeled_email.email.id for labeled_email in labeled_emails] == ["case-1", "case-2"]


def test_load_dataset_rejects_unknown_category(tmp_path: Path) -> None:
    dataset_path = _write_jsonl(
        tmp_path / "cases.jsonl", [json.dumps(_valid_case(expected_category="NEWSLETTER"))]
    )

    with pytest.raises(DatasetError, match="line 1: unknown expected_category 'NEWSLETTER'"):
        load_dataset(dataset_path)


def test_load_dataset_rejects_missing_field(tmp_path: Path) -> None:
    case_without_snippet = _valid_case()
    del case_without_snippet["snippet"]
    dataset_path = _write_jsonl(tmp_path / "cases.jsonl", [json.dumps(case_without_snippet)])

    with pytest.raises(DatasetError, match="line 1: missing required fields: snippet"):
        load_dataset(dataset_path)


@pytest.mark.parametrize(
    ("lines", "error_pattern"),
    [
        (["{not json"], "line 1: invalid JSON"),
        (['["a", "list"]'], "line 1: expected a JSON object"),
        ([json.dumps({**_valid_case(), "subject": 42})], "fields must be strings: subject"),
        ([json.dumps(_valid_case(case_id=" "))], "id must not be empty"),
        (
            [json.dumps(_valid_case("case-1")), json.dumps(_valid_case("case-1"))],
            "line 2: duplicate id 'case-1'",
        ),
        ([""], "contains no cases"),
    ],
)
def test_load_dataset_rejects_malformed_input(
    tmp_path: Path, lines: list[str], error_pattern: str
) -> None:
    dataset_path = _write_jsonl(tmp_path / "cases.jsonl", lines)

    with pytest.raises(DatasetError, match=error_pattern):
        load_dataset(dataset_path)


def test_load_dataset_rejects_missing_file(tmp_path: Path) -> None:
    with pytest.raises(DatasetError, match="Cannot read dataset"):
        load_dataset(tmp_path / "missing.jsonl")


def test_bundled_dataset_is_valid_and_synthetic() -> None:
    labeled_emails = load_dataset(BUNDLED_DATASET_PATH)

    category_counts = Counter(labeled_email.expected_category for labeled_email in labeled_emails)
    assert set(category_counts) == set(CATEGORIES)
    assert {labeled_email.expected_category for labeled_email in labeled_emails[:10]} == set(
        CATEGORIES
    )
    for labeled_email in labeled_emails:
        sender_domain = labeled_email.email.sender.rstrip(">").rsplit("@", 1)[1]
        assert f".{sender_domain}".endswith(RESERVED_DOMAIN_SUFFIXES), labeled_email.email.id
