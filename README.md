# Balance Reconciliation

Given a user's **transactions** (date, amount) and a bank's **daily balance
statement** (date, balance), determine for each statement day whether the
running total of all transactions up to and including that day matches the
reported balance.

## Architecture

![Balance reconciliation architecture](docs/architecture.png)

## Assumptions

- Account balance starts at 0

## Layout

```
models.py            # shared Transaction, Balance, and Result types
parse.py             # CSV parsing into sorted, Decimal-backed records
reconcile.py         # core reconciliation check (does each day match?)
classify.py          # discrepancy classification (why doesn't it match?)
run.py               # CLI runner
test_reconcile.py    # data-driven pytest suite
test-cases/          # fixtures: transactions.csv, balances.csv, expected.json,
                     #           and (where applicable) expected_findings.json
```

## The reconcile contract

```python
reconcile(transactions, balances) -> list[{"date": str, "reconciles": bool}]
```

- `transactions`: `list[{"date": str, "amount": Decimal}]`
- `balances`: `list[{"date": str, "balance": Decimal}]` (sorted by date)
- returns one result per balance row, order-preserving.

`parse.py` owns file I/O (`parse_transactions`, `parse_balances`,
`load_test_case`) while `reconcile.py` stays independent of CSV and operates
only on parsed domain records. Amounts are parsed as `Decimal` so cent
arithmetic is exact — see `test8-floating-point`.

## Discrepancy classification

`reconcile()` says *whether* a day matches; `classify()` says *why* it doesn't.

```python
classify(transactions, balances) -> list[Finding]   # empty if fully reconciled
```

It reads the **delta series** — `delta_d = reported_d - expected_d`, and its
day-over-day change `discrepancy_d` — and emits accountant-facing findings:

| finding | signal | example fixture |
|---------|--------|-----------------|
| `timing_difference`      | a `+X` change reversed by a later `-X` (outstanding check / deposit in transit — normal, self-correcting) | `test11-timing-outstanding-check`, `test2-mismatch` |
| `sign_error`             | permanent discrepancy `== 2 ×` a recorded transaction (a debit booked as a credit) | `test14-sign-error` |
| `transposition`          | recorded value is a digit rearrangement of the corrected value (difference divisible by 9) | `test15-transposition` |
| `unrecorded_transaction` | permanent discrepancy with no matching entry; suggests a duplicate/misdate when an amount matches | `test12-missing-bank-fee`, `test13-duplicate-charge` |

Each `Finding` carries `type`, signed `amount`, `date`, optional `cleared_date`
(timing), optional `candidate` transaction, optional `suggested_amount`
(corrected value), and a human-readable `message`. Fully-reconciled inputs
produce no findings.

## Run

```bash
python run.py --case test-cases/test1-sample
python run.py path/to/transactions.csv path/to/balances.csv
pytest
```
