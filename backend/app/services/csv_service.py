from __future__ import annotations

import csv
import io
from collections.abc import Iterable

from app.models.finance import Transaction
from app.services.finance_service import fmt_money

_DANGEROUS_PREFIXES = ("=", "+", "-", "@", "\t", "\r")


def sanitize_csv_cell(value: str | int | float | None) -> str:
    """Neutralize spreadsheet formula injection in exported CSV cells."""
    if value is None:
        return ""
    text = str(value)
    if text and text[0] in _DANGEROUS_PREFIXES:
        return "'" + text
    return text


def generate_transactions_csv(transactions: Iterable[Transaction]) -> str:
    buffer = io.StringIO()
    writer = csv.writer(buffer, quoting=csv.QUOTE_MINIMAL)
    writer.writerow(
        [
            "Date",
            "Title",
            "Type",
            "Category",
            "Amount",
            "Recurring",
            "Interval",
            "Description",
        ]
    )
    for tx in transactions:
        writer.writerow(
            [
                sanitize_csv_cell(tx.transaction_date.isoformat()),
                sanitize_csv_cell(tx.title),
                sanitize_csv_cell(tx.type),
                sanitize_csv_cell(tx.category.name if tx.category else ""),
                fmt_money(tx.amount),
                "Yes" if tx.is_recurring else "No",
                sanitize_csv_cell(tx.recurrence_interval or ""),
                sanitize_csv_cell(tx.description),
            ]
        )
    return buffer.getvalue()
