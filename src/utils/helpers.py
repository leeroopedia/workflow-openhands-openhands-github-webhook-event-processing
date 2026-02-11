"""Shared helper functions used across pipeline steps."""

import re
import logging

logger = logging.getLogger(__name__)


def has_exact_mention(text: str, mention: str) -> bool:
    """
    Check if text contains an exact mention (not as part of a larger word).

    Args:
        text: The text to search in.
        mention: The mention to look for (e.g., "@openhands").

    Returns:
        True if the mention appears as a standalone token.

    Examples:
        >>> has_exact_mention("Hey @openhands fix this", "@openhands")
        True
        >>> has_exact_mention("Hey @openhands-exp fix this", "@openhands")
        False
    """
    pattern = rf"(?<![\w-]){re.escape(mention)}(?![\w-])"
    return bool(re.search(pattern, text, re.IGNORECASE))


def get_session_expired_message(username: str | None = None) -> str:
    """Return a user-friendly session expiration message."""
    user_tag = f"@{username}" if username else "User"
    return (
        f"{user_tag}, your session has expired. "
        "Please re-authenticate to continue using the bot."
    )


def get_summary_instruction() -> str:
    """Return the instruction prompt used to request a summary from the agent."""
    return (
        "Please provide a brief summary of the actions you took to resolve this issue. "
        "Include any code changes, files modified, and the overall approach. "
        "Format as markdown."
    )


def format_progress_message(
    username: str, conversation_url: str, solvability_report: str = ""
) -> str:
    """
    Format the progress notification message posted to GitHub.

    Args:
        username: GitHub username to mention.
        conversation_url: Link to the live conversation.
        solvability_report: Optional solvability analysis text.

    Returns:
        Formatted markdown message.
    """
    parts = [
        f"I'm on it! @{username} can track progress [here]({conversation_url}).",
    ]
    if solvability_report:
        parts.append("")
        parts.append("**Solvability Analysis:**")
        parts.append(solvability_report)
    return "\n".join(parts)
