import argparse
import logging
import sys
from collections.abc import Sequence
from functools import partial
from pathlib import Path

from email_assistant.agents.classifier import create_email_classifier_agent
from email_assistant.cli.main import _build_llm
from email_assistant.config.logging_config import configure_logging
from email_assistant.config.settings import Settings
from email_assistant.evaluation.dataset import load_dataset
from email_assistant.evaluation.report import summarize_results, write_report
from email_assistant.evaluation.runner import classify_with_agent, run_benchmark
from email_assistant.models.exceptions import EmailAssistantError

logger = logging.getLogger(__name__)

DEFAULT_DATASET_PATH = Path("benchmarks/datasets/classification.jsonl")


def _positive_int(raw_value: str) -> int:
    if not raw_value.isdecimal() or int(raw_value) < 1:
        raise argparse.ArgumentTypeError(f"expected a positive integer, got {raw_value!r}")
    return int(raw_value)


def _parse_args(argv: Sequence[str] | None) -> argparse.Namespace:
    parser = argparse.ArgumentParser(
        prog="email-assistant-eval",
        description="Benchmark the email classifier agent against a labeled dataset.",
    )
    parser.add_argument(
        "--dataset",
        type=Path,
        default=DEFAULT_DATASET_PATH,
        help=f"JSONL file of labeled emails (default: {DEFAULT_DATASET_PATH})",
    )
    parser.add_argument(
        "--limit",
        type=_positive_int,
        default=None,
        help="evaluate only the first N cases",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=None,
        help="report directory (default: <LOG_DIR>/benchmarks)",
    )
    return parser.parse_args(argv)


def run(argv: Sequence[str] | None = None) -> int:
    args = _parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s | %(levelname)s | %(name)s | %(message)s"
    )

    try:
        settings = Settings.from_env()
    except EmailAssistantError:
        logger.exception("Configuration error")
        return 1

    configure_logging(settings.log_dir, sensitive_values=settings.secrets)

    try:
        labeled_emails = load_dataset(args.dataset)
    except EmailAssistantError:
        logger.exception("Dataset error")
        return 1

    if args.limit is not None:
        labeled_emails = labeled_emails[: args.limit]
    logger.info("Starting classification benchmark on %s cases", len(labeled_emails))

    try:
        llm = _build_llm(settings)
        classifier_agent = create_email_classifier_agent(llm)
        results = run_benchmark(labeled_emails, partial(classify_with_agent, classifier_agent))
    except Exception:
        logger.exception("Unexpected failure in classification benchmark")
        return 1

    summary = summarize_results(results)
    output_dir = args.output_dir or settings.log_dir / "benchmarks"
    write_report(summary, results, output_dir, settings.custom_llm_model, args.dataset)
    logger.info(
        "Accuracy %.3f | macro F1 %.3f | invalid output rate %.3f | p95 latency %.2fs",
        summary.accuracy,
        summary.macro_f1,
        summary.invalid_output_rate,
        summary.p95_latency_seconds,
    )
    return 0


def main() -> None:
    sys.exit(run())


if __name__ == "__main__":
    main()
