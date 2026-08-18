"""Discrepancy classification for bank reconciliation.

`reconcile()` (in reconcile.py) answers *whether* each statement day matches.
This module answers *why* it doesn't. It layers on top of the same inputs and
emits a list of findings that read the way an accountant would reason about a
reconciliation.

The diagnostic signal is the **delta series**:

    delta_d       = reported_balance_d - expected_running_total_d
    discrepancy_d = delta_d - delta_(d-1)

`discrepancy_d` is the net *unexplained* movement introduced over the interval
ending on statement day `d`. A day where it is zero is fully explained. The
non-zero days ("change points") are what we classify, using two ideas:

  * Shape over time
      - a change point of +X later reversed by an equal -X is a **timing
        difference** (an outstanding check / deposit in transit) — normal, and
        self-correcting.
      - a change point that is never reversed is a **permanent** discrepancy.

  * Numeric fingerprint of a permanent discrepancy `s`
      - `s == 2 * amount` of a recorded transaction  -> **sign error**
      - the recorded value is a digit rearrangement of the corrected value
        (equivalently `|s|` divisible by 9 with matching digits)
                                                        -> **transposition**
      - otherwise                                       -> **unrecorded
        transaction** (with a suggested duplicate/misdate match when an
        existing transaction has the same amount).

The account is assumed to start at a zero balance (see README).
"""

from __future__ import annotations

from datetime import date
from decimal import Decimal
from typing import List, Optional, TypedDict

from reconcile import Balance, Transaction

ZERO = Decimal("0")


class Candidate(TypedDict):
    date: str
    amount: str


class Finding(TypedDict):
    type: str                       # timing_difference | sign_error |
                                    # transposition | unrecorded_transaction
    amount: str                     # signed discrepancy, e.g. "-30.00"
    date: str                       # day the discrepancy appears / originates
    cleared_date: Optional[str]     # timing differences only; else None
    candidate: Optional[Candidate]  # a suggested matching transaction, if any
    suggested_amount: Optional[str] # corrected value (sign error / transposition)
    message: str                    # human-readable summary


# --------------------------------------------------------------------------- #
# Internal helpers
# --------------------------------------------------------------------------- #

class _ChangePoint(TypedDict):
    date: str
    disc: Decimal                   # discrepancy_d (signed)
    interval: List[Transaction]     # transactions posted in this interval


def _change_points(
    transactions: List[Transaction],
    balances: List[Balance],
) -> List[_ChangePoint]:
    """Walk the statement once, returning the days where the delta changes."""
    txns = sorted(transactions, key=lambda t: t["date"])
    rows = sorted(balances, key=lambda b: b["date"])

    points: List[_ChangePoint] = []
    running = ZERO       # expected cumulative total
    prev_delta = ZERO
    ti = 0
    for b in rows:
        interval: List[Transaction] = []
        while ti < len(txns) and txns[ti]["date"] <= b["date"]:
            running += txns[ti]["amount"]
            interval.append(txns[ti])
            ti += 1
        delta = b["balance"] - running
        disc = delta - prev_delta
        if disc != ZERO:
            points.append({"date": b["date"], "disc": disc, "interval": interval})
        prev_delta = delta
    return points


def _cents_digits(amount: Decimal) -> str:
    """Absolute value expressed as a digit string of whole cents."""
    return str(int((abs(amount) * 100).to_integral_value()))


def _is_transposition(recorded: Decimal, correct: Decimal) -> bool:
    """True if `recorded` is a digit rearrangement of `correct` (same sign,
    same digit multiset, different value) — the classic transposition typo."""
    if correct == ZERO or recorded == correct:
        return False
    if (recorded < ZERO) != (correct < ZERO):
        return False
    dr = _cents_digits(recorded)
    dc = _cents_digits(correct)
    width = max(len(dr), len(dc))
    return sorted(dr.zfill(width)) == sorted(dc.zfill(width))


def _candidate(t: Transaction) -> Candidate:
    return {"date": t["date"], "amount": str(t["amount"])}


def _days_between(start: str, end: str) -> int:
    return (date.fromisoformat(end) - date.fromisoformat(start)).days


# --------------------------------------------------------------------------- #
# Public API
# --------------------------------------------------------------------------- #

def classify(
    transactions: List[Transaction],
    balances: List[Balance],
) -> List[Finding]:
    """Diagnose the discrepancies between transactions and the bank statement.

    Returns a list of findings (empty if everything reconciles). Findings are
    ordered by the date the discrepancy appears.
    """
    points = _change_points(transactions, balances)
    all_txns = sorted(transactions, key=lambda t: t["date"])

    # --- shape: pair off timing differences ------------------------------- #
    # A change point of +X reversed by a later -X is a timing difference.
    open_points: List[_ChangePoint] = []
    timing: List[tuple[_ChangePoint, _ChangePoint]] = []
    permanent: List[_ChangePoint] = []
    for cp in points:
        match = next((op for op in open_points if op["disc"] == -cp["disc"]), None)
        if match is not None:
            open_points.remove(match)
            timing.append((match, cp))
        else:
            open_points.append(cp)
    permanent.extend(open_points)

    findings: List[Finding] = []

    for origin, cleared in timing:
        amount = origin["disc"]
        days = _days_between(origin["date"], cleared["date"])
        findings.append({
            "type": "timing_difference",
            "amount": str(amount),
            "date": origin["date"],
            "cleared_date": cleared["date"],
            "candidate": None,
            "suggested_amount": None,
            "message": (
                f"Timing difference: {abs(amount)} appeared on {origin['date']} "
                f"and cleared the bank on {cleared['date']} "
                f"(outstanding {days} day(s)) — self-correcting, not an error."
            ),
        })

    for cp in permanent:
        findings.append(_classify_permanent(cp, all_txns))

    findings.sort(key=lambda f: f["date"])
    return findings


def _classify_permanent(
    cp: _ChangePoint,
    all_txns: List[Transaction],
) -> Finding:
    s = cp["disc"]
    d = cp["date"]
    interval = cp["interval"]

    # 1) Sign error: a recorded transaction whose sign is flipped throws the
    #    running total off by exactly twice its amount (s == -2 * amount).
    for t in interval:
        if t["amount"] * 2 == -s:
            corrected = -t["amount"]
            return {
                "type": "sign_error",
                "amount": str(s),
                "date": d,
                "cleared_date": None,
                "candidate": _candidate(t),
                "suggested_amount": str(corrected),
                "message": (
                    f"Possible sign error: {t['amount']} recorded on {t['date']} "
                    f"looks like it should be {corrected} "
                    f"(would clear a {s} discrepancy)."
                ),
            }

    # 2) Transposition: a recorded value whose digits are rearranged. The
    #    corrected value for a lone offending transaction is amount + s.
    for t in interval:
        corrected = t["amount"] + s
        if _is_transposition(t["amount"], corrected):
            return {
                "type": "transposition",
                "amount": str(s),
                "date": d,
                "cleared_date": None,
                "candidate": _candidate(t),
                "suggested_amount": str(corrected),
                "message": (
                    f"Possible transposition: {t['amount']} on {t['date']} may be a "
                    f"digit swap of {corrected} (difference {s} is divisible by 9)."
                ),
            }

    # 3) Otherwise the statement moved an amount the books never recorded.
    #    Suggest an existing transaction of the same amount as a likely
    #    duplicate or misdated entry.
    dup = next((t for t in all_txns if t["amount"] == s and t["date"] != d), None)
    message = (
        f"Unrecorded transaction: the statement moved {s} around {d} "
        f"with no matching entry in your records."
    )
    if dup is not None:
        message += f" Possibly a duplicate of {dup['amount']} on {dup['date']}."
    return {
        "type": "unrecorded_transaction",
        "amount": str(s),
        "date": d,
        "cleared_date": None,
        "candidate": _candidate(dup) if dup is not None else None,
        "suggested_amount": None,
        "message": message,
    }
