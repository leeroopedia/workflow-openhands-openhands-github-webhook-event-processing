"""Tests for Step 2: Permission Check."""

from unittest.mock import MagicMock

from src.models.messages import Message, SourceType
from src.permissions.checker import PermissionChecker


def _make_message(payload: dict) -> Message:
    return Message(source=SourceType.GITHUB, message=payload)


def _make_labeled_issue_payload(label: str = "openhands") -> dict:
    return {
        "action": "labeled",
        "label": {"name": label},
        "issue": {"number": 42},
        "repository": {"full_name": "owner/repo"},
        "sender": {"login": "testuser"},
        "installation": {"id": 12345},
    }


def _make_comment_payload(body: str = "Hey @openhands fix this") -> dict:
    return {
        "action": "created",
        "comment": {"body": body, "id": 1},
        "issue": {"number": 42},
        "repository": {"full_name": "owner/repo"},
        "sender": {"login": "testuser"},
        "installation": {"id": 12345},
    }


class TestPermissionChecker:
    def _make_checker(self, has_access: bool = True) -> PermissionChecker:
        mock_client = MagicMock()
        mock_client.get_installation_access_token.return_value = "fake-token"
        mock_client.check_user_write_access.return_value = has_access
        return PermissionChecker(github_client=mock_client)

    def test_labeled_issue_with_write_access(self):
        checker = self._make_checker(has_access=True)
        msg = _make_message(_make_labeled_issue_payload())
        assert checker.is_job_requested(msg) is True

    def test_labeled_issue_wrong_label(self):
        checker = self._make_checker(has_access=True)
        msg = _make_message(_make_labeled_issue_payload(label="bug"))
        assert checker.is_job_requested(msg) is False

    def test_comment_with_bot_mention(self):
        checker = self._make_checker(has_access=True)
        msg = _make_message(_make_comment_payload("@openhands please fix"))
        assert checker.is_job_requested(msg) is True

    def test_comment_without_bot_mention(self):
        checker = self._make_checker(has_access=True)
        msg = _make_message(_make_comment_payload("just a normal comment"))
        assert checker.is_job_requested(msg) is False

    def test_user_without_write_access(self):
        checker = self._make_checker(has_access=False)
        msg = _make_message(_make_labeled_issue_payload())
        assert checker.is_job_requested(msg) is False

    def test_non_github_source_rejected(self):
        checker = self._make_checker()
        msg = Message(source=SourceType.OPENHANDS, message={"action": "labeled"})
        assert checker.is_job_requested(msg) is False

    def test_suggestions_filtered_out(self):
        checker = self._make_checker(has_access=True)
        body = (
            "Looks like there are a few issues preventing this PR from being merged! "
            "@openhands fix them"
        )
        msg = _make_message(_make_comment_payload(body))
        assert checker.is_job_requested(msg) is False
