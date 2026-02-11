"""
Step 5: Solvability Analysis.

Runs an LLM-based solvability analysis on the issue to estimate difficulty
and feasibility before committing compute resources to a full agent session.

Corresponds to: summarize_issue_solvability()
Source reference: enterprise/integrations/github/github_solvability.py:L63-183
"""

import asyncio
import logging
from typing import Optional

import httpx

from src.models.views import ResolverViewInterface
from src.utils.constants import (
    LLM_API_KEY,
    LLM_BASE_URL,
    LLM_MODEL,
    SOLVABILITY_TIMEOUT,
)

logger = logging.getLogger(__name__)

SOLVABILITY_SYSTEM_PROMPT = """\
You are an expert software engineer analyzing a GitHub issue for solvability.

Given the issue context (title, body, comments, labels), provide a brief assessment:
1. **Feasibility**: Can this be solved programmatically? (High/Medium/Low)
2. **Complexity**: Estimated complexity (Simple/Moderate/Complex)
3. **Key Challenges**: 1-2 sentence summary of potential difficulties.

Keep the response concise (3-5 lines). Use markdown formatting."""


class SolvabilityAnalyzer:
    """
    Analyzes GitHub issues for solvability using an LLM.

    Gathers issue context (title, body, comments, labels) and runs it through
    an LLM classifier to generate a brief feasibility report. This report is
    included in the acknowledgment message posted to GitHub.
    """

    def __init__(
        self,
        model: str = "",
        api_key: str = "",
        base_url: str = "",
        timeout: float = 0,
    ) -> None:
        """
        Args:
            model: LLM model identifier (e.g., "gpt-4").
            api_key: API key for the LLM service.
            base_url: Base URL for the LLM API.
            timeout: Maximum time in seconds for the analysis.
        """
        self._model = model or LLM_MODEL
        self._api_key = api_key or LLM_API_KEY
        self._base_url = base_url or LLM_BASE_URL
        self._timeout = timeout or SOLVABILITY_TIMEOUT

    def _build_issue_context(self, github_view: ResolverViewInterface) -> str:
        """
        Build a textual summary of the issue context for the LLM.

        Args:
            github_view: The parsed view with issue/PR details.

        Returns:
            A formatted string with the issue context.
        """
        parts = [
            f"**Title:** {github_view.get_title()}",
            f"\n**Description:**\n{github_view.get_description()}",
        ]

        comments = github_view.get_previous_comments()
        if comments:
            parts.append("\n**Previous Comments:**")
            for comment in comments[:10]:  # Limit to 10 most recent
                parts.append(f"- @{comment.author}: {comment.body[:500]}")

        return "\n".join(parts)

    async def analyze(
        self,
        github_view: ResolverViewInterface,
        user_token: str = "",
    ) -> str:
        """
        Run solvability analysis on a GitHub issue or PR.

        Args:
            github_view: The parsed view with issue/PR details.
            user_token: GitHub user token for additional API access.

        Returns:
            A markdown-formatted solvability summary, or an empty string
            if analysis fails or times out.
        """
        context = self._build_issue_context(github_view)

        if not self._api_key:
            logger.warning("LLM API key not configured; skipping solvability analysis")
            return ""

        try:
            result = await asyncio.wait_for(
                self._call_llm(context),
                timeout=self._timeout,
            )
            logger.info(
                "Solvability analysis completed for %s#%d",
                github_view.get_repository(),
                github_view.get_issue_number(),
            )
            return result
        except asyncio.TimeoutError:
            logger.warning(
                "Solvability analysis timed out after %.0fs for %s#%d",
                self._timeout,
                github_view.get_repository(),
                github_view.get_issue_number(),
            )
            return ""
        except Exception:
            logger.exception(
                "Solvability analysis failed for %s#%d",
                github_view.get_repository(),
                github_view.get_issue_number(),
            )
            return ""

    async def _call_llm(self, context: str) -> str:
        """
        Send the issue context to the LLM for solvability classification.

        Args:
            context: Formatted issue context string.

        Returns:
            The LLM's solvability assessment as markdown text.
        """
        url = f"{self._base_url}/chat/completions"

        async with httpx.AsyncClient(timeout=self._timeout) as client:
            response = await client.post(
                url,
                headers={
                    "Authorization": f"Bearer {self._api_key}",
                    "Content-Type": "application/json",
                },
                json={
                    "model": self._model,
                    "messages": [
                        {"role": "system", "content": SOLVABILITY_SYSTEM_PROMPT},
                        {"role": "user", "content": context},
                    ],
                    "max_tokens": 300,
                    "temperature": 0.3,
                },
            )
            response.raise_for_status()
            data = response.json()
            return data["choices"][0]["message"]["content"]
