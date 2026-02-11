"""
Step 8: Agent Execution and Summary Callback.

Handles the post-execution callback when an agent finishes its work. Requests
a summary of actions taken from the conversation server and posts it back to
the originating GitHub issue or PR.

Corresponds to: GithubV1CallbackProcessor.__call__(), _request_summary(), _post_summary_to_github()
Source reference: enterprise/integrations/github/github_v1_callback_processor.py:L38-107, L232-293, L130-152
"""

import logging
from typing import Any, Optional

import httpx

from src.models.views import ConversationMetadata, ResolverViewInterface
from src.utils.constants import CONVERSATION_API_URL, SESSION_API_KEY
from src.utils.github_client import GitHubAppClient
from src.utils.helpers import get_summary_instruction

logger = logging.getLogger(__name__)


class CallbackProcessor:
    """
    Processes agent completion events and posts summaries to GitHub.

    When an agent finishes executing, this processor:
    1. Queries the conversation server for a summary of actions taken.
    2. Formats the summary as a GitHub comment.
    3. Posts the summary back to the originating issue or PR.
    """

    def __init__(
        self,
        github_client: GitHubAppClient,
        api_url: str = "",
        session_api_key: str = "",
    ) -> None:
        """
        Args:
            github_client: GitHub API client for posting comments.
            api_url: Conversation server API URL.
            session_api_key: API key for the conversation server.
        """
        self._github_client = github_client
        self._api_url = api_url or CONVERSATION_API_URL
        self._session_api_key = session_api_key or SESSION_API_KEY

    async def process_completion(
        self,
        conversation_id: str,
        github_view: ResolverViewInterface,
        installation_token: str,
    ) -> Optional[str]:
        """
        Handle an agent execution completion event.

        Requests a summary from the agent, then posts it to GitHub.

        Args:
            conversation_id: The completed conversation's ID.
            github_view: The original event view for posting the response.
            installation_token: GitHub installation access token.

        Returns:
            The summary text if successful, None otherwise.
        """
        logger.info(
            "Processing completion callback for conversation %s on %s#%d",
            conversation_id,
            github_view.get_repository(),
            github_view.get_issue_number(),
        )

        # Request summary from the agent
        summary = await self._request_summary(conversation_id)

        if not summary:
            error_msg = (
                "The agent completed but was unable to generate a summary. "
                f"You can view the full conversation at the link above."
            )
            self._post_to_github(github_view, installation_token, error_msg)
            return None

        # Post summary to GitHub
        self._post_to_github(github_view, installation_token, summary)
        return summary

    async def _request_summary(self, conversation_id: str) -> Optional[str]:
        """
        Request a summary of the agent's actions from the conversation server.

        Sends a summary instruction to the agent via the ask_agent endpoint
        and waits for the response.

        Args:
            conversation_id: The conversation to summarize.

        Returns:
            The summary text, or None if the request fails.
        """
        url = (
            f"{self._api_url}/conversations/{conversation_id}/ask_agent"
        )
        instruction = get_summary_instruction()

        try:
            async with httpx.AsyncClient(timeout=120.0) as client:
                response = await client.post(
                    url,
                    json={"message": instruction},
                    headers={
                        "Authorization": f"Bearer {self._session_api_key}",
                        "Content-Type": "application/json",
                    },
                )
                response.raise_for_status()
                data = response.json()
                summary = data.get("response", "")

                if summary:
                    logger.info(
                        "Received summary for conversation %s (%d chars)",
                        conversation_id,
                        len(summary),
                    )
                return summary or None

        except httpx.TimeoutException:
            logger.warning(
                "Summary request timed out for conversation %s", conversation_id
            )
            return None
        except Exception:
            logger.exception(
                "Failed to request summary for conversation %s", conversation_id
            )
            return None

    def _post_to_github(
        self,
        github_view: ResolverViewInterface,
        installation_token: str,
        body: str,
    ) -> None:
        """
        Post the summary or error message to GitHub.

        Handles both regular issue/PR comments and inline PR review replies.

        Args:
            github_view: The original event view.
            installation_token: GitHub installation access token.
            body: The comment body (summary or error message).
        """
        in_reply_to: Optional[int] = None
        if github_view.is_inline_comment() and hasattr(github_view, "comment_id"):
            in_reply_to = github_view.comment_id

        self._github_client.post_comment(
            token=installation_token,
            full_repo_name=github_view.get_repository(),
            issue_number=github_view.get_issue_number(),
            body=body,
            in_reply_to=in_reply_to,
        )

        logger.info(
            "Posted summary to %s#%d",
            github_view.get_repository(),
            github_view.get_issue_number(),
        )
