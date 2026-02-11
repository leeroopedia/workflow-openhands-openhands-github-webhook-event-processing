# GitHub Webhook Event Processing

> End-to-end pipeline for receiving GitHub webhook events, validating permissions, spawning AI agent conversations, and posting results back to GitHub.

## Overview

### What is this?

This project implements the complete lifecycle of a GitHub App integration that connects OpenHands AI agents to GitHub issues and pull requests. When a user mentions the bot or labels an issue, the system validates the request, creates a sandboxed AI agent conversation, and posts the results back as GitHub comments.

### Why use this?

Without this workflow, connecting an AI coding agent to GitHub requires manually copying issue context, running the agent, and pasting results back. This pipeline automates the entire loop — from webhook reception through permission validation, agent orchestration, and result posting — so AI assistance is available directly within GitHub's native interface.

### When to use this?

Use this workflow when you want to:

- Provide AI-powered issue resolution triggered by GitHub labels or bot mentions
- Validate that only authorized users (with repository write access) can invoke the agent
- Analyze issue solvability before committing compute resources
- Post agent progress and summaries as native GitHub comments

**Example use cases:**

- A developer labels an issue with `openhands` to request automated investigation
- A contributor comments `@openhands fix this` on a bug report to trigger AI analysis
- A reviewer comments `@openhands` on a PR review thread to get inline code suggestions

---

## Quick Start

### Prerequisites

- Python 3.10+
- A [GitHub App](https://docs.github.com/en/apps/creating-github-apps) with webhook permissions
- (Optional) An LLM API key for solvability analysis

### Installation

```bash
git clone https://github.com/leeroopedia/workflow-openhands-openhands-github-webhook-event-processing.git
cd workflow-openhands-openhands-github-webhook-event-processing
pip install -r requirements.txt
```

### Basic Usage

```bash
# Process a webhook payload from a JSON file
python scripts/process_webhook.py --payload examples/issue_labeled.json

# Run the webhook server for local development
python scripts/serve_webhook.py --port 8000

# Process from stdin (pipe from curl or webhook relay)
cat examples/issue_comment.json | python scripts/process_webhook.py --stdin
```

---

## Project Structure

```
workflow-openhands-openhands-github-webhook-event-processing/
├── README.md
├── requirements.txt
├── .gitignore
├── config/
│   └── default.yaml              # Pipeline configuration
├── src/
│   ├── __init__.py
│   ├── pipeline.py               # Orchestrator tying all 8 steps together
│   ├── models/                   # Core data models
│   │   ├── messages.py           # Message, SourceType, UserData
│   │   ├── events.py             # Webhook event type models
│   │   └── views.py              # Structured view objects
│   ├── webhook/                  # Step 1: Webhook Reception
│   │   └── receiver.py           # Signature verification and payload wrapping
│   ├── permissions/              # Step 2: Permission Check
│   │   └── checker.py            # Event eligibility and write-access validation
│   ├── payload/                  # Step 3: Payload Parsing
│   │   └── parser.py             # Factory for creating view objects
│   ├── acknowledgment/           # Step 4: Acknowledgment
│   │   └── reactor.py            # Emoji reaction and token management
│   ├── solvability/              # Step 5: Solvability Analysis
│   │   └── analyzer.py           # LLM-based feasibility estimation
│   ├── conversation/             # Step 6: Conversation Creation
│   │   └── creator.py            # Agent session initialization
│   ├── notification/             # Step 7: Progress Notification
│   │   └── notifier.py           # GitHub comment posting
│   ├── callback/                 # Step 8: Agent Summary Callback
│   │   └── processor.py          # Post-execution summary handling
│   └── utils/                    # Shared utilities
│       ├── constants.py          # Configuration constants
│       ├── helpers.py            # Formatting and mention matching
│       └── github_client.py      # GitHub App API client
├── scripts/
│   ├── process_webhook.py        # CLI entry point for single events
│   └── serve_webhook.py          # HTTP server for live webhooks
├── examples/
│   ├── issue_labeled.json        # Sample labeled-issue payload
│   └── issue_comment.json        # Sample comment payload
└── tests/
    ├── test_webhook_receiver.py  # Step 1 tests
    ├── test_permissions.py       # Step 2 tests
    ├── test_payload_parser.py    # Step 3 tests
    └── test_helpers.py           # Utility tests
```

**Why this structure?** The pipeline has 8 distinct processing steps with clear boundaries. Each step is isolated in its own module under `src/`, making it easy to test, modify, or replace individual stages independently. This mirrors the original OpenHands architecture where each concern (webhook handling, permission checking, payload parsing, etc.) lives in a dedicated file.

---

## Configuration

All settings can be configured via `config/default.yaml` or environment variables. Environment variables take precedence.

Copy the default config to create a local override:

```bash
cp config/default.yaml config/local.yaml
# Edit config/local.yaml with your values
```

### Key Parameters

| Parameter | Env Variable | Description | Default |
|-----------|-------------|-------------|---------|
| `github.app_id` | `GITHUB_APP_ID` | GitHub App numeric ID | `""` |
| `github.private_key` | `GITHUB_APP_PRIVATE_KEY` | App private key (PEM) | `""` |
| `github.webhook_secret` | `GITHUB_WEBHOOK_SECRET` | HMAC secret for signature verification | `""` |
| `bot.label` | `OH_LABEL` | Issue label that triggers the bot | `"openhands"` |
| `bot.mention` | `BOT_MENTION` | Comment mention pattern | `"@openhands"` |
| `server.host_url` | `HOST_URL` | Base URL of the OpenHands server | `"http://localhost:3000"` |
| `features.enable_solvability_analysis` | `ENABLE_SOLVABILITY_ANALYSIS` | Run LLM solvability check | `true` |
| `llm.model` | `LLM_MODEL` | LLM model for solvability | `"gpt-4"` |
| `llm.api_key` | `LLM_API_KEY` | LLM service API key | `""` |

---

## Detailed Usage

### Pipeline Steps

The workflow processes each webhook event through 8 sequential steps:

1. **Webhook Reception** — Validates the HMAC signature and wraps the payload in a `Message` object.
2. **Permission Check** — Verifies the event type (labeled issue, bot mention) and confirms the sender has write access to the repository.
3. **Payload Parsing** — Uses a factory pattern to create a structured view (`GithubIssueView`, `GithubPRCommentView`, etc.) with enriched context from the GitHub API.
4. **Acknowledgment** — Adds an "eyes" emoji reaction to the issue/comment to provide immediate visual feedback.
5. **Solvability Analysis** — (Optional) Sends issue context to an LLM to assess difficulty and feasibility before committing compute resources.
6. **Conversation Creation** — Initializes a sandboxed agent session via the conversation server API.
7. **Progress Notification** — Posts a comment on GitHub with a link to the live agent conversation.
8. **Agent Summary Callback** — When the agent finishes, requests a summary and posts it back to GitHub.

### Running the Webhook Server

For local development with tools like [ngrok](https://ngrok.com/) or [smee.io](https://smee.io/):

```bash
# Start the server
python scripts/serve_webhook.py --port 8000 --config config/local.yaml

# In another terminal, expose via ngrok
ngrok http 8000
```

Set the ngrok URL as the webhook endpoint in your GitHub App settings.

### Processing Individual Events

For testing or batch processing:

```bash
# From a file
python scripts/process_webhook.py --payload examples/issue_labeled.json --config config/local.yaml

# From stdin
curl -s https://your-webhook-source/events/123 | python scripts/process_webhook.py --stdin
```

---

## Development

### Running Tests

```bash
pip install -r requirements.txt
pytest tests/ -v
```

### Code Style

The project uses type hints throughout. Check types with:

```bash
pip install mypy
mypy src/
```

---

## References

- [OpenHands](https://github.com/All-Hands-AI/OpenHands) — The AI coding agent platform this workflow integrates with
- [GitHub Apps Documentation](https://docs.github.com/en/apps) — GitHub App setup and webhook configuration
- [PyGithub](https://pygithub.readthedocs.io/) — Python library for the GitHub API

---

## License

MIT
