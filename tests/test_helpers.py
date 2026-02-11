"""Tests for utility helpers."""

from src.utils.helpers import has_exact_mention, format_progress_message


class TestHasExactMention:
    def test_exact_mention(self):
        assert has_exact_mention("Hey @openhands fix this", "@openhands") is True

    def test_mention_at_start(self):
        assert has_exact_mention("@openhands please help", "@openhands") is True

    def test_mention_at_end(self):
        assert has_exact_mention("please fix @openhands", "@openhands") is True

    def test_partial_mention_rejected(self):
        assert has_exact_mention("@openhands-exp test", "@openhands") is False

    def test_no_mention(self):
        assert has_exact_mention("just a comment", "@openhands") is False

    def test_case_insensitive(self):
        assert has_exact_mention("Hey @OpenHands fix", "@openhands") is True


class TestFormatProgressMessage:
    def test_basic_message(self):
        msg = format_progress_message("alice", "https://example.com/conv/123")
        assert "@alice" in msg
        assert "https://example.com/conv/123" in msg

    def test_with_solvability_report(self):
        msg = format_progress_message(
            "bob", "https://example.com/conv/456", "Feasibility: High"
        )
        assert "Solvability Analysis" in msg
        assert "Feasibility: High" in msg
