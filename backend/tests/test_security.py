from __future__ import annotations

from datetime import date

from fastapi.testclient import TestClient

from app.main import app
from tests.conftest import csrf_headers, register_user


def test_unauthenticated_endpoints_require_auth(client):
    assert client.get("/api/v1/transactions").status_code == 401
    assert client.get("/api/v1/budgets").status_code == 401
    assert client.get("/api/v1/dashboard").status_code == 401
    assert client.get("/api/v1/categories").status_code == 401
    assert client.get("/api/v1/reports/summary").status_code == 401
    assert client.get("/api/v1/reports/export-csv").status_code == 401


def test_csrf_required_on_mutating_requests(client):
    _, csrf = register_user(client)
    cats = client.get("/api/v1/categories?type=expense").json()
    cat_id = cats[0]["id"]

    # Missing CSRF header -> 403
    no_csrf = client.post(
        "/api/v1/transactions",
        json={
            "title": "Coffee",
            "amount": "4.50",
            "category_id": cat_id,
            "type": "expense",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert no_csrf.status_code == 403

    # Wrong CSRF header -> 403
    bad_csrf = client.post(
        "/api/v1/transactions",
        headers={"X-CSRF-Token": "wrong-token"},
        json={
            "title": "Coffee",
            "amount": "4.50",
            "category_id": cat_id,
            "type": "expense",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert bad_csrf.status_code == 403

    # Valid CSRF header -> 201
    ok = client.post(
        "/api/v1/transactions",
        headers=csrf_headers(csrf),
        json={
            "title": "Coffee",
            "amount": "4.50",
            "category_id": cat_id,
            "type": "expense",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert ok.status_code == 201


def test_idor_cross_user_isolation(client):
    # User A creates a transaction & category
    _, csrf_a = register_user(client, email="usera@example.com")
    cat_a = client.post(
        "/api/v1/categories",
        headers=csrf_headers(csrf_a),
        json={"name": "Private Cat", "type": "expense", "color": "#111111"},
    ).json()
    tx_a = client.post(
        "/api/v1/transactions",
        headers=csrf_headers(csrf_a),
        json={
            "title": "Private Expense",
            "amount": "150.00",
            "category_id": cat_a["id"],
            "type": "expense",
            "transaction_date": date.today().isoformat(),
        },
    ).json()
    client.post("/api/v1/auth/logout", headers=csrf_headers(csrf_a))

    # User B registers and tries to read/edit/delete User A's records
    _, csrf_b = register_user(client, email="userb@example.com")
    assert client.get(f"/api/v1/transactions/{tx_a['id']}").status_code == 404
    assert (
        client.patch(
            f"/api/v1/transactions/{tx_a['id']}",
            headers=csrf_headers(csrf_b),
            json={"title": "Hacked"},
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/transactions/{tx_a['id']}",
            headers=csrf_headers(csrf_b),
        ).status_code
        == 404
    )
    assert (
        client.delete(
            f"/api/v1/categories/{cat_a['id']}",
            headers=csrf_headers(csrf_b),
        ).status_code
        == 404
    )
    # User B cannot create a transaction using User A's category
    assert (
        client.post(
            "/api/v1/transactions",
            headers=csrf_headers(csrf_b),
            json={
                "title": "Sneaky",
                "amount": "10.00",
                "category_id": cat_a["id"],
                "type": "expense",
                "transaction_date": date.today().isoformat(),
            },
        ).status_code
        == 404
    )


def test_mass_assignment_rejected(client):
    _, csrf = register_user(client, email="mass@example.com")
    res = client.patch(
        "/api/v1/profile",
        headers=csrf_headers(csrf),
        json={"full_name": "Legit Name", "is_active": False, "id": 999},
    )
    assert res.status_code == 422


def test_sql_injection_and_xss_payloads_handled_safely(client):
    _, csrf = register_user(client, email="sqli@example.com")
    cats = client.get("/api/v1/categories?type=expense").json()
    cat_id = cats[0]["id"]

    # Create transaction with XSS-like text stored verbatim (escaped on React render)
    payload_title = "<script>alert(1)</script>"
    created = client.post(
        "/api/v1/transactions",
        headers=csrf_headers(csrf),
        json={
            "title": payload_title,
            "amount": "12.00",
            "category_id": cat_id,
            "type": "expense",
            "transaction_date": date.today().isoformat(),
        },
    )
    assert created.status_code == 201

    # SQL injection attempt in search query returns 0 rows safely, never errors
    sqli = client.get("/api/v1/transactions?search=' OR 1=1 --")
    assert sqli.status_code == 200
    assert sqli.json()["total"] == 0


def test_security_headers_present(client):
    res = client.get("/api/health")
    assert res.status_code == 200
    assert res.headers.get("X-Content-Type-Options") == "nosniff"
    assert res.headers.get("X-Frame-Options") == "DENY"
    assert "Content-Security-Policy" in res.headers
    assert res.headers.get("Cache-Control") == "no-store"


def test_login_rate_limiting(client):
    # Default test config allows 10 logins per minute per IP
    statuses = []
    for _ in range(12):
        r = client.post(
            "/api/v1/auth/login",
            json={"email": "brute@example.com", "password": "wrong"},
        )
        statuses.append(r.status_code)
    assert 429 in statuses
