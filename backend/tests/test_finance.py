from __future__ import annotations

from tests.conftest import csrf_headers, register_user


def _get_category_id(client, cat_type: str, name: str) -> int:
    cats = client.get(f"/api/v1/categories?type={cat_type}").json()
    for c in cats:
        if c["name"] == name:
            return c["id"]
    raise AssertionError(f"Category {name} not found")


def test_empty_dashboard_edge_case(client):
    register_user(client)
    dash = client.get("/api/v1/dashboard?year=2026&month=5")
    assert dash.status_code == 200
    data = dash.json()
    assert data["total_monthly_income"] == "0.00"
    assert data["total_monthly_expenses"] == "0.00"
    assert data["available_balance"] == "0.00"
    assert data["overall_budget"] is None
    assert data["highest_spending_category"] is None
    assert data["recent_transactions"] == []


def test_decimal_precision_and_budget_statuses(client):
    _, csrf = register_user(client)
    salary_id = _get_category_id(client, "income", "Salary")
    groceries_id = _get_category_id(client, "expense", "Groceries")
    dining_id = _get_category_id(client, "expense", "Dining")

    # Classic float trap: 0.10 + 0.20 must equal exactly 0.30
    for amt in ("0.10", "0.20"):
        res = client.post(
            "/api/v1/transactions",
            headers=csrf_headers(csrf),
            json={
                "title": "Micro",
                "amount": amt,
                "category_id": groceries_id,
                "type": "expense",
                "transaction_date": "2026-05-02",
            },
        )
        assert res.status_code == 201

    # Add income
    client.post(
        "/api/v1/transactions",
        headers=csrf_headers(csrf),
        json={
            "title": "Monthly Salary",
            "amount": "1000.00",
            "category_id": salary_id,
            "type": "income",
            "transaction_date": "2026-05-01",
            "is_recurring": True,
            "recurrence_interval": "monthly",
        },
    )

    dash = client.get("/api/v1/dashboard?year=2026&month=5").json()
    assert dash["total_monthly_expenses"] == "0.30"
    assert dash["total_monthly_income"] == "1000.00"
    assert dash["available_balance"] == "999.70"

    # Set overall budget = 100.00 (warning threshold 80%)
    overall = client.post(
        "/api/v1/budgets",
        headers=csrf_headers(csrf),
        json={"year": 2026, "month": 5, "amount": "100.00", "warning_threshold": 80},
    )
    assert overall.status_code == 201
    assert overall.json()["status"] == "normal"

    # Push overall spending to 80.30 -> warning
    client.post(
        "/api/v1/transactions",
        headers=csrf_headers(csrf),
        json={
            "title": "Groceries run",
            "amount": "80.00",
            "category_id": groceries_id,
            "type": "expense",
            "transaction_date": "2026-05-10",
        },
    )
    summary = client.get("/api/v1/budgets?year=2026&month=5").json()
    assert summary["overall_budget"]["status"] == "warning"

    # Push overall spending to 120.30 -> exceeded
    tx = client.post(
        "/api/v1/transactions",
        headers=csrf_headers(csrf),
        json={
            "title": "Dinner out",
            "amount": "40.00",
            "category_id": dining_id,
            "type": "expense",
            "transaction_date": "2026-05-15",
        },
    ).json()
    summary = client.get("/api/v1/budgets?year=2026&month=5").json()
    assert summary["overall_budget"]["status"] == "exceeded"
    assert summary["overall_budget"]["remaining"] == "-20.30"
    assert len(summary["alerts"]) >= 1

    # Delete the dinner transaction -> back to warning
    del_res = client.delete(f"/api/v1/transactions/{tx['id']}", headers=csrf_headers(csrf))
    assert del_res.status_code == 204
    summary = client.get("/api/v1/budgets?year=2026&month=5").json()
    assert summary["overall_budget"]["status"] == "warning"


def test_idempotency_prevents_duplicate_submission(client):
    _, csrf = register_user(client)
    cat_id = _get_category_id(client, "expense", "Transport")
    payload = {
        "title": "Train pass",
        "amount": "55.00",
        "category_id": cat_id,
        "type": "expense",
        "transaction_date": "2026-05-03",
        "idempotency_key": "idem-key-12345678",
    }
    r1 = client.post("/api/v1/transactions", headers=csrf_headers(csrf), json=payload)
    r2 = client.post("/api/v1/transactions", headers=csrf_headers(csrf), json=payload)
    assert r1.status_code == 201
    assert r2.status_code == 201
    assert r1.json()["id"] == r2.json()["id"]
    assert client.get("/api/v1/transactions").json()["total"] == 1


def test_negative_and_zero_amounts_rejected(client):
    _, csrf = register_user(client)
    cat_id = _get_category_id(client, "expense", "Utilities")
    for bad in ("0", "-10.50", "0.00"):
        res = client.post(
            "/api/v1/transactions",
            headers=csrf_headers(csrf),
            json={
                "title": "Invalid",
                "amount": bad,
                "category_id": cat_id,
                "type": "expense",
                "transaction_date": "2026-05-01",
            },
        )
        assert res.status_code == 422
