"""
End-to-end pipeline orchestrator for GitHub Webhook Event Processing.

Coordinates all 8 steps of the workflow:
1. Webhook Reception
2. Permission Check
3. Payload Parsing
4. Acknowledgment
5. Solvability Analysis
6. Conversation Creation
7. Progress Notification
8. Agent Summary Callback

This module ties together the individual step implementations and provides
a single entry point for processing webhook events.
"""

import asyncio
import logging
from dataclasses import dataclass
from typing import Optional

from src.acknowledgment.reactor import AcknowledgmentReactor
from src.callback.processor import CallbackProcessor
from src.conversation.creator import ConversationCreator
from src.models.messages import Message
from src.models.views import ConversationMetadata, ResolverViewInterface
from src.notification.notifier import ProgressNotifier
from src.payload.parser import PayloadParser
from src.permissions.checker import PermissionChecker
from src.solvability.analyzer import SolvabilityAnalyzer
from src.utils.constants import ENABLE_SOLVABILITY_ANALYSIS
from src.utils.github_client import GitHubAppClient
from src.webhook.receiver import WebhookReceiver

logger = logging.getLogger(__name__)


@dataclass
class PipelineResult:
    """Result of processing a single webhook event through the pipeline."""

    success: bool
    conversation_id: Optional[str] = None
    repository: Optional[str] = None
    issue_number: Optional[int] = None
    solvability_report: Optional[str] = None
    error: Optional[str] = None


class WebhookEventPipeline:
    """
    Orchestrates the complete GitHub webhook event processing workflow.

    Usage:
        pipeline = WebhookEventPipeline.from_config(config)
        result = await pipeline.process(payload)
    """

    def __init__(
        self,
        receiver: WebhookReceiver,
        permission_checker: PermissionChecker,
        payload_parser: PayloadParser,
        acknowledgment_reactor: AcknowledgmentReactor,
        solvability_analyzer: SolvabilityAnalyzer,
        conversation_creator: ConversationCreator,
        progress_notifier: ProgressNotifier,
        callback_processor: CallbackProcessor,
        enable_solvability: bool = True,
    ) -> None:
        self._receiver = receiver
        self._permission_checker = permission_checker
        self._parser = payload_parser
        self._acknowledgment = acknowledgment_reactor
        self._solvability = solvability_analyzer
        self._conversation = conversation_creator
        self._notifier = progress_notifier
        self._callback = callback_processor
        self._enable_solvability = enable_solvability

    @classmethod
    def from_config(
        cls,
        app_id: str = "",
        private_key: str = "",
        webhook_secret: str = "",
        api_url: str = "",
        session_api_key: str = "",
        llm_model: str = "",
        llm_api_key: str = "",
        llm_base_url: str = "",
        enable_solvability: bool = True,
    ) -> "WebhookEventPipeline":
        """
        Create a pipeline with all components wired together.

        Args:
            app_id: GitHub App ID.
            private_key: GitHub App private key (PEM).
            webhook_secret: Webhook HMAC secret.
            api_url: Conversation server API URL.
            session_api_key: Conversation server API key.
            llm_model: LLM model for solvability analysis.
            llm_api_key: LLM API key.
            llm_base_url: LLM API base URL.
            enable_solvability: Whether to run solvability analysis.

        Returns:
            A fully configured WebhookEventPipeline.
        """
        github_client = GitHubAppClient(app_id=app_id, private_key=private_key)

        return cls(
            receiver=WebhookReceiver(webhook_secret=webhook_secret),
            permission_checker=PermissionChecker(github_client=github_client),
            payload_parser=PayloadParser(github_client=github_client),
            acknowledgment_reactor=AcknowledgmentReactor(github_client=github_client),
            solvability_analyzer=SolvabilityAnalyzer(
                model=llm_model,
                api_key=llm_api_key,
                base_url=llm_base_url,
            ),
            conversation_creator=ConversationCreator(
                api_url=api_url,
                session_api_key=session_api_key,
            ),
            progress_notifier=ProgressNotifier(github_client=github_client),
            callback_processor=CallbackProcessor(
                github_client=github_client,
                api_url=api_url,
                session_api_key=session_api_key,
            ),
            enable_solvability=enable_solvability,
        )

    async def process(
        self,
        payload: dict,
        payload_body: Optional[bytes] = None,
        signature: Optional[str] = None,
        keycloak_user_id: str = "",
    ) -> PipelineResult:
        """
        Process a single GitHub webhook event through all pipeline steps.

        Args:
            payload: Parsed JSON webhook payload.
            payload_body: Raw request body for signature verification.
            signature: X-Hub-Signature-256 header value.
            keycloak_user_id: Authenticated Keycloak user ID.

        Returns:
            PipelineResult indicating success or failure with details.
        """
        # Step 1: Webhook Reception
        try:
            message = self._receiver.receive(payload, payload_body, signature)
        except ValueError as e:
            logger.error("Step 1 (Webhook Reception) failed: %s", e)
            return PipelineResult(success=False, error=str(e))

        # Step 2: Permission Check
        if not self._permission_checker.is_job_requested(message):
            logger.info("Step 2 (Permission Check): event not eligible, skipping")
            return PipelineResult(success=True, error="Event not eligible for processing")

        # Step 3: Payload Parsing
        try:
            github_view = self._parser.parse(message, keycloak_user_id)
        except ValueError as e:
            logger.error("Step 3 (Payload Parsing) failed: %s", e)
            return PipelineResult(success=False, error=str(e))

        repo = github_view.get_repository()
        issue_num = github_view.get_issue_number()

        # Step 4: Acknowledgment
        try:
            installation_token = self._acknowledgment.acknowledge(github_view)
        except Exception as e:
            logger.error("Step 4 (Acknowledgment) failed: %s", e)
            return PipelineResult(
                success=False, repository=repo, issue_number=issue_num, error=str(e)
            )

        # Step 5: Solvability Analysis (optional)
        solvability_report = ""
        if self._enable_solvability and ENABLE_SOLVABILITY_ANALYSIS:
            solvability_report = await self._solvability.analyze(github_view)

        # Step 6: Conversation Creation
        try:
            metadata = await self._conversation.create_conversation(
                github_view=github_view,
                installation_token=installation_token,
                solvability_report=solvability_report,
            )
        except Exception as e:
            logger.error("Step 6 (Conversation Creation) failed: %s", e)
            return PipelineResult(
                success=False, repository=repo, issue_number=issue_num, error=str(e)
            )

        # Step 7: Progress Notification
        try:
            self._notifier.notify(
                github_view=github_view,
                conversation_metadata=metadata,
                installation_token=installation_token,
                solvability_report=solvability_report,
            )
        except Exception as e:
            logger.warning("Step 7 (Progress Notification) failed: %s", e)
            # Non-fatal: conversation was already created

        logger.info(
            "Pipeline completed: conversation=%s repo=%s issue=%d",
            metadata.conversation_id,
            repo,
            issue_num,
        )

        return PipelineResult(
            success=True,
            conversation_id=metadata.conversation_id,
            repository=repo,
            issue_number=issue_num,
            solvability_report=solvability_report or None,
        )

    async def handle_completion(
        self,
        conversation_id: str,
        github_view: ResolverViewInterface,
        installation_token: str,
    ) -> Optional[str]:
        """
        Handle Step 8: Agent completion and summary posting.

        This is called asynchronously when the agent finishes execution,
        typically via a callback webhook or event listener.

        Args:
            conversation_id: The completed conversation's ID.
            github_view: The original event view.
            installation_token: GitHub installation access token.

        Returns:
            The summary text if successful, None otherwise.
        """
        return await self._callback.process_completion(
            conversation_id=conversation_id,
            github_view=github_view,
            installation_token=installation_token,
        )
