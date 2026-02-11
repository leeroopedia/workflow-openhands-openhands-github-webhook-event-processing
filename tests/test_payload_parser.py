"""Tests for Step 3: Payload Parsing."""

from unittest.mock import MagicMock

import pytest

from src.models.messages import Message, SourceType
from src.models.views import (
    GithubInlinePRCommentView,
    GithubIssueCommentView,
    GithubIssueView,
    GithubPRCommentView,
)
from src.payload.parser import PayloadParser


def _make_parser() -> PayloadParser:
    mock_client = MagicMock()
    mock_client.get_installation_access_token.return_value = "fake-token"
    mock_gh = MagicMock()
    mock_client.get_github_client.return_value = mock_gh
    # Make get_comments return empty list
    mock_gh.get_repo.return_value.get_issue.return_value.get_comments.return_value = []
    return PayloadParser(github_client=mock_client)


class TestPayloadParser:
    def test_parse_labeled_issue(self):
        parser = _make_parser()
        payload = {
            "action": "labeled",
            "label": {"name": "openhands"},
            "issue": {"number": 10, "title": "Bug fix", "body": "Fix this bug"},
            "repository": {"full_name": "org/repo", "private": False},
            "sender": {"login": "alice", "id": 1},
            "installation": {"id": 999},
        }
        msg = Message(source=SourceType.GITHUB, message=payload)
        view = parser.parse(msg)

        assert isinstance(view, GithubIssueView)
        assert view.issue_number == 10
        assert view.title == "Bug fix"
        assert view.full_repo_name == "org/repo"

    def test_parse_issue_comment(self):
        parser = _make_parser()
        payload = {
            "action": "created",
            "comment": {"body": "@openhands fix this", "id": 55},
            "issue": {"number": 20, "title": "Error", "body": "Something broke"},
            "repository": {"full_name": "org/repo", "private": False},
            "sender": {"login": "bob", "id": 2},
            "installation": {"id": 888},
        }
        msg = Message(source=SourceType.GITHUB, message=payload)
        view = parser.parse(msg)

        assert isinstance(view, GithubIssueCommentView)
        assert view.comment_id == 55

    def test_parse_pr_comment(self):
        parser = _make_parser()
        payload = {
            "action": "created",
            "comment": {"body": "@openhands review this", "id": 77},
            "issue": {
                "number": 30,
                "title": "Feature PR",
                "body": "New feature",
                "pull_request": {"url": "..."},
            },
            "repository": {"full_name": "org/repo", "private": False},
            "sender": {"login": "carol", "id": 3},
            "installation": {"id": 777},
        }
        msg = Message(source=SourceType.GITHUB, message=payload)
        view = parser.parse(msg)

        assert isinstance(view, GithubPRCommentView)

    def test_parse_inline_pr_comment(self):
        parser = _make_parser()
        payload = {
            "action": "created",
            "comment": {
                "body": "@openhands this line is wrong",
                "id": 88,
                "diff_hunk": "@@ -10,3 +10,3 @@",
                "path": "src/main.py",
                "position": 5,
            },
            "pull_request": {"number": 40, "title": "Refactor", "body": "Cleanup"},
            "repository": {"full_name": "org/repo", "private": False},
            "sender": {"login": "dave", "id": 4},
            "installation": {"id": 666},
        }
        msg = Message(source=SourceType.GITHUB, message=payload)
        view = parser.parse(msg)

        assert isinstance(view, GithubInlinePRCommentView)
        assert view.path == "src/main.py"
        assert view.is_inline_comment() is True

    def test_parse_unsupported_event_raises(self):
        parser = _make_parser()
        payload = {
            "action": "deleted",
            "repository": {"full_name": "org/repo"},
        }
        msg = Message(source=SourceType.GITHUB, message=payload)

        with pytest.raises(ValueError, match="Unsupported event"):
            parser.parse(msg)
