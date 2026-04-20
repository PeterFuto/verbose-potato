import logging

from apscheduler.schedulers.asyncio import AsyncIOScheduler

from app.config import POLL_INTERVAL_SECONDS
from app.database import AsyncSessionLocal
from app.services import alert_matcher, news_poller, retry_notifier

logger = logging.getLogger(__name__)

RETRY_INTERVAL_SECONDS = 60

# NewsAPI rate budget: default 5-min interval = 288 calls/day.
# Free/basic tier allows 100/day — developer plan (free, requires registration) allows 500/day.
# Do not reduce POLL_INTERVAL_SECONDS below 173s (500 calls/day ÷ 86400s) without upgrading the plan.

scheduler = AsyncIOScheduler()


async def polling_cycle() -> None:
    logger.info("Polling cycle started")
    async with AsyncSessionLocal() as db:
        try:
            new_event_ids = await news_poller.fetch_and_store_events(db)
            logger.info("Fetched %d new events", len(new_event_ids))
            await alert_matcher.run(new_event_ids, db)
        except Exception:
            logger.exception("Polling cycle failed")


async def retry_cycle() -> None:
    logger.info("Retry cycle started")
    async with AsyncSessionLocal() as db:
        try:
            await retry_notifier.retry_pending(db)
        except Exception:
            logger.exception("Retry cycle failed")


def start_scheduler() -> None:
    scheduler.add_job(polling_cycle, "interval", seconds=POLL_INTERVAL_SECONDS, id="polling")
    scheduler.add_job(retry_cycle, "interval", seconds=RETRY_INTERVAL_SECONDS, id="retry")
    scheduler.start()
    logger.info(
        "Scheduler started — poll interval %ds, retry interval %ds",
        POLL_INTERVAL_SECONDS,
        RETRY_INTERVAL_SECONDS,
    )


def stop_scheduler() -> None:
    scheduler.shutdown(wait=False)
