"""
Step 3: Webhook Payload Parsing.

Creates structured view objects from raw webhook payloads using the factory
pattern. Different view classes handle different event types (issue, PR comment,
inline comment).

Corresponds to: GithubFactory.create_github_view_from_payload()
Source reference: enterprise/integrations/github/github_view.py:L741-887
"""

import logging
from typing import Any

from src.models.messages import Message
from src.models.views import (
    Comment,
    GithubInlinePRCommentView,
    GithubIssueCommentView,
    GithubIssueView,
    GithubPRCommentView,
    ResolverViewInterface,
)
from src.utils.constants import BOT_MENTION, OH_LABEL
from src.utils.github_client import GitHubAppClient
from src.utils.helpers import has_exact_mention

logger = logging.getLogger(__name__)


class PayloadParser:
    """
    Factory that creates structured view objects from GitHub webhook payloads.

    Determines the event type and delegates to the appropriate view constructor,
    enriching the view with data fetched from the GitHub API (issue context,
    previous comments, repository metadata).
    """

    def __init__(self, github_client: GitHubAppClient) -> None:
        self._github_client = github_client

    def parse(
        self,
        message: Message,
        keycloak_user_id: str = "",
    ) -> ResolverViewInterface:
        """
        Create a structured view from a webhook message.

        Inspects the payload to determine the event type, then constructs
        the appropriate view object with enriched context.

        Args:
            message: The Message wrapping the webhook payload.
            keycloak_user_id: The authenticated Keycloak user ID.

        Returns:
            A ResolverViewInterface implementation matching the event type.

        Raises:
            ValueError: If the payload does not match any supported event type.
        """
        if not isinstance(message.message, dict):
            raise ValueError("Expected dict payload in message")

        payload = message.message
        action = payload.get("action", "")

        # Labeled issue
        if action == "labeled" and self._is_oh_label(payload):
            return self._create_issue_view(payload, keycloak_user_id)

        # Comment events
        if action == "created":
            comment_body = payload.get("comment", {}).get("body", "")

            if has_exact_mention(comment_body, BOT_MENTION):
                # Inline PR review comment
                if self._is_inline_pr_comment(payload):
                    return self._create_inline_pr_comment_view(
                        payload, keycloak_user_id
                    )

                # PR comment (issue with pull_request key)
                if self._is_pr_comment(payload):
                    return self._create_pr_comment_view(payload, keycloak_user_id)

                # Regular issue comment
                return self._create_issue_comment_view(payload, keycloak_user_id)

        raise ValueError(
            f"Unsupported event: action={action}, "
            f"repo={payload.get('repository', {}).get('full_name', 'unknown')}"
        )

    @staticmethod
    def _is_oh_label(payload: dict[str, Any]) -> bool:
        label_name = payload.get("label", {}).get("name", "").lower()
        return label_name == OH_LABEL

    @staticmethod
    def _is_pr_comment(payload: dict[str, Any]) -> bool:
        issue = payload.get("issue", {})
        return "pull_request" in issue

    @staticmethod
    def _is_inline_pr_comment(payload: dict[str, Any]) -> bool:
        return "pull_request" in payload and "comment" in payload

    def _extract_common_fields(
        self, payload: dict[str, Any], keycloak_user_id: str
    ) -> dict[str, Any]:
        """Extract fields shared across all view types."""
        repo = payload.get("repository", {})
        sender = payload.get("sender", {})
        installation = payload.get("installation", {})

        return {
            "full_repo_name": repo.get("full_name", ""),
            "is_public_repo": not repo.get("private", False),
            "installation_id_value": installation.get("id", 0),
            "user_id": sender.get("id", 0),
            "username": sender.get("login", ""),
            "keycloak_user_id": keycloak_user_id,
            "raw_payload": payload,
        }

    def _fetch_previous_comments(
        self,
        token: str,
        full_repo_name: str,
        issue_number: int,
        max_comments: int = 50,
    ) -> list[Comment]:
        """Fetch previous comments on an issue or PR from the GitHub API."""
        try:
            gh = self._github_client.get_github_client(token)
            repo = gh.get_repo(full_repo_name)
            issue = repo.get_issue(issue_number)
            comments = []
            for gh_comment in issue.get_comments()[:max_comments]:
                comments.append(
                    Comment(
                        id=gh_comment.id,
                        author=gh_comment.user.login if gh_comment.user else "",
                        body=gh_comment.body or "",
                        created_at=(
                            gh_comment.created_at.isoformat()
                            if gh_comment.created_at
                            else ""
                        ),
                    )
                )
            return comments
        except Exception:
            logger.exception(
                "Failed to fetch comments for %s#%d", full_repo_name, issue_number
            )
            return []

    def _create_issue_view(
        self, payload: dict[str, Any], keycloak_user_id: str
    ) -> GithubIssueView:
        """Create a view for a labeled issue event."""
        common = self._extract_common_fields(payload, keycloak_user_id)
        issue = payload.get("issue", {})

        view = GithubIssueView(
            issue_number=issue.get("number", 0),
            title=issue.get("title", ""),
            body=issue.get("body", "") or "",
            **common,
        )

        # Enrich with previous comments
        try:
            token = self._github_client.get_installation_access_token(
                common["installation_id_value"]
            )
            view.previous_comments = self._fetch_previous_comments(
                token, common["full_repo_name"], view.issue_number
            )
        except Exception:
            logger.warning("Could not fetch previous comments for issue view")

        logger.info(
            "Parsed labeled issue view: %s#%d '%s'",
            view.full_repo_name,
            view.issue_number,
            view.title,
        )
        return view

    def _create_issue_comment_view(
        self, payload: dict[str, Any], keycloak_user_id: str
    ) -> GithubIssueCommentView:
        """Create a view for an issue comment event."""
        common = self._extract_common_fields(payload, keycloak_user_id)
        issue = payload.get("issue", {})
        comment = payload.get("comment", {})

        view = GithubIssueCommentView(
            issue_number=issue.get("number", 0),
            title=issue.get("title", ""),
            body=issue.get("body", "") or "",
            comment_id=comment.get("id", 0),
            comment_body=comment.get("body", ""),
            **common,
        )

        logger.info(
            "Parsed issue comment view: %s#%d comment=%d",
            view.full_repo_name,
            view.issue_number,
            view.comment_id,
        )
        return view

    def _create_pr_comment_view(
        self, payload: dict[str, Any], keycloak_user_id: str
    ) -> GithubPRCommentView:
        """Create a view for a PR comment event."""
        common = self._extract_common_fields(payload, keycloak_user_id)
        issue = payload.get("issue", {})
        comment = payload.get("comment", {})

        view = GithubPRCommentView(
            issue_number=issue.get("number", 0),
            title=issue.get("title", ""),
            body=issue.get("body", "") or "",
            comment_id=comment.get("id", 0),
            comment_body=comment.get("body", ""),
            **common,
        )

        logger.info(
            "Parsed PR comment view: %s#%d comment=%d",
            view.full_repo_name,
            view.issue_number,
            view.comment_id,
        )
        return view

    def _create_inline_pr_comment_view(
        self, payload: dict[str, Any], keycloak_user_id: str
    ) -> GithubInlinePRCommentView:
        """Create a view for an inline PR review comment event."""
        common = self._extract_common_fields(payload, keycloak_user_id)
        pr = payload.get("pull_request", {})
        comment = payload.get("comment", {})

        view = GithubInlinePRCommentView(
            issue_number=pr.get("number", 0),
            title=pr.get("title", ""),
            body=pr.get("body", "") or "",
            comment_id=comment.get("id", 0),
            comment_body=comment.get("body", ""),
            diff_hunk=comment.get("diff_hunk", ""),
            path=comment.get("path", ""),
            position=comment.get("position"),
            **common,
        )

        logger.info(
            "Parsed inline PR comment view: %s#%d comment=%d path=%s",
            view.full_repo_name,
            view.issue_number,
            view.comment_id,
            view.path,
        )
        return view
