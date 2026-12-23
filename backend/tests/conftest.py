from __future__ import annotations

import os
import tempfile
from collections.abc import Generator

import pytest
from fastapi.testclient import TestClient
from sqlalchemy import create_engine, event
from sqlalchemy.engine import Engine
from sqlalchemy.orm import Session, sessionmaker

os.environ["ENVIRONMENT"] = "test"
os.environ["RATE_LIMIT_ENABLED"] = "true"
os.environ["COOKIE_SECURE"] = "false"

from app.core.rate_limit import rate_limiter  # noqa: E402
from app.database.base import Base  # noqa: E402
from app.database.session import get_db  # noqa: E402
from app import models  # noqa: E402, F401
from app.main import app  # noqa: E402


@pytest.fixture()
def db_session() -> Generator[Session, None, None]:
    fd, path = tempfile.mkstemp(suffix=".db")
    os.close(fd)
    url = f"sqlite:///{path}"
    test_engine = create_engine(url, connect_args={"check_same_thread": False}, future=True)

    @event.listens_for(test_engine, "connect")
    def _fk(dbapi_conn, _rec):
        cursor = dbapi_conn.cursor()
        cursor.execute("PRAGMA foreign_keys=ON")
        cursor.close()

    Base.metadata.create_all(bind=test_engine)
    TestingSession = sessionmaker(autocommit=False, autoflush=False, bind=test_engine, future=True)
    session = TestingSession()
    try:
        yield session
    finally:
        session.close()
        test_engine.dispose()
        if os.path.exists(path):
            os.remove(path)


@pytest.fixture()
def client(db_session: Session) -> Generator[TestClient, None, None]:
    rate_limiter.reset()

    def _override_get_db():
        yield db_session

    app.dependency_overrides[get_db] = _override_get_db
    with TestClient(app) as c:
        yield c
    app.dependency_overrides.clear()


def register_user(
    client: TestClient,
    *,
    email: str = "alice@example.com",
    full_name: str = "Alice Morgan",
    password: str = "StrongPass!123",
    currency_code: str = "USD",
) -> tuple[dict, str]:
    res = client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": full_name,
            "password": password,
            "currency_code": currency_code,
        },
    )
    assert res.status_code == 201, res.text
    csrf = client.cookies.get("ledgera_csrf", "")
    assert csrf
    return res.json(), csrf


def csrf_headers(csrf: str) -> dict[str, str]:
    return {"X-CSRF-Token": csrf}
