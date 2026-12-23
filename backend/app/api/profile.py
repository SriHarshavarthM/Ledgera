from __future__ import annotations

from fastapi import APIRouter, Depends
from sqlalchemy import select
from sqlalchemy.orm import Session, joinedload

from app.api.deps import get_current_user
from app.database.session import get_db
from app.models.user import User, UserPreference
from app.schemas.auth import UserOut
from app.schemas.profile import ProfileUpdateRequest

router = APIRouter(prefix="/profile", tags=["Profile"])


@router.get("", response_model=UserOut)
def get_profile(current_user: User = Depends(get_current_user)) -> UserOut:
    return UserOut.model_validate(current_user)


@router.patch("", response_model=UserOut)
def update_profile(
    payload: ProfileUpdateRequest,
    current_user: User = Depends(get_current_user),
    db: Session = Depends(get_db),
) -> UserOut:
    if payload.full_name is not None:
        current_user.full_name = payload.full_name

    pref = current_user.preference
    if pref is None:
        pref = UserPreference(user_id=current_user.id)
        db.add(pref)
        db.flush()

    if payload.currency_code is not None:
        pref.currency_code = payload.currency_code
    if payload.timezone is not None:
        pref.timezone = payload.timezone
    if payload.budget_warning_threshold is not None:
        pref.budget_warning_threshold = payload.budget_warning_threshold

    db.commit()
    loaded = db.scalar(
        select(User).options(joinedload(User.preference)).where(User.id == current_user.id)
    )
    return UserOut.model_validate(loaded)
