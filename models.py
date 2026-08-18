"""Shared domain types for reconciliation and discrepancy classification."""

from __future__ import annotations

from decimal import Decimal
from typing import TypedDict


class Transaction(TypedDict):
    date: str          # ISO date, e.g. "2025-06-01"
    amount: Decimal    # signed; positive = deposit, negative = withdrawal


class Balance(TypedDict):
    date: str          # ISO date
    balance: Decimal   # reported account balance on that day


class Result(TypedDict):
    date: str
    reconciles: bool
