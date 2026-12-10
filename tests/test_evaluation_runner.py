from unittest.mock import MagicMock, patch

from crewai import LLM

from email_assistant.agents.classifier import create_email_classifier_agent
from email_assistant.evaluation.dataset import LabeledEmail
from email_assistant.evaluation.runner import (
    ClassificationResult,
    classify_with_agent,
    classify_with_fresh_agent,
    run_benchmark,
)
from email_assistant.models.email import EmailMessage


def _labeled_email(email_id: str, expected_category: str) -> LabeledEmail:
    email = EmailMessage(
        id=email_id,
        sender="Ana <ana@example.com>",
        subject=f"Subject {email_id}",
        snippet=f"Snippet {email_id}",
    )
    return LabeledEmail(email=email, expected_category=expected_category)


@patch("email_assistant.evaluation.runner.perf_counter")
def test_run_benchmark_classifies_one_email_per_call(mock_perf_counter: MagicMock) -> None:
    labeled_emails = [_labeled_email("case-1", "WORK"), _labeled_email("case-2", "SPAM")]
    mock_perf_counter.side_effect = [10.0, 11.5, 20.0, 20.25]
    classify_email = MagicMock(side_effect=["**WORK**", "I think this is SPAM"])

    results = run_benchmark(labeled_emails, classify_email)

    assert [call.args[0].id for call in classify_email.call_args_list] == ["case-1", "case-2"]
    assert results == [
        ClassificationResult(
            email_id="case-1",
            expected_category="WORK",
            predicted_category="WORK",
            raw_output="**WORK**",
            latency_seconds=1.5,
        ),
        ClassificationResult(
            email_id="case-2",
            expected_category="SPAM",
            predicted_category="INVALID",
            raw_output="I think this is SPAM",
            latency_seconds=0.25,
        ),
    ]


def test_run_benchmark_records_failed_call_and_continues() -> None:
    labeled_emails = [_labeled_email("case-1", "WORK"), _labeled_email("case-2", "PERSONAL")]
    classify_email = MagicMock(side_effect=[RuntimeError("endpoint unreachable"), "PERSONAL"])

    results = run_benchmark(labeled_emails, classify_email)

    assert results[0].predicted_category == "INVALID"
    assert results[0].raw_output == ""
    assert results[0].error_type == "RuntimeError"
    assert results[1].predicted_category == "PERSONAL"
    assert results[1].error_type is None


@patch("email_assistant.evaluation.runner.build_crew")
def test_classify_with_agent_runs_single_email_task(mock_build_crew: MagicMock) -> None:
    llm = LLM(model="openai/test-model", base_url="http://127.0.0.1:9/v1", api_key="test-key")
    agent = create_email_classifier_agent(llm)
    email = _labeled_email("case-7", "WORK").email
    mock_build_crew.return_value.kickoff.return_value = "WORK"

    raw_output = classify_with_agent(agent, email)

    assert raw_output == "WORK"
    mock_build_crew.return_value.kickoff.assert_called_once_with()
    build_kwargs = mock_build_crew.call_args.kwargs
    assert build_kwargs["agents"] == [agent]
    [task] = build_kwargs["tasks"]
    assert task.agent is agent
    assert "id: case-7" in task.description
    assert "subject: Subject case-7" in task.description
    assert "Return only the category name." in task.description


@patch("email_assistant.evaluation.runner.build_crew")
def test_classify_with_fresh_agent_builds_new_agent_per_email(mock_build_crew: MagicMock) -> None:
    llm = LLM(model="openai/test-model", base_url="http://127.0.0.1:9/v1", api_key="test-key")
    mock_build_crew.return_value.kickoff.return_value = "SPAM"

    first_output = classify_with_fresh_agent(llm, _labeled_email("case-1", "SPAM").email)
    second_output = classify_with_fresh_agent(llm, _labeled_email("case-2", "SPAM").email)

    assert first_output == second_output == "SPAM"
    [first_agent] = mock_build_crew.call_args_list[0].kwargs["agents"]
    [second_agent] = mock_build_crew.call_args_list[1].kwargs["agents"]
    assert first_agent is not second_agent
    assert first_agent.llm is llm
    assert second_agent.llm is llm
