"""
Step 6: Conversation Creation.

Initializes a new agent conversation by creating metadata records, rendering
instruction templates, and setting up the agent session in a sandboxed runtime.

Corresponds to: GithubIssue.initialize_new_conversation(), create_new_conversation()
Source reference: enterprise/integrations/github/github_view.py:L163-193, L215-294
"""

import logging
from typing import Any, Optional

import httpx

from src.models.views import ConversationMetadata, ResolverViewInterface
from src.utils.constants import CONVERSATION_API_URL, SESSION_API_KEY

logger = logging.getLogger(__name__)


class ConversationCreator:
    """
    Creates agent conversations from parsed GitHub webhook views.

    Handles both V0 (legacy direct API) and V1 (app conversation) paths.
    The conversation runs inside a remote sandboxed container with
    provider tokens and custom secrets injected.
    """

    def __init__(
        self,
        api_url: str = "",
        session_api_key: str = "",
    ) -> None:
        """
        Args:
            api_url: Base URL of the conversation API server.
            session_api_key: API key for authenticating with the conversation server.
        """
        self._api_url = api_url or CONVERSATION_API_URL
        self._session_api_key = session_api_key or SESSION_API_KEY

    async def create_conversation(
        self,
        github_view: ResolverViewInterface,
        installation_token: str,
        solvability_report: str = "",
    ) -> ConversationMetadata:
        """
        Initialize a new agent conversation for the given GitHub event.

        Creates the conversation metadata, sends the initial context to the
        conversation server, and registers the callback processor for handling
        agent completion events.

        Args:
            github_view: The parsed view with full event context.
            installation_token: GitHub installation access token.
            solvability_report: Optional solvability analysis to include.

        Returns:
            ConversationMetadata with the assigned conversation_id.
        """
        metadata = github_view.get_conversation_metadata()

        # Build the initial message for the agent
        initial_message = self._build_initial_message(
            github_view, solvability_report
        )

        # Create conversation via API
        await self._create_via_api(metadata, initial_message, installation_token)

        logger.info(
            "Created conversation %s for %s#%d",
            metadata.conversation_id,
            github_view.get_repository(),
            github_view.get_issue_number(),
        )

        return metadata

    def _build_initial_message(
        self,
        github_view: ResolverViewInterface,
        solvability_report: str = "",
    ) -> str:
        """
        Build the initial instruction message for the agent.

        Includes the issue/PR title, description, previous comments,
        and optional solvability report as context.

        Args:
            github_view: The parsed view with event context.
            solvability_report: Optional solvability analysis.

        Returns:
            Formatted initial message string.
        """
        parts = [
            f"# {github_view.get_title()}",
            "",
            github_view.get_description(),
        ]

        comments = github_view.get_previous_comments()
        if comments:
            parts.append("")
            parts.append("## Previous Discussion")
            for comment in comments:
                parts.append(f"**@{comment.author}:** {comment.body}")

        if solvability_report:
            parts.append("")
            parts.append("## Solvability Analysis")
            parts.append(solvability_report)

        return "\n".join(parts)

    async def _create_via_api(
        self,
        metadata: ConversationMetadata,
        initial_message: str,
        installation_token: str,
    ) -> None:
        """
        Create a conversation through the conversation server API.

        Args:
            metadata: Conversation metadata with ID and linking info.
            initial_message: The initial context message for the agent.
            installation_token: GitHub token for the agent to use.

        Raises:
            httpx.HTTPStatusError: If the API call fails.
        """
        url = f"{self._api_url}/conversations"

        payload: dict[str, Any] = {
            "conversation_id": metadata.conversation_id,
            "initial_message": initial_message,
            "metadata": {
                "issue_number": metadata.issue_number,
                "repository": metadata.repository,
                "installation_id": metadata.installation_id,
                "created_by": metadata.created_by,
            },
            "github_token": installation_token,
        }

        async with httpx.AsyncClient(timeout=30.0) as client:
            response = await client.post(
                url,
                json=payload,
                headers={
                    "Authorization": f"Bearer {self._session_api_key}",
                    "Content-Type": "application/json",
                },
            )
            response.raise_for_status()

        logger.debug(
            "Conversation %s created via API at %s",
            metadata.conversation_id,
            url,
        )
