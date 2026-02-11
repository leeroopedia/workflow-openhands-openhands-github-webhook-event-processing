"""Pipeline-wide constants and configuration defaults."""

import os

# GitHub App credentials (set via environment or config)
GITHUB_APP_ID: str = os.getenv("GITHUB_APP_ID", "")
GITHUB_APP_PRIVATE_KEY: str = os.getenv("GITHUB_APP_PRIVATE_KEY", "")
GITHUB_APP_CLIENT_ID: str = os.getenv("GITHUB_APP_CLIENT_ID", "")

# Bot identification
OH_LABEL: str = os.getenv("OH_LABEL", "openhands")
BOT_MENTION: str = os.getenv("BOT_MENTION", "@openhands")

# Server configuration
HOST_URL: str = os.getenv("HOST_URL", "http://localhost:3000")
CONVERSATION_URL_TEMPLATE: str = f"{HOST_URL}/conversations/{{}}"

# Feature flags
ENABLE_SOLVABILITY_ANALYSIS: bool = (
    os.getenv("ENABLE_SOLVABILITY_ANALYSIS", "true").lower() == "true"
)
ENABLE_V1_RESOLVER: bool = (
    os.getenv("ENABLE_V1_GITHUB_RESOLVER", "false").lower() == "true"
)
COLLECT_GITHUB_INTERACTIONS: bool = (
    os.getenv("COLLECT_GITHUB_INTERACTIONS", "false").lower() == "true"
)

# Solvability analysis
SOLVABILITY_TIMEOUT: float = float(os.getenv("SOLVABILITY_TIMEOUT", "300.0"))

# LLM configuration for solvability analysis
LLM_MODEL: str = os.getenv("LLM_MODEL", "gpt-4")
LLM_API_KEY: str = os.getenv("LLM_API_KEY", "")
LLM_BASE_URL: str = os.getenv("LLM_BASE_URL", "")

# Conversation server
CONVERSATION_API_URL: str = os.getenv(
    "CONVERSATION_API_URL", "http://localhost:3000/api"
)
SESSION_API_KEY: str = os.getenv("SESSION_API_KEY", "")
