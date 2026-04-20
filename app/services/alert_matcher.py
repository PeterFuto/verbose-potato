import logging
from datetime import datetime, timedelta, timezone

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert
from app.models.event import Event
from app.models.notification import NotificationSent
from app.models.user import User
from app.services.notifiers import NOTIFIERS

logger = logging.getLogger(__name__)

COOLDOWN_MINUTES = 60


async def run(event_ids: list[str], db: AsyncSession) -> None:
    if not event_ids:
        return

    events = (
        await db.scalars(select(Event).where(Event.id.in_(event_ids)))
    ).all()

    alerts = (await db.scalars(select(Alert))).all()

    # Batch-load all users referenced by the active alerts to avoid N+1 queries
    user_ids = list({alert.user_id for alert in alerts})
    users_by_id: dict = {}
    if user_ids:
        rows = (await db.scalars(select(User).where(User.id.in_(user_ids)))).all()
        users_by_id = {u.id: u for u in rows}

    now = datetime.now(timezone.utc)
    cooldown_cutoff = now - timedelta(minutes=COOLDOWN_MINUTES)

    for event in events:
        for alert in alerts:
            # Keyword match — case-insensitive substring against title and description
            haystack = f"{event.title} {event.description or ''}".lower()
            if not any(kw.lower() in haystack for kw in alert.keywords):
                continue

            user = users_by_id.get(alert.user_id)
            if not user:
                continue

            for channel in alert.channels:
                # Dedup guard: has this (alert, event, channel) already been sent?
                already_sent = await db.scalar(
                    select(NotificationSent.id).where(
                        NotificationSent.alert_id == alert.id,
                        NotificationSent.event_id == event.id,
                        NotificationSent.channel == channel,
                    )
                )
                if already_sent:
                    continue

                # Cooldown guard: has this alert fired within the last 60 minutes?
                if alert.last_notified_at is not None:
                    last = alert.last_notified_at
                    # Ensure timezone-aware for comparison
                    if last.tzinfo is None:
                        last = last.replace(tzinfo=timezone.utc)
                    if last > cooldown_cutoff:
                        continue

                notifier = NOTIFIERS.get(channel)
                if not notifier:
                    logger.warning("Unknown channel %r — skipping", channel)
                    continue

                success = await notifier.send(user, alert, event)

                notification = NotificationSent(
                    user_id=user.id,
                    alert_id=alert.id,
                    event_id=event.id,
                    channel=channel,
                    status="sent" if success else "retry_pending",
                )
                db.add(notification)

                if success:
                    alert.last_notified_at = now

        await db.commit()

