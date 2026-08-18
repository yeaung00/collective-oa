"""Bank balance reconciliation.

Given a user's transactions (date + amount) and a bank's daily balance
statement, determine, for each day the bank reports a balance, whether the
running total of all transactions up to and including that day matches the
reported balance.

This module owns:
  - CSV parsing (`parse_transactions`, `parse_balances`, `load_test_case`)

The core reconciliation logic in `reconcile()` is intentionally left as a
stub to be implemented separately.
"""

from __future__ import annotations

import csv
from decimal import Decimal
from typing import List, TypedDict


class Transaction(TypedDict):
    date: str          # ISO date, e.g. "2025-06-01"
    amount: Decimal    # signed; positive = deposit, negative = withdrawal


class Balance(TypedDict):
    date: str          # ISO date
    balance: Decimal   # reported account balance on that day


class Result(TypedDict):
    date: str
    reconciles: bool


# --------------------------------------------------------------------------- #
# Parsing
# --------------------------------------------------------------------------- #

def parse_transactions(path: str) -> List[Transaction]:
    """Parse a transactions CSV (columns: date, amount) into a list of
    Transaction dicts. Amounts are parsed as Decimal to avoid binary
    floating-point rounding error during reconciliation."""
    transactions: List[Transaction] = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            transactions.append(
                {
                    "date": row["date"].strip(),
                    "amount": Decimal(row["amount"].strip()),
                }
            )
    # Sorted by date so reconcile() can walk transactions and balances in a
    # single pass. Stable sort preserves file order among same-date rows.
    transactions.sort(key=lambda t: t["date"])
    return transactions


def parse_balances(path: str) -> List[Balance]:
    """Parse a daily balance CSV (columns: date, balance) into a list of
    Balance dicts, sorted by date."""
    balances: List[Balance] = []
    with open(path, newline="") as f:
        reader = csv.DictReader(f)
        for row in reader:
            balances.append(
                {
                    "date": row["date"].strip(),
                    "balance": Decimal(row["balance"].strip()),
                }
            )
    balances.sort(key=lambda b: b["date"])
    return balances


def load_test_case(directory: str) -> tuple[List[Transaction], List[Balance]]:
    """Load `transactions.csv` and `balances.csv` from a test-case directory."""
    import os

    transactions = parse_transactions(os.path.join(directory, "transactions.csv"))
    balances = parse_balances(os.path.join(directory, "balances.csv"))
    return transactions, balances


# --------------------------------------------------------------------------- #
# Core logic (TO BE IMPLEMENTED)
# --------------------------------------------------------------------------- #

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