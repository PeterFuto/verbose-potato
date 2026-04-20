import hashlib
from datetime import datetime, timezone

import httpx
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import NEWSAPI_KEY
from app.models.event import Event


NEWSAPI_URL = "https://newsapi.org/v2/top-headlines"


def _make_source_id(article: dict) -> str:
    """
    NewsAPI articles don't always have a stable source.id.
    Use the article URL as the stable dedup key, hashed to a fixed length.
    """
    return hashlib.sha256(article["url"].encode()).hexdigest()[:64]


async def fetch_and_store_events(db: AsyncSession) -> list[str]:
    """
    Poll NewsAPI top-headlines, insert new events, return list of new event IDs.
    """
    async with httpx.AsyncClient() as client:
        response = await client.get(
            NEWSAPI_URL,
            params={"language": "en", "pageSize": 100, "apiKey": NEWSAPI_KEY},
            timeout=15,
        )
    response.raise_for_status()
    articles = response.json().get("articles", [])

    new_event_ids: list[str] = []

    for article in articles:
        if not article.get("url") or not article.get("title"):
            continue

        source_id = _make_source_id(article)

        existing = await db.scalar(
            select(Event.id).where(Event.source_id == source_id)
        )
        if existing:
            continue

        published_raw = article.get("publishedAt")
        published_at = (
            datetime.fromisoformat(published_raw.replace("Z", "+00:00"))
            if published_raw
            else datetime.now(timezone.utc)
        )

        event = Event(
            source_id=source_id,
            title=article["title"],
            description=article.get("description"),
            url=article["url"],
            source_name=(article.get("source") or {}).get("name"),
            published_at=published_at,
        )
        db.add(event)
        await db.flush()
        new_event_ids.append(str(event.id))

    await db.commit()
    return new_event_ids
