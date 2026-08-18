#!/usr/bin/env python3
"""CLI runner for the reconciliation feature.

Usage:
    python run.py <transactions.csv> <balances.csv>
    python run.py --case test-cases/test1-sample

Prints one line per bank balance date indicating whether it reconciles.
"""

from __future__ import annotations

import argparse
import sys

from classify import classify
from parse import load_test_case, parse_balances, parse_transactions
from reconcile import reconcile


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description="Reconcile bank balances against transactions.")
    parser.add_argument("transactions", nargs="?", help="path to transactions.csv")
    parser.add_argument("balances", nargs="?", help="path to balances.csv")
    parser.add_argument("--case", help="path to a test-case directory containing both CSVs")
    args = parser.parse_args(argv)

    if args.case:
        transactions, balances = load_test_case(args.case)
    elif args.transactions and args.balances:
        transactions = parse_transactions(args.transactions)
        balances = parse_balances(args.balances)
    else:
        parser.error("provide either --case DIR or both transactions and balances paths")
        return 2

    results = reconcile(transactions, balances)

    all_ok = True
    for r in results:
        ok = bool(r["reconciles"])
        all_ok = all_ok and ok
        mark = "OK " if ok else "MISMATCH"
        print(f"{r['date']}  {mark}")

    if all_ok:
        print("\nAll balances reconcile.")
        return 0

    findings = classify(transactions, balances)
    print("\nDiscrepancies found. Likely causes:")
    if findings:
        for f in findings:
            print(f"  - {f['message']}")
    else:
        print("  - (unable to classify)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
