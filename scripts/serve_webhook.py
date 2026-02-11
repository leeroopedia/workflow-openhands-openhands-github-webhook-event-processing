#!/usr/bin/env python3
"""
Run a lightweight HTTP server that receives GitHub webhook events.

This server exposes a POST /webhook endpoint that feeds incoming payloads
into the processing pipeline. Useful for local development and testing
with tools like ngrok or smee.io.

Usage:
    python scripts/serve_webhook.py --port 8000
    python scripts/serve_webhook.py --config config/local.yaml --port 8080
    python scripts/serve_webhook.py --help
"""

import argparse
import asyncio
import json
import logging
import sys
from pathlib import Path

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
        return {}
    path = Path(config_path)
    if not path.exists():
        return {}
    with open(path) as f:
        return yaml.safe_load(f) or {}


def main() -> None:
    parser = argparse.ArgumentParser(
        description=__doc__,
        formatter_class=argparse.RawDescriptionHelpFormatter,
    )
    parser.add_argument(
        "--port",
        type=int,
        default=8000,
        help="Port to listen on (default: 8000)",
    )
    parser.add_argument(
        "--host",
        type=str,
        default="0.0.0.0",
        help="Host to bind to (default: 0.0.0.0)",
    )
    parser.add_argument(
        "--config",
        type=str,
        default="config/default.yaml",
        help="Path to the YAML configuration file",
    )
    args = parser.parse_args()

    try:
        from fastapi import FastAPI, Request, Response
        import uvicorn
    except ImportError:
        logger.error(
            "FastAPI and uvicorn are required for the webhook server. "
            "Install with: pip install fastapi uvicorn"
        )
        sys.exit(1)

    config = load_config(args.config)
    github_cfg = config.get("github", {})
    server_cfg = config.get("server", {})
    llm_cfg = config.get("llm", {})
    features = config.get("features", {})

    pipeline = WebhookEventPipeline.from_config(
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

    app = FastAPI(title="GitHub Webhook Event Processor")

    @app.post("/webhook")
    async def handle_webhook(request: Request) -> Response:
        """Receive and process a GitHub webhook event."""
        body = await request.body()
        signature = request.headers.get("X-Hub-Signature-256", "")

        try:
            payload = json.loads(body)
        except json.JSONDecodeError:
            return Response(content="Invalid JSON", status_code=400)

        result = await pipeline.process(
            payload=payload,
            payload_body=body,
            signature=signature if signature else None,
        )

        if result.success:
            return Response(
                content=json.dumps({
                    "status": "ok",
                    "conversation_id": result.conversation_id,
                }),
                status_code=200,
                media_type="application/json",
            )
        else:
            return Response(
                content=json.dumps({"status": "error", "error": result.error}),
                status_code=422,
                media_type="application/json",
            )

    @app.get("/health")
    async def health_check() -> dict:
        return {"status": "healthy"}

    logger.info("Starting webhook server on %s:%d", args.host, args.port)
    uvicorn.run(app, host=args.host, port=args.port)


if __name__ == "__main__":
    main()
