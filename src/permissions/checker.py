"""
Step 2: Permission and Eligibility Check.

Determines whether a webhook event should trigger an agent job by checking
event type, bot mentions, label matches, and user repository permissions.

Corresponds to: GithubManager.is_job_requested(), _user_has_write_access_to_repo()
Source reference: enterprise/integrations/github/github_manager.py:L129-163, L103-127
"""

import logging
from typing import Any

from src.models.messages import Message, SourceType
from src.utils.constants import BOT_MENTION, OH_LABEL
from src.utils.github_client import GitHubAppClient
from src.utils.helpers import has_exact_mention

logger = logging.getLogger(__name__)

# Header used by system-generated suggestion comments (filtered out)
SUGGESTIONS_HEADER = (
    "Looks like there are a few issues preventing this PR from being merged!"
)


class PermissionChecker:
    """
    Checks whether an incoming webhook event qualifies for resolver job creation.

    Validates:
    - The event originates from GitHub.
    - The event matches a supported type (labeled issue, comment with bot mention).
    - System-generated suggestions are filtered out.
    - The sending user has write/admin access to the repository.
    """

    def __init__(self, github_client: GitHubAppClient) -> None:
        self._github_client = github_client

    def is_job_requested(self, message: Message) -> bool:
        """
        Determine if the webhook event should trigger an agent job.

        This is the main permission gate in the pipeline. Only events that
        pass all checks will proceed to payload parsing and conversation creation.

        Args:
            message: The Message wrapping the webhook payload.

        Returns:
            True if the event qualifies for job creation.
        """
        if message.source != SourceType.GITHUB:
            logger.debug("Message source is not GitHub, skipping")
            return False

        if not isinstance(message.message, dict):
            logger.debug("Message payload is not a dict, skipping")
            return False

        payload = message.message
        action = payload.get("action", "")

        # Check labeled issues
        if self._is_labeled_issue(payload, action):
            return self._check_write_access(payload)

        # Check issue and PR comments
        if self._is_bot_mentioned_comment(payload, action):
            return self._check_write_access(payload)

        logger.debug("Event does not match any supported trigger type")
        return False

    def _is_labeled_issue(self, payload: dict[str, Any], action: str) -> bool:
        """Check if this is an issue labeled with the OpenHands label."""
        if action != "labeled":
            return False

        label = payload.get("label", {})
        label_name = label.get("name", "").lower()

        if label_name == OH_LABEL:
            logger.info(
                "Issue labeled with '%s' on %s#%d",
                OH_LABEL,
                payload.get("repository", {}).get("full_name", ""),
                payload.get("issue", {}).get("number", 0),
            )
            return True
        return False

    def _is_bot_mentioned_comment(
        self, payload: dict[str, Any], action: str
    ) -> bool:
        """Check if this is a comment that mentions the bot."""
        if action != "created":
            return False

        comment = payload.get("comment", {})
        comment_body = comment.get("body", "")

        # Filter out system-generated suggestions
        if SUGGESTIONS_HEADER in comment_body:
            logger.debug("Filtered out system-generated suggestion comment")
            return False

        if has_exact_mention(comment_body, BOT_MENTION):
            logger.info(
                "Bot mentioned in comment on %s#%s",
                payload.get("repository", {}).get("full_name", ""),
                payload.get("issue", {}).get("number", ""),
            )
            return True

        return False

    def _check_write_access(self, payload: dict[str, Any]) -> bool:
        """Verify the sender has write access to the repository."""
        installation_id = payload.get("installation", {}).get("id")
        repo_name = payload.get("repository", {}).get("full_name", "")
        sender = payload.get("sender", {}).get("login", "")

        if not all([installation_id, repo_name, sender]):
            logger.warning(
                "Missing required fields for permission check: "
                "installation_id=%s repo=%s sender=%s",
                installation_id,
                repo_name,
                sender,
            )
            return False

        try:
            token = self._github_client.get_installation_access_token(
                installation_id
            )
            has_access = self._github_client.check_user_write_access(
                token, repo_name, sender
            )
            if not has_access:
                logger.info(
                    "User '%s' lacks write access to %s, denying job",
                    sender,
                    repo_name,
                )
            return has_access
        except Exception:
            logger.exception(
                "Failed to check permissions for '%s' on %s",
                sender,
                repo_name,
            )
            return False
