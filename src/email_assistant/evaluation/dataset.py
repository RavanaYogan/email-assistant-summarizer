import json
import logging
from dataclasses import dataclass
from pathlib import Path

from email_assistant.evaluation.categories import CATEGORIES
from email_assistant.models.email import EmailMessage
from email_assistant.models.exceptions import DatasetError

logger = logging.getLogger(__name__)

REQUIRED_FIELDS: tuple[str, ...] = ("id", "sender", "subject", "snippet", "expected_category")


@dataclass(frozen=True, slots=True)
class LabeledEmail:
    email: EmailMessage
    expected_category: str


def _parse_case(record: object, location: str) -> LabeledEmail:
    if not isinstance(record, dict):
        raise DatasetError(f"{location}: expected a JSON object")

    missing_fields = [field for field in REQUIRED_FIELDS if field not in record]
    if missing_fields:
        raise DatasetError(f"{location}: missing required fields: {', '.join(missing_fields)}")

    non_string_fields = [field for field in REQUIRED_FIELDS if not isinstance(record[field], str)]
    if non_string_fields:
        raise DatasetError(f"{location}: fields must be strings: {', '.join(non_string_fields)}")

    if not record["id"].strip():
        raise DatasetError(f"{location}: id must not be empty")

    expected_category = record["expected_category"]
    if expected_category not in CATEGORIES:
        raise DatasetError(
            f"{location}: unknown expected_category {expected_category!r}, "
            f"expected one of: {', '.join(CATEGORIES)}"
        )

    email = EmailMessage(
        id=record["id"],
        sender=record["sender"],
        subject=record["subject"],
        snippet=record["snippet"],
    )
    return LabeledEmail(email=email, expected_category=expected_category)


def load_dataset(dataset_path: Path) -> list[LabeledEmail]:
    """Load labeled emails from a JSONL file with one case per non-blank line.

    Raises DatasetError on bad JSON, missing fields, unknown categories or duplicate ids.
    """
    try:
        lines = dataset_path.read_text(encoding="utf-8-sig").split("\n")
    except OSError as exc:
        raise DatasetError(f"Cannot read dataset {dataset_path}: {exc}") from exc

    labeled_emails: list[LabeledEmail] = []
    seen_ids: set[str] = set()
    for line_number, line in enumerate(lines, start=1):
        if not line.strip():
            continue

        location = f"{dataset_path} line {line_number}"
        try:
            record = json.loads(line)
        except json.JSONDecodeError as exc:
            raise DatasetError(f"{location}: invalid JSON: {exc.msg}") from exc

        labeled_email = _parse_case(record, location)
        if labeled_email.email.id in seen_ids:
            raise DatasetError(f"{location}: duplicate id {labeled_email.email.id!r}")
        seen_ids.add(labeled_email.email.id)
        labeled_emails.append(labeled_email)

    if not labeled_emails:
        raise DatasetError(f"Dataset {dataset_path} contains no cases")

    logger.info("Loaded %s labeled emails from %s", len(labeled_emails), dataset_path)
    return labeled_emails
