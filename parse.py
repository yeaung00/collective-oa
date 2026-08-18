"""CSV input adapter for balance reconciliation."""

from __future__ import annotations

import csv
import os
from decimal import Decimal
from typing import List

from models import Balance, Transaction


def parse_transactions(path: str) -> List[Transaction]:
    """Parse a transactions CSV into date-sorted domain records.

    Amounts use Decimal to avoid binary floating-point rounding errors.
    """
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

    # Stable sort preserves file order among transactions on the same date.
    transactions.sort(key=lambda transaction: transaction["date"])
    return transactions


def parse_balances(path: str) -> List[Balance]:
    """Parse a balances CSV into date-sorted domain records."""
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

    balances.sort(key=lambda balance: balance["date"])
    return balances


def load_test_case(directory: str) -> tuple[List[Transaction], List[Balance]]:
    """Load transactions.csv and balances.csv from a test-case directory."""
    transactions = parse_transactions(os.path.join(directory, "transactions.csv"))
    balances = parse_balances(os.path.join(directory, "balances.csv"))
    return transactions, balances
