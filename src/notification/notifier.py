"""
Step 7: Progress Notification.

Posts an acknowledgment comment to the GitHub issue or PR with a link to
the live conversation. The message includes the solvability report (if available)
and a direct link for the user to track agent progress.

Corresponds to: GithubManager.send_message()
Source reference: enterprise/integrations/github/github_manager.py:L198-228
"""

import logging
from typing import Optional

from src.models.views import ConversationMetadata, ResolverViewInterface
from src.utils.constants import CONVERSATION_URL_TEMPLATE
from src.utils.github_client import GitHubAppClient
from src.utils.helpers import format_progress_message

logger = logging.getLogger(__name__)


class ProgressNotifier:
    """
    Posts progress notifications to GitHub issues and PRs.

    After creating a conversation, this step posts a comment with a link
    to the live conversation so the user can track the agent's progress.
    Supports both regular issue/PR comments and inline PR review comment replies.
    """

    def __init__(self, github_client: GitHubAppClient) -> None:
        self._github_client = github_client

    def notify(
        self,
        github_view: ResolverViewInterface,
        conversation_metadata: ConversationMetadata,
        installation_token: str,
        solvability_report: str = "",
    ) -> int:
        """
        Post a progress notification comment to GitHub.

        Args:
            github_view: The parsed view for the triggering event.
            conversation_metadata: Metadata with the conversation ID.
            installation_token: GitHub installation access token.
            solvability_report: Optional solvability analysis to include.

        Returns:
            The ID of the created comment.
        """
        conversation_url = CONVERSATION_URL_TEMPLATE.format(
            conversation_metadata.conversation_id
        )

        message = format_progress_message(
            username=conversation_metadata.created_by,
            conversation_url=conversation_url,
            solvability_report=solvability_report,
        )

        # Determine if this is an inline PR comment reply
        in_reply_to: Optional[int] = None
        if github_view.is_inline_comment() and hasattr(github_view, "comment_id"):
            in_reply_to = github_view.comment_id

        comment_id = self._github_client.post_comment(
            token=installation_token,
            full_repo_name=github_view.get_repository(),
            issue_number=github_view.get_issue_number(),
            body=message,
            in_reply_to=in_reply_to,
        )

        logger.info(
            "Posted progress notification on %s#%d (comment=%d, conversation=%s)",
            github_view.get_repository(),
            github_view.get_issue_number(),
            comment_id,
            conversation_metadata.conversation_id,
        )

        return comment_id
