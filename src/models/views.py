"""
Structured view models for GitHub webhook payloads.

Views are the parsed, enriched representations of webhook events that contain
all the context needed to create agent conversations and post results back.
"""

from abc import ABC, abstractmethod
from dataclasses import dataclass, field
from typing import Any, Optional
from uuid import uuid4


@dataclass
class Comment:
    """A GitHub comment with metadata."""

    id: int
    author: str
    body: str
    created_at: str = ""


@dataclass
class ConversationMetadata:
    """Metadata linking an agent conversation to a GitHub event."""

    conversation_id: str = field(default_factory=lambda: str(uuid4()))
    issue_number: int = 0
    repository: str = ""
    installation_id: int = 0
    created_by: str = ""


class ResolverViewInterface(ABC):
    """
    Interface for all GitHub event view types.

    Each view type knows how to initialize a conversation and provide
    context for the agent, regardless of whether the trigger was an issue,
    issue comment, PR comment, or inline PR review comment.
    """

    @abstractmethod
    def get_issue_number(self) -> int:
        """Return the issue or PR number."""
        ...

    @abstractmethod
    def get_repository(self) -> str:
        """Return the full repository name (owner/repo)."""
        ...

    @abstractmethod
    def get_installation_id(self) -> int:
        """Return the GitHub App installation ID."""
        ...

    @abstractmethod
    def get_title(self) -> str:
        """Return the issue or PR title."""
        ...

    @abstractmethod
    def get_description(self) -> str:
        """Return the formatted description for the agent."""
        ...

    @abstractmethod
    def get_previous_comments(self) -> list[Comment]:
        """Return previous comments on the issue or PR."""
        ...

    @abstractmethod
    def is_inline_comment(self) -> bool:
        """Return True if this is an inline PR review comment."""
        ...

    @abstractmethod
    def get_conversation_metadata(self) -> ConversationMetadata:
        """Return metadata for creating a new conversation."""
        ...


@dataclass
class GithubIssueView(ResolverViewInterface):
    """View for labeled issue events."""

    issue_number: int = 0
    installation_id_value: int = 0
    full_repo_name: str = ""
    is_public_repo: bool = True
    user_id: int = 0
    username: str = ""
    keycloak_user_id: str = ""
    title: str = ""
    body: str = ""
    previous_comments: list[Comment] = field(default_factory=list)
    conversation_id: str = field(default_factory=lambda: str(uuid4()))
    v1_enabled: bool = False
    raw_payload: Optional[dict[str, Any]] = None

    def get_issue_number(self) -> int:
        return self.issue_number

    def get_repository(self) -> str:
        return self.full_repo_name

    def get_installation_id(self) -> int:
        return self.installation_id_value

    def get_title(self) -> str:
        return self.title

    def get_description(self) -> str:
        return self.body

    def get_previous_comments(self) -> list[Comment]:
        return self.previous_comments

    def is_inline_comment(self) -> bool:
        return False

    def get_conversation_metadata(self) -> ConversationMetadata:
        return ConversationMetadata(
            conversation_id=self.conversation_id,
            issue_number=self.issue_number,
            repository=self.full_repo_name,
            installation_id=self.installation_id_value,
            created_by=self.username,
        )


@dataclass
class GithubIssueCommentView(GithubIssueView):
    """View for issue comment events."""

    comment_id: int = 0
    comment_body: str = ""


@dataclass
class GithubPRCommentView(GithubIssueCommentView):
    """View for PR comment events."""

    pass


@dataclass
class GithubInlinePRCommentView(GithubPRCommentView):
    """View for inline PR review comment events."""

    diff_hunk: str = ""
    path: str = ""
    position: Optional[int] = None

    def is_inline_comment(self) -> bool:
        return True
