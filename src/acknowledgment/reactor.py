"""
Step 4: Acknowledgment.

Adds an emoji reaction to the triggering issue or comment to signal that
the system has received and is processing the request. Also obtains and
caches the installation access token for subsequent API calls.

Corresponds to: GithubManager._add_reaction(), _get_installation_access_token()
Source reference: enterprise/integrations/github/github_manager.py:L77-101, L70-75
"""

import logging
from typing import Optional

from src.models.views import ResolverViewInterface
from src.utils.github_client import GitHubAppClient

logger = logging.getLogger(__name__)


class AcknowledgmentReactor:
    """
    Acknowledges receipt of a webhook event by adding a reaction on GitHub.

    The "eyes" emoji is the default, providing immediate visual feedback that
    the bot has seen the request and is working on it.
    """

    def __init__(self, github_client: GitHubAppClient) -> None:
        self._github_client = github_client
        self._token_cache: dict[int, str] = {}

    def get_installation_token(self, installation_id: int) -> str:
        """
        Get (or cache) an installation access token.

        Args:
            installation_id: GitHub App installation ID.

        Returns:
            A short-lived installation access token.
        """
        if installation_id not in self._token_cache:
            self._token_cache[installation_id] = (
                self._github_client.get_installation_access_token(installation_id)
            )
        return self._token_cache[installation_id]

    def acknowledge(
        self,
        github_view: ResolverViewInterface,
        reaction: str = "eyes",
    ) -> str:
        """
        Add an acknowledgment reaction to the triggering event.

        Args:
            github_view: The parsed view representing the webhook event.
            reaction: Emoji reaction name (default: "eyes").

        Returns:
            The installation access token (for reuse by subsequent steps).
        """
        installation_id = github_view.get_installation_id()
        token = self.get_installation_token(installation_id)

        comment_id: Optional[int] = None
        if hasattr(github_view, "comment_id") and github_view.comment_id:
            comment_id = github_view.comment_id

        self._github_client.add_reaction(
            token=token,
            full_repo_name=github_view.get_repository(),
            issue_number=github_view.get_issue_number(),
            reaction=reaction,
            comment_id=comment_id,
        )

        logger.info(
            "Acknowledged event on %s#%d with '%s' reaction",
            github_view.get_repository(),
            github_view.get_issue_number(),
            reaction,
        )

        return token
