# ADR-005 — Data Source: NewsAPI.org as the Single Event Feed

**Date:** 2026-04-20
**Status:** Accepted
**Decided in:** DECISION_LOG.md row 16 (Q3.1), row 20 (Q3.5)

---

## Context

The system's core function is matching user-defined keyword alerts against incoming
world events. This requires a concrete, queryable source of real-time news and event
data. The brief mentions "breaking news, market movements, natural disasters" as
example categories — but does not name a specific data provider.

Four approaches were evaluated:

1. **General news API (NewsAPI.org, GNews, etc.)** — hosted APIs returning structured
   article data from syndicated news sources. Free tiers available.
2. **Domain-specific feeds** — Bloomberg (financial), USGS (seismic), NWS (weather).
   Structured, authoritative, but narrowly scoped and often licensed or paid.
3. **Web scraping** — crawling news sites directly. No licensing costs but legal risk,
   maintenance burden, and structural fragility.
4. **RSS/Atom aggregation** — parsing standard feeds from publishers. Free but
   unstructured, variable quality, and requires per-source normalisation.

---

## Decision

**NewsAPI.org free tier as the single V1 data source.**

The polling job calls the `top-headlines` endpoint every 5 minutes:

```
GET https://newsapi.org/v2/top-headlines
    ?language=en
    &pageSize=100
    &apiKey={NEWSAPI_KEY}
```

Each article is mapped to an `events` row:

| NewsAPI field | `events` column |
|---------------|----------------|
| `source.id` or `url` (hashed) | `source_id` (dedup key) |
| `title` | `title` |
| `description` | `description` |
| `url` | `url` |
| `source.name` | `source_name` |
| `publishedAt` | `published_at` |

**Licensing constraint:** The NewsAPI free tier is for non-commercial use only.
Notifications must contain only headline text and the article URL. Raw article
bodies must never be stored in full or redistributed. Commercial deployment
requires upgrading to a paid NewsAPI plan.

---

## Rationale

**Coverage.** The `top-headlines` endpoint aggregates across major international
outlets (BBC, Reuters, AP, etc.). This covers breaking news and natural disasters —
two of the three example categories in the brief. Market data is deferred (Q3.4).

**Zero cost at prototype scale.** The free tier allows 100 API calls/day. At one
call every 5 minutes, the system makes 288 calls/day — exceeding the free tier.
The `developer` plan (500 calls/day) or caching the interval to every 15 minutes
resolves this. For a prototype, 5-minute polling at 288 calls/day is the target;
the operator should upgrade to the developer plan (free for development use with
registration) before production.

**Structured, documented schema.** Each article has a consistent `source.id`,
`title`, `description`, and `url`. No HTML parsing, no scraping logic, no
per-publisher normalisation required.

**Single integration point.** One API call per polling cycle, regardless of alert
count. This scales to 1,000 alerts without multiplying API calls (per DECISION_LOG
row 17, Q3.2 — events are stored first, then matched).

---

## Alternatives Rejected

| Alternative | Reason rejected |
|-------------|----------------|
| Bloomberg Terminal API | Paid, enterprise contract required; over-scoped for a prototype |
| USGS Earthquake Feed | Free but single-domain (seismic only); open-ended keyword matching makes it redundant |
| Web scraping | Legal risk; maintenance burden; no consistent schema; potential ToS violation |
| RSS/Atom aggregation | No single authoritative feed; per-source normalisation required; rate of stale or duplicate entries is high |
| GNews / Mediastack | Same category as NewsAPI; NewsAPI has more complete documentation and wider free-tier adoption |

---

## Consequences

- **Free-tier call limit:** 100 calls/day on the basic free tier. The 5-minute
  interval produces 288 calls/day. Operators must register for the NewsAPI
  developer plan (also free, 500 calls/day) before running the system continuously.
  Alternatively, `POLL_INTERVAL_SECONDS` can be set to 900 (15 minutes) to stay
  within 96 calls/day on the basic tier.
- **Non-commercial restriction:** NewsAPI free/developer plans prohibit commercial
  use. Any monetised deployment requires a paid plan. This must be documented in
  the project README.
- **No push delivery:** NewsAPI is polled; it does not push events. The 5-minute
  polling interval is therefore the latency floor for all notifications. This is
  an accepted constraint per DECISION_LOG row 18 (Q3.3) and ADR-003.
- **Single language filter:** The `?language=en` parameter limits ingestion to
  English-language articles. If multi-language support is needed, additional
  polling calls per language would be required — changing the call budget calculation.
- **Market data and disaster-specific feeds are deferred** (DECISION_LOG row 19,
  Q3.4). Adding them in a future iteration would require either additional data
  source integrations alongside NewsAPI or a migration to a paid aggregator.
  The `NewsPoller` component should be designed with a thin interface so that
  alternative sources can be added without restructuring the polling cycle.
