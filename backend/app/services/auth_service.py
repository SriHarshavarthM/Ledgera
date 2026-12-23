from __future__ import annotations

from datetime import timedelta

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.core.config import get_settings
from app.core.security import (
    ensure_utc,
    generate_opaque_token,
    hash_password,
    hash_token,
    utc_now,
)
from app.models.auth import PasswordResetToken, UserSession
from app.models.finance import Category
from app.models.user import User, UserPreference

DEFAULT_EXPENSE_CATEGORIES: list[tuple[str, str]] = [
    ("Housing", "#1E293B"),
    ("Groceries", "#0F766E"),
    ("Dining", "#D97706"),
    ("Transport", "#2563EB"),
    ("Utilities", "#64748B"),
    ("Healthcare", "#DC2626"),
    ("Entertainment", "#7C3AED"),
    ("Shopping", "#DB2777"),
    ("Other Expense", "#475569"),
]

DEFAULT_INCOME_CATEGORIES: list[tuple[str, str]] = [
    ("Salary", "#059669"),
    ("Freelance", "#0D9488"),
    ("Investments", "#0284C7"),
    ("Bonus", "#16A34A"),
    ("Other Income", "#15803D"),
]


def create_user_with_defaults(
    db: Session,
    *,
    email: str,
    full_name: str,
    password: str,
    currency_code: str = "USD",
) -> User:
    user = User(
        email=email.strip().lower(),
        full_name=full_name.strip(),
        password_hash=hash_password(password),
        is_active=True,
    )
    db.add(user)
    db.flush()

    preference = UserPreference(
        user_id=user.id,
        currency_code=currency_code,
        timezone="UTC",
        budget_warning_threshold=80,
    )
    db.add(preference)

    for name, color in DEFAULT_EXPENSE_CATEGORIES:
        db.add(
            Category(
                user_id=user.id,
                name=name,
                type="expense",
                color=color,
                is_default=True,
            )
        )
    for name, color in DEFAULT_INCOME_CATEGORIES:
        db.add(
            Category(
                user_id=user.id,
                name=name,
                type="income",
                color=color,
                is_default=True,
            )
        )

    db.commit()
    db.refresh(user)
    return user


def create_session(
    db: Session,
    *,
    user: User,
    user_agent: str = "",
    ip_address: str = "",
) -> tuple[UserSession, str, str]:
    settings = get_settings()
    raw_session_token = generate_opaque_token(32)
    raw_csrf_token = generate_opaque_token(24)
    now = utc_now()
    expires_at = now + timedelta(hours=settings.SESSION_ABSOLUTE_HOURS)

    session_row = UserSession(
        user_id=user.id,
        token_hash=hash_token(raw_session_token),
        csrf_token_hash=hash_token(raw_csrf_token),
        user_agent=(user_agent or "")[:255],
        ip_address=(ip_address or "")[:64],
        expires_at=expires_at,
        last_seen_at=now,
    )
    db.add(session_row)
    db.commit()
    db.refresh(session_row)
    return session_row, raw_session_token, raw_csrf_token


def revoke_all_user_sessions(db: Session, user_id: int, *, exclude_session_id: int | None = None) -> None:
    now = utc_now()
    stmt = select(UserSession).where(
        UserSession.user_id == user_id,
        UserSession.revoked_at.is_(None),
    )
    if exclude_session_id is not None:
        stmt = stmt.where(UserSession.id != exclude_session_id)
    for row in db.scalars(stmt):
        row.revoked_at = now
    db.commit()


def create_password_reset_token(db: Session, user: User) -> str:
    settings = get_settings()
    now = utc_now()
    # Invalidate any previously unused reset tokens for this user
    prev_stmt = select(PasswordResetToken).where(
        PasswordResetToken.user_id == user.id,
        PasswordResetToken.used_at.is_(None),
    )
    for prev in db.scalars(prev_stmt):
        prev.used_at = now

    raw_token = generate_opaque_token(32)
    row = PasswordResetToken(
        user_id=user.id,
        token_hash=hash_token(raw_token),
        expires_at=now + timedelta(minutes=settings.PASSWORD_RESET_EXPIRE_MINUTES),
    )
    db.add(row)
    db.commit()
    return raw_token


def consume_password_reset_token(db: Session, raw_token: str, new_password: str) -> bool:
    now = utc_now()
    token_hash = hash_token(raw_token)
    reset_row = db.scalar(
        select(PasswordResetToken).where(PasswordResetToken.token_hash == token_hash)
    )
    if reset_row is None:
        return False
    if reset_row.used_at is not None or ensure_utc(reset_row.expires_at) <= now:
        return False

    user = db.get(User, reset_row.user_id)
    if user is None or not user.is_active:
        return False

    user.password_hash = hash_password(new_password)
    reset_row.used_at = now
    # Revoke all active sessions so any compromised session is terminated
    active_sessions = db.scalars(
        select(UserSession).where(
            UserSession.user_id == user.id,
            UserSession.revoked_at.is_(None),
        )
    )
    for sess in active_sessions:
        sess.revoked_at = now

    db.commit()
    return True
