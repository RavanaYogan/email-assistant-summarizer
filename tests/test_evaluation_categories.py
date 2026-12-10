import pytest

from email_assistant.evaluation.categories import INVALID_CATEGORY, parse_category


@pytest.mark.parametrize(
    ("raw_output", "expected_category"),
    [
        ("WORK", "WORK"),
        ("  spam\n", "SPAM"),
        ("**PROMOTION**", "PROMOTION"),
        ("`Important`", "IMPORTANT"),
        ('"PERSONAL"', "PERSONAL"),
        ("Personal.", "PERSONAL"),
        ("Category: WORK", "WORK"),
        ("**Category:** SPAM", "SPAM"),
        ("_WORK_", "WORK"),
        ("__SPAM__", "SPAM"),
        ("\u201cPERSONAL\u201d", "PERSONAL"),
        ("\u2018Promotion\u2019", "PROMOTION"),
    ],
)
def test_parse_category_accepts_clean_labels(raw_output: str, expected_category: str) -> None:
    assert parse_category(raw_output) == expected_category


@pytest.mark.parametrize(
    "raw_output",
    [
        "",
        "   ",
        "INVALID",
        "NEWSLETTER",
        "WORK or IMPORTANT",
        "This email is WORK",
        "IMPORTANT\nReason: deadline today",
        "WORKING",
    ],
)
def test_parse_category_rejects_unclean_output(raw_output: str) -> None:
    assert parse_category(raw_output) == INVALID_CATEGORY
