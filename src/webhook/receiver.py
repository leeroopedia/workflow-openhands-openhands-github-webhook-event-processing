"""
Step 1: Webhook Reception and Validation.

Receives incoming GitHub webhook HTTP payloads, validates their source,
and wraps them as Message objects for downstream processing.

Corresponds to: GithubManager.receive_message()
Source reference: enterprise/integrations/github/github_manager.py:L165-197
"""

import hashlib
import hmac
import logging
from typing import Any, Optional

from src.models.messages import Message, SourceType

logger = logging.getLogger(__name__)


class WebhookReceiver:
    """
    Validates and wraps incoming GitHub webhook payloads.

    Verifies webhook signature authenticity and normalizes the payload
    into a Message object used by all subsequent pipeline steps.
    """

    def __init__(self, webhook_secret: str = "") -> None:
        """
        Args:
            webhook_secret: GitHub webhook secret for HMAC signature verification.
                If empty, signature verification is skipped (development mode).
        """
        self._webhook_secret = webhook_secret

    def verify_signature(self, payload_body: bytes, signature: str) -> bool:
        """
        Verify the GitHub webhook HMAC-SHA256 signature.

        Args:
            payload_body: Raw HTTP request body bytes.
            signature: Value of the X-Hub-Signature-256 header.

        Returns:
            True if the signature is valid or if no secret is configured.
        """
        if not self._webhook_secret:
            logger.warning("Webhook secret not configured; skipping signature check")
            return True

        if not signature:
            logger.warning("No signature provided in request")
            return False

        expected = (
            "sha256="
            + hmac.new(
                self._webhook_secret.encode("utf-8"),
                payload_body,
                hashlib.sha256,
            ).hexdigest()
        )

        is_valid = hmac.compare_digest(expected, signature)
        if not is_valid:
            logger.warning("Webhook signature verification failed")
        return is_valid

    def receive(
        self,
        payload: dict[str, Any],
        payload_body: Optional[bytes] = None,
        signature: Optional[str] = None,
    ) -> Message:
        """
        Receive and validate an incoming GitHub webhook payload.

        This is the entry point of the pipeline. It validates the webhook
        signature (if configured), then wraps the payload in a Message.

        Args:
            payload: Parsed JSON webhook payload dictionary.
            payload_body: Raw request body for signature verification.
            signature: X-Hub-Signature-256 header value.

        Returns:
            A Message object wrapping the webhook payload.

        Raises:
            ValueError: If signature verification fails.
        """
        # Verify signature if body and signature are provided
        if payload_body and signature:
            if not self.verify_signature(payload_body, signature):
                raise ValueError("Webhook signature verification failed")

        message = Message(
            source=SourceType.GITHUB,
            message=payload,
        )

        repo_name = self._extract_repo_name(payload)
        action = payload.get("action", "unknown")
        logger.info(
            "Received GitHub webhook: repo=%s action=%s",
            repo_name,
            action,
        )

        return message

    @staticmethod
    def _extract_repo_name(payload: dict[str, Any]) -> str:
        """Extract the full repository name from a webhook payload."""
        repo = payload.get("repository", {})
        return repo.get("full_name", "unknown/unknown")
