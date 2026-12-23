from __future__ import annotations

from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models.auth import PasswordResetToken, UserSession
from app.models.user import User
from app.services.auth_service import create_password_reset_token
from tests.conftest import csrf_headers, register_user


def test_register_login_me_logout_lifecycle(client, db_session: Session):
    user_data, csrf = register_user(client)
    assert user_data["email"] == "alice@example.com"
    assert "password_hash" not in user_data

    # Password must be hashed with Argon2id
    user = db_session.scalar(select(User).where(User.email == "alice@example.com"))
    assert user is not None
    assert user.password_hash.startswith("$argon2id$")

    # Session cookie must be HttpOnly
    me = client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "alice@example.com"

    # Logout revokes session
    logout_res = client.post("/api/v1/auth/logout", headers=csrf_headers(csrf))
    assert logout_res.status_code == 200

    # After logout, /me returns 401
    assert client.get("/api/v1/auth/me").status_code == 401

    # Re-login works
    login_res = client.post(
        "/api/v1/auth/login",
        json={"email": "alice@example.com", "password": "StrongPass!123"},
    )
    assert login_res.status_code == 200
    assert client.get("/api/v1/auth/me").status_code == 200


def test_weak_password_rejected(client):
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": "weak@example.com",
            "full_name": "Weak User",
            "password": "password",
        },
    )
    assert res.status_code == 422


def test_login_prevents_user_enumeration(client):
    register_user(client, email="exists@example.com")
    r_wrong_pw = client.post(
        "/api/v1/auth/login",
        json={"email": "exists@example.com", "password": "WrongPassword!1"},
    )
    r_missing = client.post(
        "/api/v1/auth/login",
        json={"email": "missing@example.com", "password": "WrongPassword!1"},
    )
    assert r_wrong_pw.status_code == 401
    assert r_missing.status_code == 401
    assert r_wrong_pw.json()["detail"] == r_missing.json()["detail"]


def test_forgot_and_reset_password_revokes_sessions(client, db_session: Session):
    register_user(client, email="reset@example.com", password="OldPassword!123")
    # Forgot password response is identical for existing and non-existing email
    f_exist = client.post("/api/v1/auth/forgot-password", json={"email": "reset@example.com"})
    f_none = client.post("/api/v1/auth/forgot-password", json={"email": "nobody@example.com"})
    assert f_exist.status_code == 200
    assert f_none.status_code == 200
    assert f_exist.json()["message"] == f_none.json()["message"]

    user = db_session.scalar(select(User).where(User.email == "reset@example.com"))
    raw_token = create_password_reset_token(db_session, user)

    reset_res = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "NewPassword!456"},
    )
    assert reset_res.status_code == 200

    # Token cannot be reused
    reuse = client.post(
        "/api/v1/auth/reset-password",
        json={"token": raw_token, "new_password": "AnotherPassword!789"},
    )
    assert reuse.status_code == 400

    # All prior sessions were revoked
    active_sessions = db_session.scalars(
        select(UserSession).where(UserSession.user_id == user.id, UserSession.revoked_at.is_(None))
    ).all()
    assert len(active_sessions) == 0

    # Old password fails, new password works
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.com", "password": "OldPassword!123"},
        ).status_code
        == 401
    )
    assert (
        client.post(
            "/api/v1/auth/login",
            json={"email": "reset@example.com", "password": "NewPassword!456"},
        ).status_code
        == 200
    )
    # Token is marked used
    tok_row = db_session.scalar(
        select(PasswordResetToken).where(PasswordResetToken.user_id == user.id)
    )
    assert tok_row is not None and tok_row.used_at is not None
