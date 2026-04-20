import logging

from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.models.alert import Alert
from app.models.event import Event
from app.models.notification import NotificationSent
from app.models.user import User
from app.services.notifiers import NOTIFIERS

logger = logging.getLogger(__name__)


async def retry_pending(db: AsyncSession) -> None:
    """
    Find all notifications_sent rows with status='retry_pending',
    attempt re-delivery, and update the row to 'sent' or 'failed'.
    Does NOT insert new rows — updates the existing retry_pending row in place.
    """
    pending = (
        await db.scalars(
            select(NotificationSent).where(NotificationSent.status == "retry_pending")
        )
    ).all()

    if not pending:
        return

    logger.info("Retrying %d pending notification(s)", len(pending))

    for notification in pending:
        user = await db.get(User, notification.user_id)
        alert = await db.get(Alert, notification.alert_id)
        event = await db.get(Event, notification.event_id)

        if not user or not alert or not event:
            # Referenced row is gone — mark failed so it doesn't retry forever
            notification.status = "failed"
            notification.error_message = "Referenced user, alert, or event no longer exists"
            continue

        notifier = NOTIFIERS.get(notification.channel)
        if not notifier:
            notification.status = "failed"
            notification.error_message = f"Unknown channel: {notification.channel}"
            continue

        success = await notifier.send(user, alert, event)

        if success:
            notification.status = "sent"
            notification.error_message = None
        else:
            notification.status = "failed"
            notification.error_message = "Retry attempt failed"

    await db.commit()
