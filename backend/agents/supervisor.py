"""Supervisor agent: initialises the pipeline run and logs start/completion."""

import logging
from datetime import datetime

from models.database import PipelineRun, SessionLocal

logger = logging.getLogger(__name__)


def run_supervisor(state: dict) -> dict:
    """
    Supervisor node — creates a PipelineRun record and validates initial state.

    Runs first in the graph before any agent nodes.
    """
    run_id: str = state.get("run_id", "")
    raw_articles: list[dict] = state.get("raw_articles", [])

    db = SessionLocal()
    try:
        run = PipelineRun(
            run_id=run_id,
            status="running",
            article_count=len(raw_articles),
            processed_count=0,
            keywords=",".join(state.get("domain_keywords", [])),
        )
        db.add(run)
        db.commit()
        logger.info(
            "Pipeline started: run_id=%s articles=%d", run_id, len(raw_articles)
        )
    except Exception as exc:
        db.rollback()
        logger.error("Supervisor DB error: %s", exc)
    finally:
        db.close()

    return {
        **state,
        "clean_articles": [],
        "trend_cards": [],
        "evaluated_cards": [],
        "errors": [],
    }


def run_done(state: dict) -> dict:
    """Final node — marks the pipeline run as complete in the database."""
    run_id: str = state.get("run_id", "")
    evaluated_cards: list[dict] = state.get("evaluated_cards", [])

    db = SessionLocal()
    try:
        db.query(PipelineRun).filter(PipelineRun.run_id == run_id).update(
            {
                "status": "complete",
                "processed_count": len(evaluated_cards),
                "completed_at": datetime.utcnow(),
            }
        )
        db.commit()
        logger.info(
            "Pipeline complete: run_id=%s cards=%d", run_id, len(evaluated_cards)
        )
    except Exception as exc:
        db.rollback()
        logger.error("Done node DB error: %s", exc)
    finally:
        db.close()

    return state
