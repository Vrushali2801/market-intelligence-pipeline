"""SQLAlchemy ORM models and session setup for SQLite."""

import os
from datetime import datetime

from sqlalchemy import (
    Boolean,
    Column,
    DateTime,
    Float,
    ForeignKey,
    Integer,
    String,
    Text,
    create_engine,
)
from sqlalchemy import event
from sqlalchemy.orm import DeclarativeBase, Session, relationship, sessionmaker

DATABASE_URL = os.getenv("DATABASE_URL", "sqlite:///./data/trends.db")

engine = create_engine(
    DATABASE_URL,
    connect_args={
        "check_same_thread": False,
        "timeout": 30,  # wait up to 30s for a lock instead of failing immediately
    },
)


@event.listens_for(engine, "connect")
def _set_wal_mode(conn, _):
    """WAL mode: readers don't block writers and writers don't block readers."""
    conn.execute("PRAGMA journal_mode=WAL")
    conn.execute("PRAGMA synchronous=NORMAL")

SessionLocal = sessionmaker(bind=engine, autoflush=False)


class Base(DeclarativeBase):
    pass


class PipelineRun(Base):
    __tablename__ = "pipeline_runs"

    id = Column(Integer, primary_key=True, index=True)
    run_id = Column(String, unique=True, nullable=False, index=True)
    status = Column(String, nullable=False, default="running")
    article_count = Column(Integer, default=0)
    processed_count = Column(Integer, default=0)
    keywords = Column(Text, nullable=True)  # comma-separated keywords for this run
    started_at = Column(DateTime, default=datetime.utcnow)
    completed_at = Column(DateTime, nullable=True)

    articles = relationship("Article", back_populates="run")


class Article(Base):
    __tablename__ = "articles"

    id = Column(Integer, primary_key=True, index=True)
    url = Column(String, unique=True, nullable=False, index=True)
    title = Column(String, nullable=False)
    source = Column(String)
    published_at = Column(String)
    cleaned_text = Column(Text)
    relevance_score = Column(Float, nullable=True)
    created_at = Column(DateTime, default=datetime.utcnow)
    run_id = Column(String, ForeignKey("pipeline_runs.run_id"))

    run = relationship("PipelineRun", back_populates="articles")
    trend_card = relationship("TrendCard", back_populates="article", uselist=False)


class TrendCard(Base):
    __tablename__ = "trend_cards"

    id = Column(Integer, primary_key=True, index=True)
    article_id = Column(Integer, ForeignKey("articles.id"))
    title = Column(String, nullable=False)
    domain = Column(String)
    summary = Column(Text)
    why_it_matters = Column(Text)
    time_horizon = Column(String)
    recommended_action = Column(String)
    relevance_score = Column(Float)
    faithfulness_score = Column(Float, nullable=True)
    needs_review = Column(Boolean, default=False)
    source = Column(String)
    url = Column(String)
    published_at = Column(String)
    created_at = Column(DateTime, default=datetime.utcnow)
    run_id = Column(String)

    article = relationship("Article", back_populates="trend_card")
    evaluations = relationship("Evaluation", back_populates="trend_card")


class Evaluation(Base):
    __tablename__ = "evaluations"

    id = Column(Integer, primary_key=True, index=True)
    trend_card_id = Column(Integer, ForeignKey("trend_cards.id"))
    faithful = Column(Boolean)
    faithfulness_score = Column(Float)
    issues = Column(Text)
    model_used = Column(String)
    latency_ms = Column(Float)
    created_at = Column(DateTime, default=datetime.utcnow)

    trend_card = relationship("TrendCard", back_populates="evaluations")


def get_db() -> Session:
    """Yield a synchronous DB session."""
    db = SessionLocal()
    try:
        yield db
    finally:
        db.close()


def init_db() -> None:
    """Create all tables if they don't exist."""
    os.makedirs("data", exist_ok=True)
    Base.metadata.create_all(bind=engine)
