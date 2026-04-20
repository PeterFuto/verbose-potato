import uuid
from datetime import datetime, timedelta, timezone

import bcrypt
from fastapi import APIRouter, Depends, HTTPException, status
from pydantic import BaseModel, EmailStr
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from app.config import ADMIN_EMAIL
from app.database import get_db
from app.dependencies import bearer_scheme, get_current_user
from app.models.session import Session
from app.models.user import User

router = APIRouter()

SESSION_LIFETIME_DAYS = 30


class RegisterRequest(BaseModel):
    email: EmailStr
    password: str


class LoginRequest(BaseModel):
    email: EmailStr
    password: str


# POST /api/auth/register
@router.post("/register", status_code=status.HTTP_201_CREATED)
async def register(body: RegisterRequest, db: AsyncSession = Depends(get_db)):
    if len(body.password) < 8:
        raise HTTPException(
            status_code=status.HTTP_422_UNPROCESSABLE_ENTITY,
            detail="Password must be at least 8 characters",
        )
    existing = await db.scalar(select(User.id).where(User.email == body.email))
    if existing:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Email already registered",
        )
    password_hash = bcrypt.hashpw(body.password.encode(), bcrypt.gensalt()).decode()
    user = User(email=body.email, password_hash=password_hash)
    db.add(user)
    await db.flush()
    await db.commit()
    await db.refresh(user)
    return {"id": str(user.id), "email": user.email, "created_at": user.created_at.isoformat()}


# POST /api/auth/login
@router.post("/login")
async def login(body: LoginRequest, db: AsyncSession = Depends(get_db)):
    user = await db.scalar(select(User).where(User.email == body.email))
    if not user or not bcrypt.checkpw(body.password.encode(), user.password_hash.encode()):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid credentials",
        )
    # Promote to admin if email matches ADMIN_EMAIL and not already admin
    if not user.is_admin and user.email == ADMIN_EMAIL:
        user.is_admin = True

    token = str(uuid.uuid4())
    session = Session(
        user_id=user.id,
        token=token,
        expires_at=datetime.now(timezone.utc) + timedelta(days=SESSION_LIFETIME_DAYS),
    )
    db.add(session)
    await db.commit()
    await db.refresh(user)
    return {
        "token": token,
        "user": {"id": str(user.id), "email": user.email, "is_admin": user.is_admin},
    }


# POST /api/auth/logout
@router.post("/logout", status_code=status.HTTP_204_NO_CONTENT)
async def logout(
    current_user: User = Depends(get_current_user),
    credentials=Depends(bearer_scheme),
    db: AsyncSession = Depends(get_db),
):
    token = credentials.credentials
    session = await db.scalar(select(Session).where(Session.token == token))
    if session:
        await db.delete(session)
        await db.commit()
