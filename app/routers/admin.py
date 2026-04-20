from datetime import datetime, timezone

from fastapi import APIRouter, HTTPException, Request
from fastapi.responses import HTMLResponse, RedirectResponse
from fastapi.templating import Jinja2Templates
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import AsyncSessionLocal
from app.models.alert import Alert
from app.models.notification import NotificationSent
from app.models.session import Session as DBSession
from app.models.user import User

router = APIRouter()
templates = Jinja2Templates(directory="app/templates")


async def _get_admin_user(request: Request, db: AsyncSession):
    """
    Returns the authenticated admin User, or raises/redirects appropriately.
    Admin view must redirect (302) for unauthenticated, not 401 — so we can't
    use the standard get_current_user dependency which raises HTTPException.
    """
    auth_header = request.headers.get("Authorization", "")
    token = auth_header.removeprefix("Bearer ").strip() if auth_header.startswith("Bearer ") else None

    if not token:
        return None, "redirect"

    session = await db.scalar(
        select(DBSession).where(
            DBSession.token == token,
            DBSession.expires_at > datetime.now(timezone.utc),
        )
    )
    if not session:
        return None, "redirect"

    user = await db.get(User, session.user_id)
    if not user:
        return None, "redirect"

    if not user.is_admin:
        return None, "forbidden"

    return user, "ok"


# GET /admin
@router.get("", response_class=HTMLResponse)
async def admin_view(request: Request):
    async with AsyncSessionLocal() as db:
        user, result = await _get_admin_user(request, db)

        if result == "redirect":
            return RedirectResponse(url="/api/auth/login", status_code=302)
        if result == "forbidden":
            raise HTTPException(status_code=403, detail="Forbidden")

        # Users table: email, is_admin, alert count, created_at
        user_rows = (await db.scalars(select(User))).all()
        alert_counts = {
            row.user_id: row.count
            for row in (
                await db.execute(
                    select(Alert.user_id, func.count().label("count")).group_by(Alert.user_id)
                )
            ).all()
        }
        users_data = [
            {
                "email": u.email,
                "is_admin": u.is_admin,
                "alert_count": alert_counts.get(u.id, 0),
                "created_at": u.created_at.strftime("%Y-%m-%d %H:%M UTC"),
            }
            for u in user_rows
        ]

        # Alerts table: user email, alert name, keywords, channels, created_at
        alert_rows = (await db.scalars(select(Alert))).all()
        user_email_map = {u.id: u.email for u in user_rows}
        alerts_data = [
            {
                "user_email": user_email_map.get(a.user_id, ""),
                "name": a.name,
                "keywords": a.keywords,
                "channels": a.channels,
                "created_at": a.created_at.strftime("%Y-%m-%d %H:%M UTC"),
            }
            for a in alert_rows
        ]

        # Notification log: last 100 rows, joined to user email and alert name
        log_rows = (
            await db.execute(
                select(
                    NotificationSent,
                    User.email.label("user_email"),
                    Alert.name.label("alert_name"),
                )
                .join(User, User.id == NotificationSent.user_id)
                .join(Alert, Alert.id == NotificationSent.alert_id)
                .order_by(NotificationSent.sent_at.desc())
                .limit(100)
            )
        ).all()
        log_data = [
            {
                "user_email": row.user_email,
                "alert_name": row.alert_name,
                "channel": row.NotificationSent.channel,
                "status": row.NotificationSent.status,
                "sent_at": row.NotificationSent.sent_at.strftime("%Y-%m-%d %H:%M UTC"),
                "error_message": row.NotificationSent.error_message,
            }
            for row in log_rows
        ]

    return templates.TemplateResponse(
        "admin.html",
        {
            "request": request,
            "users": users_data,
            "alerts": alerts_data,
            "notification_log": log_data,
        },
    )
