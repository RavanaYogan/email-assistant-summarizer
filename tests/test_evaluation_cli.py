import json
from pathlib import Path
from unittest.mock import MagicMock, patch

import pytest

from email_assistant.cli.evaluate import run
from email_assistant.config.settings import Settings
from email_assistant.models.email import EmailMessage
from email_assistant.models.exceptions import ConfigurationError

CATEGORY_BY_SUBJECT = {"Standup moved": "WORK", "You won a prize": "SPAM"}


def _settings(log_dir: Path) -> Settings:
    return Settings(
        custom_llm_base_url="http://127.0.0.1:9/v1",
        custom_llm_model="test-model",
        custom_llm_api_key="test-key",
        gmail_credentials_path=log_dir / "credentials.json",
        gmail_token_path=log_dir / "token.json",
        log_dir=log_dir,
        cache_db_path=log_dir / "cache.db",
    )


def _write_dataset(dataset_path: Path) -> Path:
    cases = [
        ("case-1", "Standup moved", "WORK"),
        ("case-2", "You won a prize", "SPAM"),
        ("case-3", "Standup moved", "WORK"),
    ]
    dataset_path.write_text(
        "".join(
            json.dumps(
                {
                    "id": case_id,
                    "sender": "Sender <sender@example.com>",
                    "subject": subject,
                    "snippet": "Snippet",
                    "expected_category": expected_category,
                }
            )
            + "\n"
            for case_id, subject, expected_category in cases
        ),
        encoding="utf-8",
    )
    return dataset_path


def _fake_classify(llm: object, email: EmailMessage) -> str:
    return CATEGORY_BY_SUBJECT[email.subject]


@patch("email_assistant.cli.evaluate.Settings.from_env")
def test_run_exits_non_zero_on_configuration_error(mock_from_env: MagicMock) -> None:
    mock_from_env.side_effect = ConfigurationError("Missing required environment variables")

    assert run(["--limit", "1"]) == 1


@patch("email_assistant.cli.evaluate.configure_logging")
@patch("email_assistant.cli.evaluate.Settings.from_env")
def test_run_exits_non_zero_on_dataset_error(
    mock_from_env: MagicMock, mock_configure_logging: MagicMock, tmp_path: Path
) -> None:
    mock_from_env.return_value = _settings(tmp_path)

    assert run(["--dataset", str(tmp_path / "missing.jsonl")]) == 1


def test_run_rejects_non_positive_limit() -> None:
    with pytest.raises(SystemExit) as exit_info:
        run(["--limit", "0"])

    assert exit_info.value.code != 0


@patch("email_assistant.cli.evaluate.classify_with_fresh_agent", side_effect=_fake_classify)
@patch("email_assistant.cli.evaluate._build_llm")
@patch("email_assistant.cli.evaluate.configure_logging")
@patch("email_assistant.cli.evaluate.Settings.from_env")
def test_run_writes_report_for_limited_dataset(
    mock_from_env: MagicMock,
    mock_configure_logging: MagicMock,
    mock_build_llm: MagicMock,
    mock_classify: MagicMock,
    tmp_path: Path,
) -> None:
    mock_from_env.return_value = _settings(tmp_path)
    dataset_path = _write_dataset(tmp_path / "cases.jsonl")
    output_dir = tmp_path / "reports"

    exit_code = run(
        ["--dataset", str(dataset_path), "--limit", "2", "--output-dir", str(output_dir)]
    )

    assert exit_code == 0
    assert mock_classify.call_count == 2
    assert all(call.args[0] is mock_build_llm.return_value for call in mock_classify.call_args_list)
    [json_path] = output_dir.glob("classification_*.json")
    json_report = json.loads(json_path.read_text(encoding="utf-8"))
    assert json_report["summary"]["total_cases"] == 2
    assert json_report["summary"]["accuracy"] == 1.0
    assert len(list(output_dir.glob("classification_*.md"))) == 1
