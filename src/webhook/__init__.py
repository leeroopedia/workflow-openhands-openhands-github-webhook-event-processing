"""Step 1: Webhook Reception — receives and validates incoming GitHub webhook payloads."""

from src.webhook.receiver import WebhookReceiver

__all__ = ["WebhookReceiver"]
