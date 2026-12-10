# AI Email Assistant: Gmail Summarizer and Reply Drafter with CrewAI

[![CI](https://github.com/RavanaYogan/email-assistant-summarizer/actions/workflows/ci.yml/badge.svg)](https://github.com/RavanaYogan/email-assistant-summarizer/actions/workflows/ci.yml)
![Python 3.12+](https://img.shields.io/badge/python-3.12%2B-blue)
![Built with CrewAI](https://img.shields.io/badge/built%20with-CrewAI-ff5a50)
[![License: MIT](https://img.shields.io/badge/license-MIT-green)](LICENSE)

An open-source **AI email assistant** written in Python. It reads your unread **Gmail** messages,
summarizes them, sorts each one into a category (Important, Work, Personal, Promotion or Spam) and
drafts a professional reply where one is needed. Three **CrewAI** agents do the work, powered by
any **OpenAI-compatible LLM** you choose, from a hosted API to a model running on your own machine.

Your mailbox stays safe: the app asks Gmail for **read-only** access, never sends, deletes or
changes an email, and masks your API key in its logs.

Built by [Malan Amirtha Yogan](https://ravanayogan.github.io/). See the
[project page](https://ravanayogan.github.io/projects/#email-assistant) on the portfolio.

## Contents

- [How it works](#how-it-works)
- [Features](#features)
- [Use cases](#use-cases)
- [Tech stack](#tech-stack)
- [Quick start](#quick-start)
- [Set up the Gmail API](#set-up-the-gmail-api)
- [Configuration](#configuration)
- [Choosing an LLM](#choosing-an-llm)
- [Example output](#example-output)
- [Project structure](#project-structure)
- [Troubleshooting](#troubleshooting)
- [Development and testing](#development-and-testing)
- [Security and privacy](#security-and-privacy)
- [FAQ](#faq)
- [License](#license)

## How it works

```mermaid
flowchart LR
    A[Gmail API<br/>unread emails] --> B[Reader agent<br/>inbox summary]
    B --> C[Classifier agent<br/>category and importance]
    C --> D[Response agent<br/>reply drafts]
    D --> E[logs/email_report.txt]
```

1. **Fetch**: the Gmail service signs in with OAuth 2.0 (read-only scope) and pulls the latest
   unread messages: sender, subject and snippet.
2. **Summarize**: the Email Reader agent turns them into a clean, structured inbox overview.
3. **Classify**: the Email Classifier agent puts every email into exactly one category and adds
   its importance and a short reason.
4. **Draft replies**: the Response Generator agent writes concise, professional reply drafts for
   the emails that need an answer.
5. **Report**: the crew runs these tasks in sequence and saves the result to
   `logs/email_report.txt`.

## Features

- **Gmail inbox summary**: sender, subject and snippet of each unread email in one readable report.
- **AI email classification** into five categories:

  | Category | Typical emails |
  |---|---|
  | IMPORTANT | Urgent mail, security alerts, account issues, banking, deadlines |
  | WORK | Meetings, project updates, team and client communication |
  | PERSONAL | Friends, family, personal messages |
  | PROMOTION | Marketing, product announcements, newsletters, ads |
  | SPAM | Suspicious emails, scams, unwanted junk |

- **Automatic reply drafts**: professional responses written for you to review, copy and send.
- **Bring your own model**: works with any OpenAI-compatible endpoint (OpenAI, Groq, OpenRouter,
  Ollama, LM Studio, vLLM and more).
- **Read-only and safe**: uses the `gmail.readonly` scope only; nothing is ever sent or deleted.
- **Secret masking**: a logging filter redacts your API key from `logs/app.log`.
- **Self-healing sign-in**: an expired or revoked Gmail token falls back to a fresh OAuth flow.
- **Clean, tested code**: `src/` layout, type hints, pytest suite, ruff, black, isort and mypy,
  checked on every push by GitHub Actions.

## Use cases

- Morning inbox triage: see what matters in seconds instead of opening every email.
- Spotting urgent mail (security alerts, deadlines, banking) buried under newsletters.
- Getting a first draft for routine replies, then editing it in your own voice.
- A working starting point for your own multi-agent **CrewAI** project on top of Gmail.

## Tech stack

| Layer | Tools |
|---|---|
| Language | Python 3.12+ |
| AI agents | [CrewAI](https://www.crewai.com/) (sequential crew, three agents) |
| LLM access | CrewAI `LLM` through LiteLLM, any OpenAI-compatible API |
| Email | Gmail API with `google-api-python-client` and `google-auth-oauthlib` |
| Packaging | [uv](https://docs.astral.sh/uv/), hatchling |
| Quality | pytest, ruff, black, isort, mypy, pre-commit, GitHub Actions |

## Quick start

Requires [uv](https://docs.astral.sh/uv/) and Python 3.12+.

```bash
git clone https://github.com/RavanaYogan/email-assistant-summarizer.git
cd email-assistant-summarizer
uv sync
cp .env.example .env    # then add your LLM endpoint, model and key
```

Put your Google OAuth client file in the project root as `credentials.json`
([how to get it](#set-up-the-gmail-api)), then run:

```bash
uv run email-assistant
# or
uv run python -m email_assistant.cli.main
```

The first run opens a browser for Gmail consent and saves `token.json`, so later runs sign in
without asking. Each run handles up to 3 unread emails; change `MAX_UNREAD_EMAILS` in
`src/email_assistant/cli/main.py` to process more.

## Set up the Gmail API

1. Open the [Google Cloud console](https://console.cloud.google.com/) and create a project.
2. Enable the **Gmail API** for it.
3. Configure the OAuth consent screen and add your own Google account as a test user.
4. Create an **OAuth client ID** of type **Desktop app**.
5. Download the JSON file and save it as `credentials.json` in the project root (or point
   `GMAIL_CREDENTIALS_PATH` at it).

## Configuration

Settings are read from `.env`:

| Variable | Required | Description |
|---|---|---|
| `CUSTOM_LLM_BASE_URL` | yes | OpenAI-compatible base URL for the LLM used by the crew agents |
| `CUSTOM_LLM_MODEL` | yes | Model name served at that endpoint |
| `CUSTOM_LLM_API_KEY` | yes | API key for that endpoint |
| `GMAIL_CREDENTIALS_PATH` | no | Path to the Google OAuth client file (default `credentials.json`) |
| `GMAIL_TOKEN_PATH` | no | Path to the cached OAuth token (default `token.json`) |
| `LOG_DIR` | no | Log output directory (default `logs`) |
| `CACHE_DB_PATH` | no | SQLite cache path (default `database/cache.db`) |

## Choosing an LLM

The agents call `openai/<CUSTOM_LLM_MODEL>` at `CUSTOM_LLM_BASE_URL`, so any server that speaks
the OpenAI Chat Completions API works:

| Provider | `CUSTOM_LLM_BASE_URL` |
|---|---|
| OpenAI | `https://api.openai.com/v1` |
| Groq | `https://api.groq.com/openai/v1` |
| OpenRouter | `https://openrouter.ai/api/v1` |
| Ollama (local) | `http://localhost:11434/v1` |
| LM Studio (local) | `http://localhost:1234/v1` |

Local servers usually need no key, but the variable must not be empty: put any placeholder in
`CUSTOM_LLM_API_KEY`.

## Example output

```
logs/app.log
2026-07-08 15:30:01 | INFO | email_assistant.cli.main | Starting Email Assistant
2026-07-08 15:30:01 | INFO | email_assistant.services.gmail_service | Fetching unread emails (max_results=3)
2026-07-08 15:30:02 | INFO | email_assistant.services.gmail_service | Found 2 unread emails
2026-07-08 15:30:04 | INFO | email_assistant.cli.main | Crew execution started
2026-07-08 15:30:18 | INFO | email_assistant.cli.main | Report saved to logs/email_report.txt
```

```
logs/email_report.txt
+--------------------------------------------------------------+
|                    EMAIL ASSISTANT REPORT                    |
+--------------------------------------------------------------+

... crew output: sender/subject/snippet, classification, draft reply ...

+--------------------------------------------------------------+
|                        END OF REPORT                         |
+--------------------------------------------------------------+
```

## Project structure

```
src/email_assistant/
    config/       # Settings (env loading) and logging setup
    models/       # EmailMessage dataclass, domain exceptions
    services/     # GmailService, EmailCacheService, crew builder
    tools/        # reserved for CrewAI @tool wrappers (none needed yet)
    agents/       # CrewAI Agent factories (reader, classifier, response generator)
    tasks/        # CrewAI Task factories
    cli/          # entry point (composition root)
tests/            # pytest suite
```

`EmailCacheService` (SQLite, `database/cache.db`) is a standalone service not yet wired into the
crew pipeline. It is available for future use, such as skipping re-classification of known emails.

## Troubleshooting

- **`RefreshError: invalid_grant`**: the cached Gmail token was revoked or expired. Delete
  `token.json` and rerun; the app falls back to a fresh OAuth flow automatically.
- **`ConfigurationError: Missing required environment variables: ...`**: one of
  `CUSTOM_LLM_BASE_URL`, `CUSTOM_LLM_MODEL` or `CUSTOM_LLM_API_KEY` is not set in `.env`.
- **`GmailAuthenticationError: Missing OAuth client file`**: `credentials.json` is not in the
  project root (or wherever `GMAIL_CREDENTIALS_PATH` points).
- **No browser opens for OAuth**: `flow.run_local_server` needs a local browser; run this on a
  machine with one, or forward the port if running remotely.

## Development and testing

```bash
uv sync --group dev
pre-commit install
uv run pytest
uv run ruff check . && uv run black --check . && uv run mypy src
```

See [CONTRIBUTING.md](CONTRIBUTING.md) for the full workflow.

## Security and privacy

- Gmail access is **read-only** (`https://www.googleapis.com/auth/gmail.readonly`). The app cannot
  send, delete, archive or label your emails.
- The sender, subject and snippet of each email are sent to the LLM endpoint you configure. Use a
  local model (Ollama, LM Studio) if your email must not leave your machine.
- `.env`, `credentials.json` and `token.json` hold live secrets and are gitignored. Never commit
  them. See [SECURITY.md](SECURITY.md) to report a vulnerability.

## FAQ

**Does it send emails automatically?**
No. Replies are drafts in the report. You decide what to send, from Gmail itself.

**Which AI models does it work with?**
Any model behind an OpenAI-compatible API: GPT models on OpenAI, Llama and others on Groq or
OpenRouter, or local models through Ollama and LM Studio.

**Can it run fully offline and free?**
The LLM part can: point it at a local Ollama or LM Studio server. Fetching mail still needs the
Gmail API, which is free to use.

**How many emails does it read per run?**
Up to 3 unread emails by default. Raise `MAX_UNREAD_EMAILS` in `src/email_assistant/cli/main.py`
for more.

**Does it change my inbox?**
No. Read-only access means emails stay unread and untouched.

## License

[MIT](LICENSE). Free to use, modify and share.
