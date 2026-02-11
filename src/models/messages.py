"""Message and source type models for webhook communication."""

from enum import Enum
from typing import Union

from pydantic import BaseModel, Field


class SourceType(str, Enum):
    """Origin of a message in the integration pipeline."""

    GITHUB = "github"
    OPENHANDS = "openhands"


class UserData(BaseModel):
    """Authenticated user information extracted from webhook payload."""

    user_id: int = Field(..., description="GitHub numeric user ID")
    username: str = Field(..., description="GitHub login username")
    keycloak_user_id: str = Field(
        default="", description="Keycloak identity provider user ID"
    )


class Message(BaseModel):
    """
    Unified message envelope for webhook payloads and outgoing notifications.

    Used throughout the pipeline to wrap both incoming GitHub webhook payloads
    and outgoing messages to be posted back to GitHub.
    """

    source: SourceType = Field(..., description="Origin of the message")
    message: Union[str, dict] = Field(
        ..., description="Payload dict (incoming webhook) or text (outgoing)"
    )
    ephemeral: bool = Field(
        default=False, description="Whether the message is transient"
    )
