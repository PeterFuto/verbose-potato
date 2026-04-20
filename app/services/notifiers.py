from abc import ABC, abstractmethod

import httpx

from app.config import SENDGRID_API_KEY, EMAIL_FROM
from app.models.alert import Alert
from app.models.event import Event
from app.models.user import User


class Notifier(ABC):
    @abstractmethod
    async def send(self, user: User, alert: Alert, event: Event) -> bool:
        """Send a notification. Returns True on success, False on failure."""
        ...


class EmailNotifier(Notifier):
    async def send(self, user: User, alert: Alert, event: Event) -> bool:
        subject = f"[Alert: {alert.name}] {event.title}"
        description_snippet = (event.description or "")[:200]
        body = (
            f"{event.title}\n\n"
            f"{description_snippet}\n\n"
            f"{event.url}\n\n"
            f"You are receiving this because you created the alert '{alert.name}'."
        )
        payload = {
            "personalizations": [{"to": [{"email": user.email}]}],
            "from": {"email": EMAIL_FROM},
            "subject": subject,
            "content": [{"type": "text/plain", "value": body}],
        }
        async with httpx.AsyncClient() as client:
            response = await client.post(
                "https://api.sendgrid.com/v3/mail/send",
                json=payload,
                headers={"Authorization": f"Bearer {SENDGRID_API_KEY}"},
                timeout=10,
            )
        return response.status_code in (200, 202)


class SlackNotifier(Notifier):
    async def send(self, user: User, alert: Alert, event: Event) -> bool:
        if not user.slack_webhook_url:
            return False
        text = f"*[Alert: {alert.name}]* {event.title}\n{event.url}"
        async with httpx.AsyncClient() as client:
            response = await client.post(
                user.slack_webhook_url,
                json={"text": text},
                timeout=10,
            )
        return response.status_code == 200


NOTIFIERS: dict[str, Notifier] = {
    "email": EmailNotifier(),
    "slack": SlackNotifier(),
}
