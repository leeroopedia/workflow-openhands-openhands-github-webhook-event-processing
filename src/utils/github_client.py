"""
GitHub App authentication and API client utilities.

Provides helpers for obtaining installation access tokens, adding reactions,
and posting comments using PyGithub and the GitHub App private key.
"""

import logging
from typing import Optional

import github
from github import Auth, Github, GithubIntegration

from src.utils.constants import GITHUB_APP_ID, GITHUB_APP_PRIVATE_KEY

logger = logging.getLogger(__name__)


class GitHubAppClient:
    """
    Client for authenticating as a GitHub App and performing API operations.

    Uses the GitHub App's private key to generate installation access tokens,
    which are then used for per-repository API calls.
    """

    def __init__(
        self,
        app_id: str = "",
        private_key: str = "",
    ) -> None:
        self._app_id = app_id or GITHUB_APP_ID
        self._private_key = private_key or GITHUB_APP_PRIVATE_KEY
        self._integration: Optional[GithubIntegration] = None

    def _get_integration(self) -> GithubIntegration:
        """Lazily initialize the GithubIntegration client."""
        if self._integration is None:
            auth = Auth.AppAuth(
                app_id=self._app_id,
                private_key=self._private_key,
            )
            self._integration = GithubIntegration(auth=auth)
        return self._integration

    def get_installation_access_token(self, installation_id: int) -> str:
        """
        Obtain a short-lived installation access token for a given installation.

        Args:
            installation_id: The GitHub App installation ID.

        Returns:
            A short-lived access token string.

        Raises:
            github.GithubException: If token generation fails.
        """
        integration = self._get_integration()
        installation = integration.get_installations()[0]
        # Find the matching installation
        for inst in integration.get_installations():
            if inst.id == installation_id:
                installation = inst
                break
        token = installation.get_access_token()
        logger.debug(
            "Obtained installation access token for installation_id=%d",
            installation_id,
        )
        return token.token

    def get_github_client(self, token: str) -> Github:
        """
        Create an authenticated PyGithub client using an access token.

        Args:
            token: A GitHub access token (installation or user).

        Returns:
            An authenticated Github client instance.
        """
        return Github(auth=Auth.Token(token))

    def add_reaction(
        self,
        token: str,
        full_repo_name: str,
        issue_number: int,
        reaction: str = "eyes",
        comment_id: Optional[int] = None,
    ) -> None:
        """
        Add an emoji reaction to an issue or comment.

        Args:
            token: GitHub access token.
            full_repo_name: Repository in owner/repo format.
            issue_number: The issue or PR number.
            reaction: Reaction emoji name (e.g., "eyes", "+1", "rocket").
            comment_id: If set, react to this specific comment instead of the issue.
        """
        gh = self.get_github_client(token)
        repo = gh.get_repo(full_repo_name)

        if comment_id:
            comment = repo.get_issue(issue_number).get_comment(comment_id)
            comment.create_reaction(reaction)
            logger.info(
                "Added '%s' reaction to comment %d on %s#%d",
                reaction,
                comment_id,
                full_repo_name,
                issue_number,
            )
        else:
            issue = repo.get_issue(issue_number)
            issue.create_reaction(reaction)
            logger.info(
                "Added '%s' reaction to %s#%d",
                reaction,
                full_repo_name,
                issue_number,
            )

    def post_comment(
        self,
        token: str,
        full_repo_name: str,
        issue_number: int,
        body: str,
        in_reply_to: Optional[int] = None,
    ) -> int:
        """
        Post a comment on a GitHub issue or PR.

        Args:
            token: GitHub access token.
            full_repo_name: Repository in owner/repo format.
            issue_number: The issue or PR number.
            body: Markdown comment body.
            in_reply_to: If set, reply to this review comment (for inline PR comments).

        Returns:
            The ID of the created comment.
        """
        gh = self.get_github_client(token)
        repo = gh.get_repo(full_repo_name)

        if in_reply_to:
            pr = repo.get_pull(issue_number)
            review_comment = pr.get_review_comment(in_reply_to)
            reply = review_comment.create_reply(body)
            logger.info(
                "Posted reply to review comment %d on %s#%d",
                in_reply_to,
                full_repo_name,
                issue_number,
            )
            return reply.id
        else:
            issue = repo.get_issue(issue_number)
            comment = issue.create_comment(body)
            logger.info(
                "Posted comment on %s#%d",
                full_repo_name,
                issue_number,
            )
            return comment.id

    def check_user_write_access(
        self,
        token: str,
        full_repo_name: str,
        username: str,
    ) -> bool:
        """
        Check if a user has write (push) access to a repository.

        Args:
            token: GitHub access token (installation token).
            full_repo_name: Repository in owner/repo format.
            username: GitHub login to check.

        Returns:
            True if the user has write or admin permission.
        """
        gh = self.get_github_client(token)
        repo = gh.get_repo(full_repo_name)
        try:
            permission = repo.get_collaborator_permission(username)
            has_access = permission in ("write", "admin")
            logger.info(
                "User '%s' has '%s' permission on %s (access=%s)",
                username,
                permission,
                full_repo_name,
                has_access,
            )
            return has_access
        except github.GithubException:
            logger.warning(
                "Could not check permissions for '%s' on %s",
                username,
                full_repo_name,
            )
            return False
