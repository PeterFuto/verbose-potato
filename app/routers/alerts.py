import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, field_validator
from sqlalchemy import func, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.alert import Alert
from app.models.user import User
from app.services.notifiers import NOTIFIERS

router = APIRouter()

ALERT_LIMIT = 10


def _alert_response(alert: Alert) -> dict:
    return {
        "id": str(alert.id),
        "name": alert.name,
        "keywords": alert.keywords,
        "channels": alert.channels,
        "last_notified_at": alert.last_notified_at.isoformat() if alert.last_notified_at else None,
        "created_at": alert.created_at.isoformat(),
    }


class AlertCreateRequest(BaseModel):
    name: str
    keywords: list[str]
    channels: list[str]

    @field_validator("name")
    @classmethod
    def name_not_empty(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("name must not be empty")
        if len(v) > 255:
            raise ValueError("name must be at most 255 characters")
        return v

    @field_validator("keywords")
    @classmethod
    def keywords_valid(cls, v: list[str]) -> list[str]:
        if not v:
            raise ValueError("keywords must not be empty")
        if len(v) > 10:
            raise ValueError("keywords must have at most 10 entries")
        for kw in v:
            if not kw.strip():
                raise ValueError("each keyword must be a non-empty string")
        return v

    @field_validator("channels")
    @classmethod
    def channels_valid(cls, v: list[str]) -> list[str]:
        valid = set(NOTIFIERS.keys())
        if not v:
            raise ValueError("channels must not be empty")
        for ch in v:
            if ch not in valid:
                raise ValueError(f"invalid channel '{ch}', must be one of {sorted(valid)}")
        return v


# GET /api/alerts
@router.get("")
async def list_alerts(
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alerts = (
        await db.scalars(select(Alert).where(Alert.user_id == current_user.id))
    ).all()
    return [_alert_response(a) for a in alerts]


# POST /api/alerts
@router.post("", status_code=status.HTTP_201_CREATED)
async def create_alert(
    body: AlertCreateRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Slack pre-check
    if "slack" in body.channels and not current_user.slack_webhook_url:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Slack channel selected but no webhook URL configured. Update your settings first.",
        )

    # Alert cap
    count = await db.scalar(
        select(func.count()).where(Alert.user_id == current_user.id)
    )
    if count >= ALERT_LIMIT:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Alert limit reached. Maximum 10 active alerts per user.",
        )

    alert = Alert(
        user_id=current_user.id,
        name=body.name,
        keywords=body.keywords,
        channels=body.channels,
    )
    db.add(alert)
    await db.flush()
    await db.commit()
    await db.refresh(alert)
    return _alert_response(alert)


# DELETE /api/alerts/{alert_id}
@router.delete("/{alert_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_alert(
    alert_id: uuid.UUID,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    alert = await db.scalar(
        select(Alert).where(Alert.id == alert_id, Alert.user_id == current_user.id)
    )
    if not alert:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Alert not found",
        )
    await db.delete(alert)
    await db.commit()
