from __future__ import annotations

from tests.conftest import csrf_headers, register_user


def test_report_summary_and_csv_formula_neutralization(client):
    _, csrf = register_user(client)
    cats = client.get("/api/v1/categories").json()
    inc_id = next(c["id"] for c in cats if c["type"] == "income")
    exp_ids = [c["id"] for c in cats if c["type"] == "expense"]

    client.post(
        "/api/v1/transactions",
        headers=csrf_headers(csrf),
        json={
            "title": "Consulting",
            "amount": "2000.00",
            "category_id": inc_id,
            "type": "income",
            "transaction_date": "2026-04-05",
        },
    )
    # Formula injection payload in title
    client.post(
        "/api/v1/transactions",
        headers=csrf_headers(csrf),
        json={
            "title": "=CMD|' /C calc'!A0",
            "amount": "300.00",
            "category_id": exp_ids[0],
            "type": "expense",
            "transaction_date": "2026-04-10",
        },
    )
    client.post(
        "/api/v1/transactions",
        headers=csrf_headers(csrf),
        json={
            "title": "Bus ticket",
            "amount": "50.00",
            "category_id": exp_ids[1],
            "type": "expense",
            "transaction_date": "2026-04-12",
        },
    )

    rep = client.get("/api/v1/reports/summary?start_date=2026-04-01&end_date=2026-04-30")
    assert rep.status_code == 200
    data = rep.json()
    assert data["total_income"] == "2000.00"
    assert data["total_expenses"] == "350.00"
    assert data["net_savings"] == "1650.00"
    assert data["highest_spending_category"]["total"] == "300.00"
    assert data["lowest_spending_category"]["total"] == "50.00"

    csv_res = client.get("/api/v1/reports/export-csv?start_date=2026-04-01&end_date=2026-04-30")
    assert csv_res.status_code == 200
    assert "text/csv" in csv_res.headers["content-type"]
    assert "'=CMD|' /C calc'!A0" in csv_res.text
