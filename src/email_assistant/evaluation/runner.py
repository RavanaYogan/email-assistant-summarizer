import logging
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from time import perf_counter

from crewai import LLM, Agent, Task

from email_assistant.agents.classifier import create_email_classifier_agent
from email_assistant.evaluation.categories import CATEGORIES, parse_category
from email_assistant.evaluation.dataset import LabeledEmail
from email_assistant.models.email import EmailMessage
from email_assistant.services.crew_builder import build_crew
from email_assistant.utils.formatting import format_emails_for_prompt

logger = logging.getLogger(__name__)


@dataclass(frozen=True, slots=True)
class ClassificationResult:
    email_id: str
    expected_category: str
    predicted_category: str
    raw_output: str
    latency_seconds: float
    error_type: str | None = None


def create_single_email_task(agent: Agent, email: EmailMessage) -> Task:
    category_lines = "\n".join(f"- {category}" for category in CATEGORIES)
    return Task(
        description=f"""
Classify the following email.

Email:
{format_emails_for_prompt([email])}

Categories:
{category_lines}

Return only the category name.
""",
        expected_output="Exactly one category name and nothing else.",
        agent=agent,
    )


def classify_with_agent(agent: Agent, email: EmailMessage) -> str:
    """Classify one email with a single-task crew and return the agent's raw output."""
    task = create_single_email_task(agent, email)
    crew = build_crew(agents=[agent], tasks=[task])
    return str(crew.kickoff())


def classify_with_fresh_agent(llm: LLM, email: EmailMessage) -> str:
    """Classify one email with a new classifier agent on the shared LLM.

    CrewAI never resets an agent's retry count, so a reused agent leaves later emails no retries.
    """
    return classify_with_agent(create_email_classifier_agent(llm), email)


def run_benchmark(
    labeled_emails: Sequence[LabeledEmail],
    classify_email: Callable[[EmailMessage], str],
) -> list[ClassificationResult]:
    """Classify each email one at a time and time every call.

    A call that raises is logged and recorded as INVALID so one failure does not end the run.
    """
    results: list[ClassificationResult] = []
    for position, labeled_email in enumerate(labeled_emails, start=1):
        email = labeled_email.email
        error_type: str | None = None
        started_at = perf_counter()
        try:
            raw_output = classify_email(email)
        except Exception as exc:
            logger.exception("Classifier call failed for case %s", email.id)
            raw_output = ""
            error_type = type(exc).__name__
        latency_seconds = perf_counter() - started_at

        predicted_category = parse_category(raw_output)
        logger.info(
            "Case %s/%s id=%s expected=%s predicted=%s latency=%.2fs",
            position,
            len(labeled_emails),
            email.id,
            labeled_email.expected_category,
            predicted_category,
            latency_seconds,
        )
        results.append(
            ClassificationResult(
                email_id=email.id,
                expected_category=labeled_email.expected_category,
                predicted_category=predicted_category,
                raw_output=raw_output,
                latency_seconds=latency_seconds,
                error_type=error_type,
            )
        )
    return results
