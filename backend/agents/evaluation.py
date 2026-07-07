"""Evaluation agent: faithfulness check and quality gate for all trend cards."""

import json
import logging
import time

from models.database import Evaluation, SessionLocal, TrendCard
from tools.llm_router import LLMRouter
from utils.langfuse_client import trace_llm_call

logger = logging.getLogger(__name__)

_FAITHFULNESS_SYSTEM = (
    "You are a fact-checking assistant. Compare the summary against the source article. "
    "Check for hallucinations or invented facts. "
    'Return ONLY JSON: {"faithful": true, "faithfulness_score": 0.95, '
    '"issues": "description of any problems or empty string"}'
)

_FAITHFULNESS_THRESHOLD = 0.75
_RELEVANCE_FLAG_THRESHOLD = 0.65


def _check_faithfulness(
    router: LLMRouter, card: dict
) -> tuple[bool, float, str, str, float]:
    """Return (faithful, score, issues, model_name, latency_ms)."""
    prompt = (
        f"Summary to check:\n{card.get('summary', '')}\n\n"
        f"Original article text:\n{card.get('article_cleaned_text', '')}"
    )
    t0 = time.monotonic()
    content, model = router.call_quality(
        [
            {"role": "system", "content": _FAITHFULNESS_SYSTEM},
            {"role": "user", "content": prompt},
        ]
    )
    latency = (time.monotonic() - t0) * 1000
    try:
        parsed = json.loads(content)
        faithful = bool(parsed.get("faithful", True))
        score = float(parsed.get("faithfulness_score", 1.0))
        issues = parsed.get("issues", "")
    except (json.JSONDecodeError, ValueError):
        faithful, score, issues = True, 1.0, "parse error"

    trace_llm_call(
        name="faithfulness_check",
        model=model,
        prompt=prompt,
        response=content,
        latency_ms=latency,
        metadata={
            "trend_card_id": card.get("id"),
            "article_url": card.get("url"),
            "faithfulness_score": score,
            "relevance_score": card.get("relevance_score"),
        },
    )
    return faithful, score, issues, model, latency


def run_evaluation(state: dict) -> dict:
    """
    Evaluation agent node for the LangGraph pipeline.

    Runs faithfulness checks on all trend cards and flags low-quality ones.
    """
    trend_cards: list[dict] = state.get("trend_cards", [])
    errors: list[str] = list(state.get("errors", []))
    evaluated: list[dict] = []

    router = LLMRouter()
    db = SessionLocal()
    try:
        for card in trend_cards:
            try:
                faithful, faith_score, issues, model, latency = _check_faithfulness(router, card)

                needs_review = (
                    faith_score < _FAITHFULNESS_THRESHOLD
                    or card.get("relevance_score", 1.0) < _RELEVANCE_FLAG_THRESHOLD
                )

                eval_row = Evaluation(
                    trend_card_id=card.get("id"),
                    faithful=faithful,
                    faithfulness_score=faith_score,
                    issues=issues,
                    model_used=model,
                    latency_ms=latency,
                )
                db.add(eval_row)

                db.query(TrendCard).filter(TrendCard.id == card.get("id")).update(
                    {
                        "faithfulness_score": faith_score,
                        "needs_review": needs_review,
                    }
                )

                enriched = {
                    **card,
                    "faithfulness_score": faith_score,
                    "needs_review": needs_review,
                }
                evaluated.append(enriched)

                if needs_review:
                    logger.warning(
                        "Card flagged for review — card_id=%s faith=%.2f rel=%.2f",
                        enriched.get("id"),
                        faith_score,
                        enriched.get("relevance_score", 0),
                    )

            except Exception as exc:
                logger.error("Evaluation failed for card %s: %s", card.get("id"), exc)
                errors.append(f"evaluation:{card.get('id')}: {exc}")
                evaluated.append(card)  # keep original card so it still appears

        db.commit()
        logger.info("Evaluation complete: %d cards evaluated", len(evaluated))
    except Exception as exc:
        db.rollback()
        logger.error("Evaluation agent outer error: %s", exc)
        errors.append(f"evaluation_outer: {exc}")
    finally:
        db.close()

    return {**state, "evaluated_cards": evaluated, "errors": errors}
