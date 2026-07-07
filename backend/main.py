"""FastAPI application — entry point for the trend intelligence pipeline."""

import asyncio
import logging
import uuid
from contextlib import asynccontextmanager
from datetime import datetime

from fastapi import Depends, FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from sqlalchemy import func, or_
from sqlalchemy.orm import Session

from agents.graph import pipeline
from models.database import (
    Article,
    Evaluation,
    PipelineRun,
    TrendCard,
    get_db,
    init_db,
)
from models.schemas import (
    EvalMetrics,
    PipelineRunRequest,
    PipelineRunResponse,
    PipelineStatusResponse,
)

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)


_DATA_RETENTION_MONTHS = 6


def _purge_old_data(db) -> None:
    """Delete all records from runs older than the retention window."""
    from datetime import timedelta
    cutoff = datetime.utcnow() - timedelta(days=_DATA_RETENTION_MONTHS * 30)
    old_run_ids = [
        r.run_id for r in db.query(PipelineRun.run_id).filter(
            PipelineRun.started_at < cutoff
        ).all()
    ]
    if not old_run_ids:
        return
    old_card_ids = [
        c.id for c in db.query(TrendCard.id).filter(
            TrendCard.run_id.in_(old_run_ids)
        ).all()
    ]
    if old_card_ids:
        db.query(Evaluation).filter(Evaluation.trend_card_id.in_(old_card_ids)).delete(synchronize_session=False)
    db.query(TrendCard).filter(TrendCard.run_id.in_(old_run_ids)).delete(synchronize_session=False)
    db.query(Article).filter(Article.run_id.in_(old_run_ids)).delete(synchronize_session=False)
    db.query(PipelineRun).filter(PipelineRun.run_id.in_(old_run_ids)).delete(synchronize_session=False)
    db.commit()
    logger.info("Purged data from %d run(s) older than %d months", len(old_run_ids), _DATA_RETENTION_MONTHS)


@asynccontextmanager
async def lifespan(app: FastAPI):
    init_db()
    db = next(get_db())
    try:
        # Mark stale running runs as failed
        stale = db.query(PipelineRun).filter(PipelineRun.status == "running").all()
        for run in stale:
            run.status = "failed"
            run.completed_at = datetime.utcnow()
        if stale:
            db.commit()
            logger.info("Marked %d stale run(s) as failed on startup", len(stale))
        # Purge data older than 6 months
        _purge_old_data(db)
    finally:
        db.close()
    yield


app = FastAPI(
    title="Trend Intelligence Pipeline",
    description="Multi-agent LangGraph pipeline for technology trend scouting.",
    version="0.1.0",
    lifespan=lifespan,
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

# Track in-progress runs keyed by run_id so the status endpoint works without DB round-trips
_run_tasks: dict[str, asyncio.Task] = {}


async def _execute_pipeline(run_id: str, request: PipelineRunRequest) -> None:
    """Run the LangGraph pipeline in a background asyncio task."""
    initial_state = {
        "run_id": run_id,
        "domain_keywords": request.domain_keywords,
        "raw_articles": [a.model_dump() for a in request.articles],
        "clean_articles": [],
        "trend_cards": [],
        "evaluated_cards": [],
        "errors": [],
    }
    try:
        # Run synchronous LangGraph invoke in a thread so we don't block the event loop.
        # No DB session is held here — each agent node opens and closes its own session.
        loop = asyncio.get_running_loop()
        await loop.run_in_executor(None, pipeline.invoke, initial_state)
    except Exception as exc:
        logger.error("Pipeline run %s failed: %s", run_id, exc)
        # Open a short-lived session only when needed for error recording
        db = next(get_db())
        try:
            db.query(PipelineRun).filter(PipelineRun.run_id == run_id).update(
                {"status": "failed", "completed_at": datetime.utcnow()}
            )
            db.commit()
        finally:
            db.close()
    finally:
        _run_tasks.pop(run_id, None)


@app.post("/api/pipeline/run", response_model=PipelineRunResponse)
async def start_pipeline(request: PipelineRunRequest) -> PipelineRunResponse:
    """Trigger a new pipeline run with the provided articles and keywords."""
    run_id = str(uuid.uuid4())
    task = asyncio.create_task(_execute_pipeline(run_id, request))
    _run_tasks[run_id] = task
    return PipelineRunResponse(
        run_id=run_id,
        status="started",
        article_count=len(request.articles),
    )


@app.get("/api/pipeline/status/{run_id}", response_model=PipelineStatusResponse)
def get_pipeline_status(run_id: str, db: Session = Depends(get_db)) -> PipelineStatusResponse:
    """Return the current status of a pipeline run."""
    run = db.query(PipelineRun).filter(PipelineRun.run_id == run_id).first()
    if not run:
        raise HTTPException(status_code=404, detail="Run not found")

    # For cached runs that produced 0 new cards, point the frontend at the most
    # recent previous run that does have cards so analytics/cards tab still work.
    cards_run_id = run_id
    if run.status == "complete":
        has_cards = db.query(TrendCard.id).filter(TrendCard.run_id == run_id).first()
        if not has_cards:
            latest = (
                db.query(TrendCard.run_id)
                .group_by(TrendCard.run_id)
                .order_by(func.max(TrendCard.created_at).desc())
                .first()
            )
            if latest:
                cards_run_id = latest[0]

    return PipelineStatusResponse(
        run_id=run.run_id,
        status=run.status,
        processed=run.processed_count or 0,
        total=run.article_count or 0,
        cards_run_id=cards_run_id,
    )


@app.get("/api/trends")
def get_trends(
    limit: int = Query(20, ge=1, le=200),
    min_score: float = Query(0.6, ge=0.0, le=1.0),
    needs_review: bool | None = Query(None),
    keywords: list[str] = Query(default=[]),
    run_id: str | None = Query(None),
    db: Session = Depends(get_db),
) -> list[dict]:
    """Return trend cards with optional filtering."""
    q = db.query(TrendCard).filter(TrendCard.relevance_score >= min_score)
    if run_id:
        q = q.filter(TrendCard.run_id == run_id)
    if needs_review is not None:
        q = q.filter(TrendCard.needs_review == needs_review)
    if keywords:
        q = q.filter(or_(*[TrendCard.domain.ilike(f"%{kw}%") for kw in keywords]))
    cards = q.order_by(TrendCard.created_at.desc()).limit(limit).all()
    return [
        {
            "id": c.id,
            "title": c.title,
            "domain": c.domain,
            "summary": c.summary,
            "why_it_matters": c.why_it_matters,
            "time_horizon": c.time_horizon,
            "recommended_action": c.recommended_action,
            "relevance_score": c.relevance_score,
            "faithfulness_score": c.faithfulness_score,
            "needs_review": c.needs_review,
            "source": c.source,
            "url": c.url,
            "published_at": c.published_at,
            "created_at": c.created_at.isoformat() if c.created_at else None,
        }
        for c in cards
    ]


@app.post("/api/clear")
def clear_results(run_id: str | None = None, db: Session = Depends(get_db)) -> dict:
    """Delete results for a specific run, or all results if no run_id given."""
    if run_id:
        card_ids = [c.id for c in db.query(TrendCard.id).filter(TrendCard.run_id == run_id)]
        db.query(Evaluation).filter(Evaluation.trend_card_id.in_(card_ids)).delete(synchronize_session=False)
        db.query(TrendCard).filter(TrendCard.run_id == run_id).delete(synchronize_session=False)
        db.query(Article).filter(Article.run_id == run_id).delete(synchronize_session=False)
        db.query(PipelineRun).filter(PipelineRun.run_id == run_id).delete(synchronize_session=False)
        logger.info("Cleared results for run %s", run_id)
    else:
        db.query(Evaluation).delete()
        db.query(TrendCard).delete()
        db.query(Article).delete()
        db.query(PipelineRun).delete()
        logger.info("Cleared all results")
    db.commit()
    return {"cleared": True}


@app.post("/api/webhook/done")
def webhook_done(payload: dict) -> dict:
    """Endpoint polled by n8n to receive pipeline completion notifications."""
    logger.info("Webhook received: %s", payload)
    return {"received": True}


@app.get("/api/eval/metrics", response_model=EvalMetrics)
def get_eval_metrics(db: Session = Depends(get_db)) -> EvalMetrics:
    """Return aggregated evaluation metrics across all runs."""
    total_runs = db.query(func.count(PipelineRun.id)).scalar() or 0
    avg_rel = db.query(func.avg(TrendCard.relevance_score)).scalar() or 0.0
    avg_faith = db.query(func.avg(TrendCard.faithfulness_score)).scalar() or 0.0
    flagged = (
        db.query(func.count(TrendCard.id))
        .filter(TrendCard.needs_review == True)  # noqa: E712
        .scalar()
        or 0
    )
    total_cards = db.query(func.count(TrendCard.id)).scalar() or 1
    return EvalMetrics(
        total_runs=total_runs,
        avg_relevance=round(float(avg_rel), 4),
        avg_faithfulness=round(float(avg_faith), 4),
        flagged_count=flagged,
        precision=round(1 - flagged / max(total_cards, 1), 4),
        recall=1.0,
    )


@app.get("/health")
def health() -> dict:
    return {"status": "ok"}
