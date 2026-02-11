#!/usr/bin/env python3
"""
Process a GitHub webhook event through the full pipeline.

Usage:
    # Process a webhook payload from a JSON file:
    python scripts/process_webhook.py --payload examples/issue_labeled.json

    # Process from stdin (for piping from curl or a webhook relay):
    cat payload.json | python scripts/process_webhook.py --stdin

    # With explicit configuration:
    python scripts/process_webhook.py \\
        --payload examples/issue_labeled.json \\
        --config config/local.yaml

    # Show help:
    python scripts/process_webhook.py --help
"""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

# Add project root to path
sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

from src.pipeline import WebhookEventPipeline

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s | %(levelname)s | %(name)s | %(message)s",
)
logger = logging.getLogger(__name__)


def load_config(config_path: str) -> dict:
    """Load pipeline configuration from a YAML file."""
    try:
        import yaml
    except ImportError:
        logger.warning("PyYAML not installed; using defaults. Install with: pip install pyyaml")
        return {}

    path = Path(config_path)
    if not path.exists():
        logger.warning("Config file not found: %s, using defaults", config_path)
        return {}

    with open(path) as f:
        return yaml.safe_load(f) or {}


def build_pipeline(config: dict) -> WebhookEventPipeline:
    """Create a pipeline from a configuration dictionary."""
    github_cfg = config.get("github", {})
    server_cfg = config.get("server", {})
    llm_cfg = config.get("llm", {})
    features = config.get("features", {})

    return WebhookEventPipeline.from_config(
        app_id=github_cfg.get("app_id", ""),
        private_key=github_cfg.get("private_key", ""),
        webhook_secret=github_cfg.get("webhook_secret", ""),
        api_url=server_cfg.get("conversation_api_url", ""),
        session_api_key=server_cfg.get("session_api_key", ""),
        llm_model=llm_cfg.get("model", ""),
        llm_api_key=llm_cfg.get("api_key", ""),
        llm_base_url=llm_cfg.get("base_url", ""),
        enable_solvability=features.get("enable_solvability_analysis", True),
    )


async def run(payload: dict, config: dict) -> None:
    """Run the pipeline on a single webhook payload."""
    pipeline = build_pipeline(config)
    result = await pipeline.process(payload)

    if result.success:
        logger.info("Pipeline succeeded")
        if result.conversation_id:
            logger.info("  Conversation ID: %s", result.conversation_id)
        if result.repository:
            logger.info("  Repository: %s", result.repository)
        if result.issue_number:
            logger.info("  Issue/PR: #%d", result.issue_number)
        if result.solvability_report:
            logger.info("  Solvability report generated")
    else:
        logger.error("Pipeline failed: %s", result.error)
        sys.exit(1)


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--payload",
        type=str,
        help="Path to a JSON file containing the webhook payload",
    )
    parser.add_argument(
        "--stdin",
        action="store_true",
        help="Read the webhook payload from stdin",
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/default.yaml",
        help="Path to the YAML configuration file (default: config/default.yaml)",
    )
    args = parser.parse_args()

    if not args.payload and not args.stdin:
        parser.error("Either --payload or --stdin must be specified")

    # Load payload
    if args.stdin:
        payload = json.load(sys.stdin)
    else:
        payload_path = Path(args.payload)
        if not payload_path.exists():
            logger.error("Payload file not found: %s", args.payload)
            sys.exit(1)
        with open(payload_path) as f:
            payload = json.load(f)

    # Load config
    config = load_config(args.config)

    # Run pipeline
    logger.info("Starting GitHub Webhook Event Processing pipeline...")
    asyncio.run(run(payload, config))
    logger.info("Done.")


if __name__ == "__main__":
    main()
