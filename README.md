# Market Intelligence Pipeline

An end-to-end, multi-agent AI pipeline that monitors news sources, scores articles for relevance, generates structured market intelligence cards, and evaluates its own output quality — fully observable via Langfuse.

---

## Architecture

```
┌─────────────────────────────────────────────────────────────────────┐
│  News Sources (per pipeline run)                                    │
│  ├── Google News RSS  ──┐                                           │
│  ├── Bing News RSS    ──┼── deduplicate ──▶ top 15 by score        │
│  ├── Hacker News      ──┘                                           │
│  └── Currents API (optional)                                        │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
                               ▼
┌─────────────────────────────────────────────────────────────────────┐
│  FastAPI + LangGraph                                                │
│                                                                     │
│  Supervisor → Ingestion → Analysis → Evaluation → Done             │
│                               │              │                      │
│                         Groq Llama 3.3   Groq Llama 3.3            │
│                         (scoring)        (cards + faithfulness)     │
│                               ▼              ▼                      │
│                         SQLite (articles, trend_cards, evaluations) │
└──────────────────────────────┬──────────────────────────────────────┘
                               │
               ┌───────────────┼──────────────────┐
               ▼               ▼                  ▼
         React Dashboard  Langfuse            n8n
         (Vite + Nginx)   (traces)       (automation)
         :8501            :3000             :5678
```

---

## Services

| Service   | Port | Description                                    |
|-----------|------|------------------------------------------------|
| backend   | 8000 | FastAPI + LangGraph pipeline                   |
| dashboard | 8501 | React (Vite) dashboard, built and served by Nginx |
| n8n       | 5678 | Workflow automation (optional, cron triggers)  |
| langfuse  | 3000 | LLM observability (self-hosted)                |
| postgres  | 5432 | PostgreSQL for Langfuse only (internal)        |

---

## Prerequisites

- Docker & Docker Compose v2+
- API keys for:
  - [Groq](https://console.groq.com) — **required**, free
  - [Currents API](https://currentsapi.services) — optional, free tier
  - Langfuse — optional, generated locally after `docker compose up`

---

## Quick Start

```bash
# 1. Copy and fill in your API keys
cp .env.example .env

# 2. Start all services
docker compose up --build

# 3. Open the dashboard
open http://localhost:8501

# 4. (Optional) Set up Langfuse tracing
#    - Open http://localhost:3000
#    - Create an account + project
#    - Copy the public/secret keys into .env
#    - docker compose restart backend
```

---

## How It Works

1. Type domain keywords in the search bar (e.g. `open banking, embedded finance`)
2. Click **▶ Run Pipeline**
3. The pipeline fetches live articles from Google News, Bing News, Hacker News, and Currents API
4. Every article is scored for relevance — the top 15 get full trend cards
5. Each card is fact-checked against the source article (faithfulness evaluation)
6. Cards appear in the dashboard filtered by your current keywords

**Smart caching:** Keywords searched within the last 6 months skip re-fetching. Data older than 6 months is automatically purged.

---

## LLM Strategy

All LLM calls (relevance scoring, time horizon classification, summarisation, trend card generation, faithfulness check) use **Groq (free)** with `llama-3.3-70b-versatile`, falling back to `llama-3.1-8b-instant` if the daily rate limit is hit.
