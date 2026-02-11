"""Tests for Step 1: Webhook Reception."""

import hashlib
import hmac

import pytest

from src.models.messages import SourceType
from src.webhook.receiver import WebhookReceiver


def _make_payload(repo: str = "owner/repo", action: str = "created") -> dict:
    return {
        "action": action,
        "repository": {"full_name": repo},
        "sender": {"login": "testuser", "id": 123},
    }


class TestWebhookReceiver:
    def test_receive_wraps_payload_as_message(self):
        receiver = WebhookReceiver()
        payload = _make_payload()
        message = receiver.receive(payload)

        assert message.source == SourceType.GITHUB
        assert message.message == payload
        assert message.ephemeral is False

    def test_receive_with_valid_signature(self):
        secret = "test-secret"
        receiver = WebhookReceiver(webhook_secret=secret)
        payload = _make_payload()

        import json

        body = json.dumps(payload).encode("utf-8")
        sig = "sha256=" + hmac.new(
            secret.encode("utf-8"), body, hashlib.sha256
        ).hexdigest()

        message = receiver.receive(payload, payload_body=body, signature=sig)
        assert message.source == SourceType.GITHUB

    def test_receive_with_invalid_signature_raises(self):
        receiver = WebhookReceiver(webhook_secret="correct-secret")
        payload = _make_payload()

        import json

        body = json.dumps(payload).encode("utf-8")

        with pytest.raises(ValueError, match="signature verification failed"):
            receiver.receive(payload, payload_body=body, signature="sha256=invalid")

    def test_receive_without_secret_skips_verification(self):
        receiver = WebhookReceiver(webhook_secret="")
        payload = _make_payload()
        # Should not raise even with signature provided
        message = receiver.receive(payload)
        assert message.source == SourceType.GITHUB
