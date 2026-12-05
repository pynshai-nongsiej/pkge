from __future__ import annotations

import secrets
from datetime import datetime

from fastapi import APIRouter, Depends, HTTPException, Request, status
from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.deps import AuthContext, get_auth_context, get_current_user
from app.core.security import create_access_token, hash_password, verify_password
from app.database.session import get_db
from app.models import AuthSession, User, UserPreference
from app.schemas.auth import LoginRequest, RegisterRequest, TokenResponse, UserOut
from app.schemas.common import Message
from app.services.audit import audit

router = APIRouter(prefix="/auth", tags=["auth"])


def _issue_token(db: Session, user: User, user_agent: str | None) -> TokenResponse:
    jti = secrets.token_urlsafe(32)
    token, expires = create_access_token(user.id, jti)
    db.add(
        AuthSession(
            user_id=user.id,
            token_jti=jti,
            expires_at=expires.replace(tzinfo=None),
            user_agent=(user_agent or "")[:400] or None,
        )
    )
    db.commit()
    return TokenResponse(
        access_token=token,
        expires_at=expires,
        user=UserOut.model_validate(user),
    )


@router.post("/register", response_model=TokenResponse, status_code=status.HTTP_201_CREATED)
def register(payload: RegisterRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing:
        raise HTTPException(status_code=409, detail="An account with this email already exists")
    user = User(
        email=payload.email,
        password_hash=hash_password(payload.password),
        display_name=payload.display_name,
    )
    db.add(user)
    db.flush()
    db.add(UserPreference(user_id=user.id))
    audit(db, user.id, "auth.register", "user", user.id, {"email": user.email}, request.client.host if request.client else None)
    db.commit()
    db.refresh(user)
    return _issue_token(db, user, request.headers.get("user-agent"))


@router.post("/login", response_model=TokenResponse)
def login(payload: LoginRequest, request: Request, db: Session = Depends(get_db)) -> TokenResponse:
    user = db.scalar(select(User).where(User.email == payload.email))
    if not user or not verify_password(payload.password, user.password_hash):
        audit(
            db, user.id if user else None, "auth.login_failed", "user", user.id if user else None,
            {"email": payload.email}, request.client.host if request.client else None,
        )
        db.commit()
        raise HTTPException(status_code=401, detail="Invalid email or password")
    if not user.is_active:
        raise HTTPException(status_code=403, detail="This account is disabled")
    audit(db, user.id, "auth.login", "user", user.id, {}, request.client.host if request.client else None)
    db.commit()
    return _issue_token(db, user, request.headers.get("user-agent"))


@router.post("/logout", response_model=Message)
def logout(context: AuthContext = Depends(get_auth_context), db: Session = Depends(get_db)) -> Message:
    context.session.revoked = True
    audit(db, context.user.id, "auth.logout", "session", context.session.id)
    db.commit()
    return Message(message="Logged out")


@router.get("/me", response_model=UserOut)
def me(user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(user)


@router.patch("/me", response_model=UserOut)
def update_me(
    display_name: str,
    user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    cleaned = " ".join(display_name.split())[:120]
    if not cleaned:
        raise HTTPException(status_code=422, detail="Display name cannot be empty")
    user.display_name = cleaned
    db.commit()
    db.refresh(user)
    return UserOut.model_validate(user)


@router.post("/change-password", response_model=Message)
def change_password(
    current_password: str,
    new_password: str,
    context: AuthContext = Depends(get_auth_context),
    db: Session = Depends(get_db),
) -> Message:
    if not verify_password(current_password, context.user.password_hash):
        raise HTTPException(status_code=400, detail="Current password is incorrect")
    if len(new_password) < 8:
        raise HTTPException(status_code=422, detail="New password must be at least 8 characters")
    context.user.password_hash = hash_password(new_password)
    sessions = db.scalars(
        select(AuthSession).where(
            AuthSession.user_id == context.user.id,
            AuthSession.id != context.session.id,
            AuthSession.revoked.is_(False),
        )
    ).all()
    for session in sessions:
        session.revoked = True
    audit(db, context.user.id, "auth.password_changed", "user", context.user.id)
    db.commit()
    return Message(message="Password updated; other sessions were revoked")
