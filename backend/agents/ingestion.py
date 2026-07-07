"""Ingestion agent: fetches from Google News RSS, cleans HTML, deduplicates, stores."""

import logging
import os
import urllib.parse
from datetime import datetime

import feedparser
from bs4 import BeautifulSoup
from sqlalchemy.orm import Session

from models.database import Article, SessionLocal

logger = logging.getLogger(__name__)

_MAX_CHARS = 2000


def _fetch_google_news(keywords: list[str], max_articles: int = 10) -> list[dict]:
    """Fetch from Google News RSS."""
    query = urllib.parse.quote(" OR ".join(keywords))
    url = f"https://news.google.com/rss/search?q={query}&hl=en-US&gl=US&ceid=US:en"
    try:
        feed = feedparser.parse(url)
        articles = []
        for entry in feed.entries[:max_articles]:
            articles.append({
                "title": entry.get("title", ""),
                "url": entry.get("link", ""),
                "source": entry.get("source", {}).get("title", "Google News"),
                "published_at": entry.get("published", datetime.utcnow().isoformat()),
                "raw_text": BeautifulSoup(
                    entry.get("summary", entry.get("title", "")), "html.parser"
                ).get_text(separator=" "),
            })
        logger.info("Google News: fetched %d articles", len(articles))
        return articles
    except Exception as exc:
        logger.error("Google News fetch failed: %s", exc)
        return []


def _fetch_bing_news(keywords: list[str], max_articles: int = 10) -> list[dict]:
    """Fetch from Bing News RSS (no API key needed)."""
    query = urllib.parse.quote(" OR ".join(keywords))
    url = f"https://www.bing.com/news/search?q={query}&format=rss"
    try:
        feed = feedparser.parse(url)
        articles = []
        for entry in feed.entries[:max_articles]:
            articles.append({
                "title": entry.get("title", ""),
                "url": entry.get("link", ""),
                "source": entry.get("source", {}).get("title", "Bing News"),
                "published_at": entry.get("published", datetime.utcnow().isoformat()),
                "raw_text": BeautifulSoup(
                    entry.get("summary", entry.get("title", "")), "html.parser"
                ).get_text(separator=" "),
            })
        logger.info("Bing News: fetched %d articles", len(articles))
        return articles
    except Exception as exc:
        logger.error("Bing News fetch failed: %s", exc)
        return []


def _fetch_hacker_news(keywords: list[str], max_articles: int = 10) -> list[dict]:
    """Fetch from Hacker News via Algolia API (no API key needed)."""
    import httpx
    query = urllib.parse.quote(" ".join(keywords))
    url = f"https://hn.algolia.com/api/v1/search?query={query}&tags=story&hitsPerPage={max_articles}"
    try:
        resp = httpx.get(url, timeout=10)
        resp.raise_for_status()
        hits = resp.json().get("hits", [])
        articles = []
        for hit in hits:
            story_url = hit.get("url") or f"https://news.ycombinator.com/item?id={hit.get('objectID')}"
            articles.append({
                "title": hit.get("title", ""),
                "url": story_url,
                "source": "Hacker News",
                "published_at": hit.get("created_at", datetime.utcnow().isoformat()),
                "raw_text": hit.get("story_text") or hit.get("title", ""),
            })
        logger.info("Hacker News: fetched %d articles", len(articles))
        return articles
    except Exception as exc:
        logger.error("Hacker News fetch failed: %s", exc)
        return []


def _fetch_currents(keywords: list[str], max_articles: int = 10) -> list[dict]:
    """Fetch from Currents API (requires CURRENTS_API_KEY in env)."""
    import httpx
    api_key = os.getenv("CURRENTS_API_KEY", "")
    if not api_key or "your_" in api_key:
        return []
    query = " ".join(keywords)
    url = "https://api.currentsapi.services/v1/search"
    try:
        resp = httpx.get(url, params={"keywords": query, "apiKey": api_key, "language": "en"}, timeout=10)
        resp.raise_for_status()
        news = resp.json().get("news", [])
        articles = []
        for item in news[:max_articles]:
            articles.append({
                "title": item.get("title", ""),
                "url": item.get("url", ""),
                "source": "Currents API",
                "published_at": item.get("published", datetime.utcnow().isoformat()),
                "raw_text": item.get("description") or item.get("title", ""),
            })
        logger.info("Currents API: fetched %d articles", len(articles))
        return articles
    except Exception as exc:
        logger.error("Currents API fetch failed: %s", exc)
        return []


def _fetch_all_sources(keywords: list[str]) -> list[dict]:
    """Fetch from all sources and deduplicate by URL."""
    all_articles = []
    seen_urls: set[str] = set()

    for article in (
        _fetch_google_news(keywords)
        + _fetch_bing_news(keywords)
        + _fetch_hacker_news(keywords)
        + _fetch_currents(keywords)
    ):
        url = article.get("url", "")
        if url and url not in seen_urls:
            seen_urls.add(url)
            all_articles.append(article)

    logger.info("Total from all sources: %d unique articles", len(all_articles))
    return all_articles


def _clean_text(raw: str) -> str:
    text = BeautifulSoup(raw, "html.parser").get_text(separator=" ")
    return " ".join(text.split())[:_MAX_CHARS]


def _url_exists(db: Session, url: str) -> bool:
    return db.query(Article).filter(Article.url == url).first() is not None


_KEYWORD_CACHE_MONTHS = 6


def _get_previously_searched_keywords(db) -> set[str]:
    """Return keywords searched within the cache window (default 6 months).
    Older results are considered stale and will be re-fetched."""
    from datetime import timedelta
    from models.database import PipelineRun
    cutoff = datetime.utcnow() - timedelta(days=_KEYWORD_CACHE_MONTHS * 30)
    runs = db.query(PipelineRun.keywords).filter(
        PipelineRun.keywords.isnot(None),
        PipelineRun.status == "complete",
        PipelineRun.completed_at >= cutoff,
    ).all()
    searched = set()
    for (kws,) in runs:
        searched.update(k.strip().lower() for k in kws.split(",") if k.strip())
    return searched


def run_ingestion(state: dict) -> dict:
    raw_articles: list[dict] = state.get("raw_articles", [])
    domain_keywords: list[str] = state.get("domain_keywords", [])
    run_id: str = state.get("run_id", "")
    errors: list[str] = list(state.get("errors", []))

    if not raw_articles and domain_keywords:
        # Only fetch RSS for keywords not already in the DB from a previous run
        from models.database import PipelineRun
        tmp_db = SessionLocal()
        try:
            already_searched = _get_previously_searched_keywords(tmp_db)
        finally:
            tmp_db.close()

        new_keywords = [k for k in domain_keywords if k.strip().lower() not in already_searched]
        if new_keywords:
            logger.info("New keywords to fetch: %s (skipping: %s)", new_keywords,
                        [k for k in domain_keywords if k not in new_keywords])
            raw_articles = _fetch_all_sources(new_keywords)
        else:
            logger.info("All keywords already searched — skipping RSS fetch, using DB results")

    clean: list[dict] = []
    db = SessionLocal()
    try:
        for raw in raw_articles:
            url = raw.get("url", "")
            if not url:
                continue
            if _url_exists(db, url):
                logger.debug("Skipping already-processed URL: %s", url)
                continue

            cleaned_text = _clean_text(raw.get("raw_text", ""))
            article_row = Article(
                url=url,
                title=raw.get("title", ""),
                source=raw.get("source", ""),
                published_at=raw.get("published_at", ""),
                cleaned_text=cleaned_text,
                run_id=run_id,
            )
            db.add(article_row)
            db.flush()

            clean.append({
                "id": article_row.id,
                "title": raw.get("title", ""),
                "url": url,
                "source": raw.get("source", ""),
                "published_at": raw.get("published_at", ""),
                "cleaned_text": cleaned_text,
                "char_count": len(cleaned_text),
            })

        # Update the pipeline run's article_count now that we know how many were fetched
        from models.database import PipelineRun
        db.query(PipelineRun).filter(PipelineRun.run_id == run_id).update(
            {"article_count": len(raw_articles)}
        )
        db.commit()
        logger.info(
            "Ingestion complete: %d new articles (of %d received)",
            len(clean),
            len(raw_articles),
        )
    except Exception as exc:
        db.rollback()
        logger.error("Ingestion agent error: %s", exc)
        errors.append(f"ingestion: {exc}")
    finally:
        db.close()

    return {**state, "clean_articles": clean, "errors": errors}
