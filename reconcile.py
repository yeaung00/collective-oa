"""Core bank balance reconciliation logic.

Given parsed transactions and daily bank balances, determine whether the
cumulative transaction total matches each reported balance.
"""

from __future__ import annotations

from typing import List

from models import Balance, Result, Transaction


def reconcile(
    transactions: List[Transaction],
    balances: List[Balance],
) -> List[Result]:
    """For each balance date, return whether the cumulative transaction total
    up to and including that date matches the reported balance.

    Returns a list of {"date": str, "reconciles": bool}, one per balance row.
    """
    reconciliation_results: List[Result] = []
    transaction_index = 0
    current_balance = 0
    for balance_row in balances:
        date = balance_row["date"]
        reported_balance = balance_row["balance"]
        while transaction_index < len(transactions) and transactions[transaction_index]["date"] <= date:
            current_balance += transactions[transaction_index]["amount"]
            transaction_index += 1
        reconciles = current_balance == reported_balance
        reconciliation_results.append({
            "date": date,
            "reconciles": reconciles
        })
    return reconciliation_results