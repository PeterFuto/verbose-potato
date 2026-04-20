from typing import Annotated

from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel
from sqlalchemy.ext.asyncio import AsyncSession

from app.database import get_db
from app.dependencies import get_current_user
from app.models.user import User

router = APIRouter()

SLACK_WEBHOOK_PREFIX = "https://hooks.slack.com/"

# Sentinel to distinguish "field not sent" from "field sent as null"
_UNSET = object()


def _settings_response(user: User) -> dict:
    return {
        "email": user.email,
        "slack_webhook_url": user.slack_webhook_url,
    }


class SettingsPatchRequest(BaseModel):
    slack_webhook_url: str | None = None

    model_config = {"extra": "ignore"}


# GET /api/settings
@router.get("")
async def get_settings(
    current_user: User = Depends(get_current_user),
):
    return _settings_response(current_user)


# PATCH /api/settings
@router.patch("")
async def patch_settings(
    body: SettingsPatchRequest,
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db),
):
    # Check which fields were explicitly included in the request body
    if "slack_webhook_url" in body.model_fields_set or body.slack_webhook_url is not None:
        url = body.slack_webhook_url
        if url is not None and not url.startswith(SLACK_WEBHOOK_PREFIX):
            raise HTTPException(
                status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
                detail="slack_webhook_url must start with https://hooks.slack.com/",
            )
        current_user.slack_webhook_url = url  # None clears, string sets

    await db.commit()
    await db.refresh(current_user)
    return _settings_response(current_user)
