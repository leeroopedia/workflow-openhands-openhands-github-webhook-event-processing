"""GitHub webhook event type models."""

from enum import Enum
from typing import Any, Optional

from pydantic import BaseModel, Field


class EventType(str, Enum):
    """Supported GitHub webhook event types."""

    LABELED_ISSUE = "labeled_issue"
    ISSUE_COMMENT = "issue_comment"
    PR_COMMENT = "pr_comment"
    INLINE_PR_COMMENT = "inline_pr_comment"
    CONVERSATION_STARTER = "conversation_starter"


class GithubWebhookEvent(BaseModel):
    """Base model for a parsed GitHub webhook event."""

    event_type: EventType
    action: str = Field(..., description="GitHub webhook action (created, labeled, etc.)")
    repository_full_name: str = Field(..., description="owner/repo format")
    installation_id: int = Field(..., description="GitHub App installation ID")
    sender_username: str = Field(..., description="GitHub username of the event sender")
    sender_id: int = Field(..., description="GitHub user ID of the sender")
    raw_payload: dict[str, Any] = Field(
        default_factory=dict, description="Original webhook payload"
    )


class IssueEvent(GithubWebhookEvent):
    """Event triggered when an issue is labeled with the OpenHands label."""

    issue_number: int
    issue_title: str
    issue_body: str = ""
    label_name: str = ""


class IssueCommentEvent(GithubWebhookEvent):
    """Event triggered when an issue comment mentions the bot."""

    issue_number: int
    comment_id: int
    comment_body: str
    is_pull_request: bool = False


class PRCommentEvent(GithubWebhookEvent):
    """Event triggered when a PR comment mentions the bot."""

    pr_number: int
    comment_id: int
    comment_body: str


class InlinePRCommentEvent(GithubWebhookEvent):
    """Event triggered for inline PR review comments mentioning the bot."""

    pr_number: int
    comment_id: int
    comment_body: str
    diff_hunk: str = ""
    path: str = ""
    position: Optional[int] = None
