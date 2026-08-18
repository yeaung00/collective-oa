"""Test suite for the reconciliation feature.

Each directory under `test-cases/` is a fixture containing:
  - transactions.csv  (date, amount)
  - balances.csv       (date, balance)
  - expected.json      (list of {date, reconciles} ground truth)

The tests are data-driven: every fixture is discovered automatically and run
against `reconcile.reconcile()`.
"""

from __future__ import annotations

import json
import os

import pytest

from classify import classify
from parse import load_test_case, parse_balances, parse_transactions
from reconcile import reconcile

TEST_CASES_DIR = os.path.join(os.path.dirname(__file__), "test-cases")

# Structural fields of a Finding compared in tests; the human-readable
# `message` is intentionally excluded so wording can change freely.
FINDING_FIELDS = ("type", "amount", "date", "cleared_date", "candidate", "suggested_amount")


def _discover_cases(fixture="expected.json"):
    cases = []
    for name in sorted(os.listdir(TEST_CASES_DIR)):
        path = os.path.join(TEST_CASES_DIR, name)
        if os.path.isdir(path) and os.path.exists(os.path.join(path, fixture)):
            cases.append(name)
    return cases


def _normalize(results):
    """Reduce results to a comparable (date, reconciles) list, order-preserving."""
    return [(r["date"], bool(r["reconciles"])) for r in results]


@pytest.mark.parametrize("case", _discover_cases())
def test_fixture(case):
    directory = os.path.join(TEST_CASES_DIR, case)
    transactions, balances = load_test_case(directory)

    with open(os.path.join(directory, "expected.json")) as f:
        expected = json.load(f)

    actual = reconcile(transactions, balances)

    assert _normalize(actual) == _normalize(expected)


# --------------------------------------------------------------------------- #
# Classification tests
# --------------------------------------------------------------------------- #

def _finding_fields(findings):
    return [{k: f[k] for k in FINDING_FIELDS} for f in findings]


@pytest.mark.parametrize("case", _discover_cases("expected_findings.json"))
def test_classification(case):
    directory = os.path.join(TEST_CASES_DIR, case)
    transactions, balances = load_test_case(directory)

    with open(os.path.join(directory, "expected_findings.json")) as f:
        expected = json.load(f)

    actual = classify(transactions, balances)

    assert _finding_fields(actual) == expected


def test_reconciled_cases_have_no_findings():
    """Any fixture where every day reconciles must produce zero findings."""
    for case in _discover_cases("expected.json"):
        directory = os.path.join(TEST_CASES_DIR, case)
        with open(os.path.join(directory, "expected.json")) as f:
            per_day = json.load(f)
        if all(r["reconciles"] for r in per_day):
            transactions, balances = load_test_case(directory)
            assert classify(transactions, balances) == [], f"{case} should be clean"


def test_every_finding_has_message():
    """Findings must carry a non-empty human-readable message for reports."""
    for case in _discover_cases("expected_findings.json"):
        transactions, balances = load_test_case(os.path.join(TEST_CASES_DIR, case))
        for finding in classify(transactions, balances):
            assert finding["message"], f"{case} finding missing message"


# --------------------------------------------------------------------------- #
# Parser-focused tests (independent of the core reconcile logic)
# --------------------------------------------------------------------------- #

def test_parse_transactions_types():
    txns = parse_transactions(
        os.path.join(TEST_CASES_DIR, "test1-sample", "transactions.csv")
    )
    assert txns, "expected at least one transaction"
    for t in txns:
        assert set(t) == {"date", "amount"}
        assert isinstance(t["date"], str)


def test_parse_balances_sorted():
    bals = parse_balances(
        os.path.join(TEST_CASES_DIR, "test7-out-of-order", "balances.csv")
    )
    dates = [b["date"] for b in bals]
    assert dates == sorted(dates)


def test_parse_empty_transactions():
    txns = parse_transactions(
        os.path.join(TEST_CASES_DIR, "test4-empty-transactions", "transactions.csv")
    )
    assert txns == []
