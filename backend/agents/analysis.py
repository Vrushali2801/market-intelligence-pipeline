"""Analysis agent: relevance scoring, summarisation, trend card generation, time horizon."""

import json
import logging
import time
from datetime import datetime

from models.database import Article, PipelineRun, SessionLocal, TrendCard
from tools.llm_router import LLMRouter
from utils.langfuse_client import trace_llm_call

logger = logging.getLogger(__name__)

_RELEVANCE_SYSTEM = (
    "You are a technology trend analyst. Score the relevance of this article to the domain. "
    "Return ONLY a JSON object: {\"score\": 0.85, \"reason\": \"one sentence explanation\"}"
)

_SUMMARY_SYSTEM = (
    "You are a concise technology analyst. Summarize this article in exactly 3 sentences. "
    "Focus on: what it is, why it matters, and what is new. Return only the summary text, no labels."
)

_TREND_CARD_SYSTEM = (
    "You are a technology trend analyst. Generate a structured trend card as a JSON object. "
    "Return ONLY valid JSON matching the exact schema provided."
)

_HORIZON_SYSTEM = (
    "You are a technology forecaster. Based on the article, classify the commercial time horizon. "
    'Return ONLY one of: "1-2 years", "3-5 years", "5+ years". No other text.'
)

_RELEVANCE_THRESHOLD = 0.6
_MAX_TREND_CARDS = 15


def _score_relevance(router: LLMRouter, article: dict, keywords: list[str]) -> tuple[float, str, str]:
    """Return (score, reason, model_name)."""
    prompt = (
        f"Domain keywords: {', '.join(keywords)}\n\n"
        f"Article title: {article['title']}\n\n"
        f"Article text: {article['cleaned_text']}"
    )
    t0 = time.monotonic()
    content, model = router.call_fast(
        [
            {"role": "system", "content": _RELEVANCE_SYSTEM},
            {"role": "user", "content": prompt},
        ]
    )
    latency = (time.monotonic() - t0) * 1000
    try:
        parsed = json.loads(content)
        score = float(parsed.get("score", 0.0))
        reason = parsed.get("reason", "")
    except (json.JSONDecodeError, ValueError):
        score, reason = 0.0, "parse error"
    trace_llm_call(
        name="relevance_scoring",
        model=model,
        prompt=prompt,
        response=content,
        latency_ms=latency,
        metadata={"article_url": article["url"], "score": score},
    )
    return score, reason, model


def _summarise(router: LLMRouter, article: dict) -> tuple[str, str]:
    """Return (summary_text, model_name)."""
    prompt = f"Title: {article['title']}\n\n{article['cleaned_text']}"
    t0 = time.monotonic()
    content, model = router.call_quality(
        [
            {"role": "system", "content": _SUMMARY_SYSTEM},
            {"role": "user", "content": prompt},
        ]
    )
    latency = (time.monotonic() - t0) * 1000
    trace_llm_call(
        name="summarisation",
        model=model,
        prompt=prompt,
        response=content,
        latency_ms=latency,
        metadata={"article_url": article["url"]},
    )
    return content.strip(), model


def _generate_trend_card(
    router: LLMRouter,
    article: dict,
    summary: str,
    score: float,
    keywords: list[str],
) -> tuple[dict, str]:
    """Return (trend_card_dict, model_name)."""
    schema = json.dumps(
        {
            "title": "descriptive title of the trend",
            "domain": "technology domain",
            "summary": "3-sentence summary",
            "why_it_matters": "1-2 sentences on business relevance",
            "time_horizon": "1-2 years | 3-5 years | 5+ years",
            "recommended_action": "Monitor | Investigate | Pilot | Act Now",
            "relevance_score": "float",
            "source": "string",
            "url": "string",
            "published_at": "string",
        }
    )
    prompt = (
        f"Domain keywords: {', '.join(keywords)}\n\n"
        f"Article title: {article['title']}\n"
        f"Source: {article['source']}\n"
        f"URL: {article['url']}\n"
        f"Published: {article['published_at']}\n\n"
        f"3-sentence summary:\n{summary}\n\n"
        f"Full text:\n{article['cleaned_text']}\n\n"
        f"Required JSON schema:\n{schema}\n\n"
        f"Relevance score already computed: {score}"
    )
    t0 = time.monotonic()
    content, model = router.call_quality(
        [
            {"role": "system", "content": _TREND_CARD_SYSTEM},
            {"role": "user", "content": prompt},
        ]
    )
    latency = (time.monotonic() - t0) * 1000
    trace_llm_call(
        name="trend_card_generation",
        model=model,
        prompt=prompt,
        response=content,
        latency_ms=latency,
        metadata={"article_url": article["url"]},
    )
    try:
        card = json.loads(content)
    except json.JSONDecodeError:
        card = {
            "title": article["title"],
            "domain": "Unknown",
            "summary": summary,
            "why_it_matters": "",
            "time_horizon": "3-5 years",
            "recommended_action": "Monitor",
            "relevance_score": score,
            "source": article["source"],
            "url": article["url"],
            "published_at": article["published_at"],
        }
    card["relevance_score"] = score
    card.setdefault("source", article["source"])
    card.setdefault("url", article["url"])
    card.setdefault("published_at", article["published_at"])
    if not card.get("domain") or card.get("domain") in ("Unknown", "technology domain"):
        card["domain"] = keywords[0] if keywords else "Technology"
    return card, model


def _classify_horizon(router: LLMRouter, article: dict, card: dict) -> tuple[str, str]:
    """Return (time_horizon_string, model_name)."""
    prompt = f"Title: {article['title']}\n\n{article['cleaned_text']}"
    t0 = time.monotonic()
    content, model = router.call_fast(
        [
            {"role": "system", "content": _HORIZON_SYSTEM},
            {"role": "user", "content": prompt},
        ]
    )
    latency = (time.monotonic() - t0) * 1000
    horizon = content.strip().strip('"')
    if horizon not in ("1-2 years", "3-5 years", "5+ years"):
        horizon = card.get("time_horizon", "3-5 years")
    trace_llm_call(
        name="time_horizon_classification",
        model=model,
        prompt=prompt,
        response=content,
        latency_ms=latency,
        metadata={"article_url": article["url"], "horizon": horizon},
    )
    return horizon, model


def run_analysis(state: dict) -> dict:
    """
    Analysis agent node for the LangGraph pipeline.

    Loops over each clean article and produces a trend card.
    """
    clean_articles: list[dict] = state.get("clean_articles", [])
    keywords: list[str] = state.get("domain_keywords", [])
    run_id: str = state.get("run_id", "")
    trend_cards: list[dict] = []
    errors: list[str] = list(state.get("errors", []))

    router = LLMRouter()
    db = SessionLocal()
    processed = 0
    try:
        # Phase 1: score all articles with fast LLM
        scored: list[tuple[float, dict]] = []
        for article in clean_articles:
            try:
                score, reason, _ = _score_relevance(router, article, keywords)
                db.query(Article).filter(Article.url == article["url"]).update(
                    {"relevance_score": score}
                )
                processed += 1
                db.query(PipelineRun).filter(PipelineRun.run_id == run_id).update(
                    {"processed_count": processed}
                )
                db.commit()
                if score >= _RELEVANCE_THRESHOLD:
                    scored.append((score, article))
                else:
                    logger.info("Filtered (score %.2f): %s", score, article["url"])
            except Exception as exc:
                logger.error("Scoring failed for %s: %s", article.get("url"), exc)
                errors.append(f"scoring:{article.get('url')}: {exc}")

        # Phase 2: take top N by score, generate full trend cards
        top_articles = [a for _, a in sorted(scored, key=lambda x: x[0], reverse=True)[:_MAX_TREND_CARDS]]
        logger.info("Generating trend cards for top %d/%d relevant articles", len(top_articles), len(scored))

        for article in top_articles:
            score = next(s for s, a in scored if a["url"] == article["url"])
            try:
                summary, _ = _summarise(router, article)
                card_dict, _ = _generate_trend_card(router, article, summary, score, keywords)
                horizon, _ = _classify_horizon(router, article, card_dict)
                card_dict["time_horizon"] = horizon
                card_dict["summary"] = summary

                card_row = TrendCard(
                    article_id=article.get("id"),
                    title=card_dict.get("title", article["title"]),
                    domain=card_dict.get("domain", ""),
                    summary=card_dict.get("summary", summary),
                    why_it_matters=card_dict.get("why_it_matters", ""),
                    time_horizon=card_dict.get("time_horizon", horizon),
                    recommended_action=card_dict.get("recommended_action", "Monitor"),
                    relevance_score=score,
                    source=card_dict.get("source", article["source"]),
                    url=card_dict.get("url", article["url"]),
                    published_at=card_dict.get("published_at", article["published_at"]),
                    run_id=run_id,
                )
                db.add(card_row)
                db.flush()

                card_dict["id"] = card_row.id
                card_dict["article_id"] = article.get("id")
                card_dict["article_cleaned_text"] = article["cleaned_text"]
                trend_cards.append(card_dict)

            except Exception as exc:
                logger.error("Analysis failed for %s: %s", article.get("url"), exc)
                errors.append(f"analysis:{article.get('url')}: {exc}")


        db.commit()
        logger.info("Analysis complete: %d trend cards generated", len(trend_cards))
    except Exception as exc:
        db.rollback()
        logger.error("Analysis agent outer error: %s", exc)
        errors.append(f"analysis_outer: {exc}")
    finally:
        db.close()

    return {**state, "trend_cards": trend_cards, "errors": errors}
