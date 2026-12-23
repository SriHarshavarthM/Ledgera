from __future__ import annotations

from datetime import timedelta

from fastapi import Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.core.config import get_settings
from app.core.security import constant_time_equals, ensure_utc, hash_token, utc_now
from app.database.session import get_db
from app.models.auth import UserSession
from app.models.user import User

_UNSAFE_METHODS = {"POST", "PUT", "PATCH", "DELETE"}


def get_client_ip(request: Request) -> str:
    forwarded = request.headers.get("x-forwarded-for")
    if forwarded:
        return forwarded.split(",")[0].strip()[:64]
    if request.client and request.client.host:
        return request.client.host[:64]
    return "unknown"


def set_auth_cookies(response: Response, raw_session_token: str, raw_csrf_token: str) -> None:
    settings = get_settings()
    max_age = settings.SESSION_ABSOLUTE_HOURS * 3600
    response.set_cookie(
        key=settings.SESSION_COOKIE_NAME,
        value=raw_session_token,
        httponly=True,
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/",
    )
    response.set_cookie(
        key=settings.CSRF_COOKIE_NAME,
        value=raw_csrf_token,
        httponly=False,  # JS reads this value to send back in X-CSRF-Token header
        secure=settings.COOKIE_SECURE,
        samesite=settings.COOKIE_SAMESITE,
        max_age=max_age,
        path="/",
    )


def clear_auth_cookies(response: Response) -> None:
    settings = get_settings()
    response.delete_cookie(key=settings.SESSION_COOKIE_NAME, path="/")
    response.delete_cookie(key=settings.CSRF_COOKIE_NAME, path="/")


def get_current_session(
    request: Request,
    db: Session = Depends(get_db),
) -> UserSession:
    settings = get_settings()
    raw_token = request.cookies.get(settings.SESSION_COOKIE_NAME)
    if not raw_token:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Authentication required.",
        )

    token_hash = hash_token(raw_token)
    session_row = db.scalar(
        select(UserSession)
        .options(joinedload(UserSession.user).joinedload(User.preference))
        .where(UserSession.token_hash == token_hash)
    )
    if session_row is None or session_row.revoked_at is not None:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid or expired session.",
        )

    now = utc_now()
    if ensure_utc(session_row.expires_at) <= now:
        session_row.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session expired. Please sign in again.",
        )

    idle_limit = timedelta(minutes=settings.SESSION_IDLE_MINUTES)
    if now - ensure_utc(session_row.last_seen_at) > idle_limit:
        session_row.revoked_at = now
        db.commit()
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Session timed out due to inactivity.",
        )

    if session_row.user is None or not session_row.user.is_active:
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Account is inactive.",
        )

    # Enforce CSRF double-submit token bound to the server session for unsafe methods
    if request.method in _UNSAFE_METHODS:
        csrf_cookie = request.cookies.get(settings.CSRF_COOKIE_NAME, "")
        csrf_header = request.headers.get("x-csrf-token", "")
        if (
            not csrf_cookie
            or not csrf_header
            or not constant_time_equals(csrf_cookie, csrf_header)
            or not constant_time_equals(hash_token(csrf_header), session_row.csrf_token_hash)
        ):
            raise HTTPException(
                status_code=status.HTTP_403_FORBIDDEN,
                detail="Invalid or missing CSRF token.",
            )

    # Update last_seen_at at most every minute to reduce write amplification
    if (now - ensure_utc(session_row.last_seen_at)).total_seconds() >= 60:
        session_row.last_seen_at = now
        db.commit()

    return session_row


def get_current_user(session_row: UserSession = Depends(get_current_session)) -> User:
    return session_row.user
