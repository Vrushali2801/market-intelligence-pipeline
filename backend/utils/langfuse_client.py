"""Langfuse tracing wrapper. Fails silently if keys are missing or unreachable."""

import logging
import os

logger = logging.getLogger(__name__)

_langfuse = None


def _get_client():
    global _langfuse
    if _langfuse is not None:
        return _langfuse
    public_key = os.getenv("LANGFUSE_PUBLIC_KEY", "")
    secret_key = os.getenv("LANGFUSE_SECRET_KEY", "")
    if not public_key or not secret_key or "your_" in public_key:
        return None
    try:
        from langfuse import Langfuse
        _langfuse = Langfuse(
            public_key=public_key,
            secret_key=secret_key,
            host=os.getenv("LANGFUSE_HOST", "http://langfuse:3000"),
        )
        logger.info("Langfuse client initialised (host=%s)", os.getenv("LANGFUSE_HOST"))
        return _langfuse
    except Exception as exc:
        logger.warning("Langfuse client unavailable: %s", exc)
        return None


def trace_llm_call(
    name: str,
    model: str,
    prompt: str,
    response: str,
    latency_ms: float,
    metadata: dict,
) -> None:
    client = _get_client()
    if client is None:
        return
    try:
        trace = client.trace(name="market-intelligence-pipeline")
        trace.generation(
            name=name,
            model=model,
            input=prompt,
            output=response,
            metadata={**metadata, "latency_ms": latency_ms},
        )
        # No flush here — Langfuse v2 SDK auto-flushes on a background thread.
        # Flushing after every call blocks the pipeline thread unnecessarily.
    except Exception as exc:
        logger.warning("Langfuse trace failed: %s", exc)
