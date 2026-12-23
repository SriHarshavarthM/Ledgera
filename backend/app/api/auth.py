from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Request, Response, status
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import (
    clear_auth_cookies,
    get_client_ip,
    get_current_session,
    get_current_user,
    set_auth_cookies,
)
from app.core.config import get_settings
from app.core.rate_limit import rate_limiter
from app.core.security import hash_password, needs_rehash, utc_now, verify_password
from app.database.session import get_db
from app.models.auth import UserSession
from app.models.user import User
from app.schemas.auth import (
    AuthMessageResponse,
    ChangePasswordRequest,
    ForgotPasswordRequest,
    LoginRequest,
    RegisterRequest,
    ResetPasswordRequest,
    SessionOut,
    UserOut,
)
from app.services.auth_service import (
    consume_password_reset_token,
    create_password_reset_token,
    create_session,
    create_user_with_defaults,
    revoke_all_user_sessions,
)

router = APIRouter(prefix="/auth", tags=["Authentication"])


@router.post("/register", response_model=UserOut, status_code=status.HTTP_201_CREATED)
def register(
    payload: RegisterRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> UserOut:
    settings = get_settings()
    if settings.RATE_LIMIT_ENABLED:
        ip = get_client_ip(request)
        rate_limiter.check(f"register:{ip}", settings.REGISTER_RATE_LIMIT_PER_MINUTE, 60)

    existing = db.scalar(select(User).where(User.email == payload.email))
    if existing is not None:
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Unable to register with the provided email address.",
        )

    user = create_user_with_defaults(
        db,
        email=payload.email,
        full_name=payload.full_name,
        password=payload.password,
        currency_code=payload.currency_code,
    )
    _, raw_session, raw_csrf = create_session(
        db,
        user=user,
        user_agent=request.headers.get("user-agent", ""),
        ip_address=get_client_ip(request),
    )
    set_auth_cookies(response, raw_session, raw_csrf)

    loaded = db.scalar(
        select(User).options(joinedload(User.preference)).where(User.id == user.id)
    )
    return UserOut.model_validate(loaded)


@router.post("/login", response_model=UserOut)
def login(
    payload: LoginRequest,
    request: Request,
    response: Response,
    db: Session = Depends(get_db),
) -> UserOut:
    settings = get_settings()
    if settings.RATE_LIMIT_ENABLED:
        ip = get_client_ip(request)
        rate_limiter.check(f"login:ip:{ip}", settings.LOGIN_RATE_LIMIT_PER_MINUTE, 60)
        rate_limiter.check(f"login:acct:{payload.email}", settings.LOGIN_RATE_LIMIT_PER_MINUTE, 60)

    user = db.scalar(
        select(User).options(joinedload(User.preference)).where(User.email == payload.email)
    )
    # Generic error message prevents user enumeration
    if user is None or not user.is_active or not verify_password(payload.password, user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_401_UNAUTHORIZED,
            detail="Invalid email or password.",
        )

    if needs_rehash(user.password_hash):
        user.password_hash = hash_password(payload.password)
        db.commit()

    _, raw_session, raw_csrf = create_session(
        db,
        user=user,
        user_agent=request.headers.get("user-agent", ""),
        ip_address=get_client_ip(request),
    )
    set_auth_cookies(response, raw_session, raw_csrf)
    return UserOut.model_validate(user)


@router.post("/logout", response_model=AuthMessageResponse)
def logout(
    response: Response,
    session_row: UserSession = Depends(get_current_session),
    db: Session = Depends(get_db),
) -> AuthMessageResponse:
    session_row.revoked_at = utc_now()
    db.commit()
    clear_auth_cookies(response)
    return AuthMessageResponse(message="Signed out successfully.")


@router.get("/me", response_model=UserOut)
def get_me(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


@router.post("/forgot-password", response_model=AuthMessageResponse)
def forgot_password(
    payload: ForgotPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthMessageResponse:
    settings = get_settings()
    if settings.RATE_LIMIT_ENABLED:
        ip = get_client_ip(request)
        rate_limiter.check(f"forgot:{ip}", settings.RESET_RATE_LIMIT_PER_MINUTE, 60)

    user = db.scalar(select(User).where(User.email == payload.email, User.is_active.is_(True)))
    dev_token: str | None = None
    if user is not None:
        raw_token = create_password_reset_token(db, user)
        # Only return a dev helper token in non-production environments when SMTP is unconfigured
        if settings.ENVIRONMENT == "development" and not settings.SMTP_HOST:
            dev_token = raw_token

    # Always return identical message to prevent user enumeration
    return AuthMessageResponse(
        message="If an account exists for that email, password reset instructions have been sent.",
        dev_reset_token=dev_token,
    )


@router.post("/reset-password", response_model=AuthMessageResponse)
def reset_password(
    payload: ResetPasswordRequest,
    request: Request,
    db: Session = Depends(get_db),
) -> AuthMessageResponse:
    settings = get_settings()
    if settings.RATE_LIMIT_ENABLED:
        ip = get_client_ip(request)
        rate_limiter.check(f"reset:{ip}", settings.RESET_RATE_LIMIT_PER_MINUTE, 60)

    ok = consume_password_reset_token(db, payload.token, payload.new_password)
    if not ok:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Invalid or expired password reset token.",
        )
    return AuthMessageResponse(
        message="Password updated successfully. Please sign in with your new password."
    )


@router.post("/change-password", response_model=AuthMessageResponse)
def change_password(
    payload: ChangePasswordRequest,
    session_row: UserSession = Depends(get_current_session),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthMessageResponse:
    if not verify_password(payload.current_password, current_user.password_hash):
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Current password is incorrect.",
        )
    if payload.current_password == payload.new_password:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="New password must be different from your current password.",
        )
    current_user.password_hash = hash_password(payload.new_password)
    db.commit()
    revoke_all_user_sessions(db, current_user.id, exclude_session_id=session_row.id)
    return AuthMessageResponse(
        message="Password changed successfully. Other active sessions have been signed out."
    )


@router.get("/sessions", response_model=list[SessionOut])
def list_sessions(
    session_row: UserSession = Depends(get_current_session),
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> list[SessionOut]:
    rows = db.scalars(
        select(UserSession)
        .where(UserSession.user_id == current_user.id, UserSession.revoked_at.is_(None))
        .order_by(UserSession.last_seen_at.desc())
    ).all()
    return [
        SessionOut(
            id=r.id,
            user_agent=r.user_agent,
            ip_address=r.ip_address,
            created_at=r.created_at,
            last_seen_at=r.last_seen_at,
            expires_at=r.expires_at,
            is_current=(r.id == session_row.id),
        )
        for r in rows
    ]


@router.delete("/sessions/{session_id}", response_model=AuthMessageResponse)
def revoke_session(
    session_id: int,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> AuthMessageResponse:
    row = db.scalar(
        select(UserSession).where(
            UserSession.id == session_id,
            UserSession.user_id == current_user.id,
            UserSession.revoked_at.is_(None),
        )
    )
    if row is None:
        raise HTTPException(
            status_code=status.HTTP_404_NOT_FOUND,
            detail="Session not found.",
        )
    row.revoked_at = utc_now()
    db.commit()
    return AuthMessageResponse(message="Session revoked.")
