# Classification benchmark

Measures how well the classifier agent sorts emails into the five categories used by the
assistant: `IMPORTANT`, `WORK`, `PERSONAL`, `PROMOTION` and `SPAM`.

The benchmark uses the production classifier agent (`create_email_classifier_agent`) and the same
LLM configuration as `email-assistant` (`CUSTOM_LLM_*` in `.env`). Each email is sent on its own,
with a fresh classifier agent so CrewAI retries never carry over between cases, through a
single-email CrewAI task that asks for the category name only. The raw answer is then
parsed into a category, or `INVALID` when it is not one clean label.

## What is measured

| Metric | Meaning |
| --- | --- |
| Accuracy | Share of cases where the parsed category equals `expected_category`. |
| Precision, recall, F1 | Per category. A zero denominator scores `0.0`. |
| Macro F1 | Unweighted mean F1 over the categories that occur in the expected or predicted labels. |
| Confusion matrix | Rows are expected categories, columns are predicted labels including `INVALID`. |
| Invalid output rate | Share of answers that did not parse to exactly one category. |
| Failed calls | Calls that raised (for example a timeout). They count as `INVALID`. |
| Mean and p95 latency | Wall-clock seconds per classification call, p95 by nearest rank. |

The parser accepts a bare category name with surrounding whitespace, any letter case, quotes,
markdown emphasis, a trailing period or a `Category:` prefix. Prose, several labels or extra lines
are `INVALID`, so the invalid output rate also tracks how well the agent follows the
"return only the category name" instruction.

## Running

Requires a configured `.env` (see `.env.example`). Run from the repository root:

```bash
uv sync
uv run email-assistant-eval --limit 10
```

Drop `--limit` to run the full dataset. Options:

| Option | Default | Description |
| --- | --- | --- |
| `--dataset PATH` | `benchmarks/datasets/classification.jsonl` | JSONL file of labeled emails. |
| `--limit N` | all cases | Evaluate only the first `N` cases. |
| `--output-dir PATH` | `<LOG_DIR>/benchmarks` (`logs/benchmarks`) | Where reports are written. |

Every case is one real LLM call, so a full run costs as many requests as there are cases.
The command exits with a non-zero status on configuration or dataset errors.

## Output

Each run writes two files named after the UTC time the report is written (the end of the run),
for example
`logs/benchmarks/classification_<YYYYMMDDTHHMMSSZ>.json` and the matching `.md`.

The JSON report holds `generated_at`, `model`, `dataset`, a `summary` with every metric above and
`results` with one entry per case: `email_id`, `expected_category`, `predicted_category`,
`raw_output`, `latency_seconds` and `error_type` (exception class name for failed calls, otherwise
`null`). Exception details go to the log only, never to the report.

The Markdown summary looks like this (values shown as placeholders):

```markdown
# Classification benchmark

- Generated: <ISO 8601 timestamp>
- Model: <CUSTOM_LLM_MODEL>
- Dataset: benchmarks/datasets/classification.jsonl
- Cases: <N>

## Overall

| Metric | Value |
| --- | --- |
| Accuracy | <0.000-1.000> |
| Macro F1 | <0.000-1.000> |
| Invalid output rate | <0.000-1.000> |
| Failed calls | <count> |
| Mean latency (s) | <seconds> |
| p95 latency (s) | <seconds> |

## Per category

| Category | Precision | Recall | F1 | Support |
| --- | --- | --- | --- | --- |
| IMPORTANT | <p> | <r> | <f1> | <n> |
| ... | | | | |

## Confusion matrix

Rows are expected categories, columns are predicted labels.

| Expected | IMPORTANT | WORK | PERSONAL | PROMOTION | SPAM | INVALID |
| --- | --- | --- | --- | --- | --- | --- |
| IMPORTANT | <count> | <count> | <count> | <count> | <count> | <count> |
| ... | | | | | | |

## Misclassified

| Id | Expected | Predicted |
| --- | --- | --- |
| <case id> | <expected> | <predicted> |
```

## Dataset

`datasets/classification.jsonl` holds 40 synthetic emails, eight per category, with one JSON object
per line:

```json
{"id": "case-041", "sender": "Name <name@example.com>", "subject": "...", "snippet": "...", "expected_category": "WORK"}
```

A few cases are deliberately tricky, for example an urgent work deadline (`IMPORTANT`), a phishing
email posing as a bank (`SPAM`), a newsletter from a friend's company (`PROMOTION`) and a friend
writing from a work address (`PERSONAL`). Labels follow the category rules in the classifier
agent's backstory (`src/email_assistant/agents/classifier.py`).

Cases are interleaved by category, so `--limit 10` still covers every category.

## Adding cases

1. Append one JSON object per line with all five fields: `id`, `sender`, `subject`, `snippet`,
   `expected_category`.
2. Use a new, label-neutral `id` such as `case-041`. The id is part of the prompt, so it must not
   hint at the category. Ids must be unique.
3. `expected_category` must be exactly one of `IMPORTANT`, `WORK`, `PERSONAL`, `PROMOTION`, `SPAM`.
4. Keep data synthetic: made-up names and companies, and only addresses under `example.com`,
   `example.org` or `example.net`. Never paste real emails.
5. Run `uv run pytest`. The loader rejects missing fields, unknown categories, bad JSON and
   duplicate ids with the offending line number, and a test checks the bundled dataset.

## Limitations

- It evaluates the classifier agent one email at a time, not the multi-email pipeline task that
  `email-assistant` runs (`tasks/classifier_task.py`, which also asks for importance and a reason).
  Results show how well the agent classifies, not how the full crew report reads.
- Latency is measured around the whole single-task crew run, so it includes CrewAI overhead and
  any retries, not only model time.
- LLM output can vary between runs. Compare runs with the same model and dataset.
- The dataset is small and synthetic. Treat scores as a regression signal, not a real-world
  accuracy estimate.
