# Architecture

Component-level view of how data flows from the raw CSV files through parsing
into the two analysis passes — `reconcile` (does each day match?) and
`classify` (why doesn't it?).

## Component diagram

```mermaid
flowchart TB
    %% ---------- Inputs ----------
    subgraph inputs["Inputs (CSV)"]
        txCSV["transactions.csv<br/>date, amount"]
        balCSV["balances.csv<br/>date, balance"]
    end

    %% ---------- Parsing layer ----------
    subgraph parse["reconcile.py — parsing"]
        pTx["parse_transactions()<br/>→ list[Transaction]<br/>Decimal, sorted by date"]
        pBal["parse_balances()<br/>→ list[Balance]<br/>Decimal, sorted by date"]
        load["load_test_case(dir)"]
    end

    %% ---------- Analysis passes ----------
    subgraph core["reconcile.py — core"]
        rec["reconcile(transactions, balances)<br/>single-pass cumulative total<br/>→ list[{date, reconciles}]"]
    end

    subgraph diag["classify.py — diagnostics"]
        cp["_change_points()<br/>delta_d = reported − expected<br/>discrepancy_d = Δdelta"]
        shape["shape: pair +X ↔ −X<br/>timing vs permanent"]
        fp["fingerprint permanent:<br/>sign error (2×) ·<br/>transposition (÷9) ·<br/>unrecorded (+ candidate)"]
        cls["classify(transactions, balances)<br/>→ list[Finding]"]
    end

    %% ---------- Consumers ----------
    subgraph out["Consumers"]
        cli["run.py (CLI)<br/>per-day status +<br/>'likely causes'"]
        tests["test_reconcile.py<br/>vs expected.json /<br/>expected_findings.json"]
    end

    %% ---------- Edges ----------
    txCSV --> pTx
    balCSV --> pBal
    load -.calls.-> pTx
    load -.calls.-> pBal

    pTx -- "transactions" --> rec
    pBal -- "balances" --> rec
    pTx -- "transactions" --> cls
    pBal -- "balances" --> cls

    cls --> cp --> shape --> fp --> cls

    rec -- "list[Result]" --> cli
    cls -- "list[Finding]" --> cli
    rec --> tests
    cls --> tests

    %% classify reuses the parsed types from reconcile.py
    core -. "Transaction / Balance types" .-> diag
```

## Flow, in words

1. **Parse.** `parse_transactions` / `parse_balances` turn the two CSVs into
   `Decimal`, date-sorted lists. `load_test_case` is a convenience that reads
   both from a fixture directory.
2. **Reconcile.** `reconcile()` walks the sorted data once, keeping a running
   transaction total and comparing it to each reported balance — yielding one
   `{date, reconciles}` per statement day.
3. **Classify (only needed to explain mismatches).** `classify()` recomputes
   the delta series independently, isolates the non-zero **change points**,
   pairs `+X ↔ −X` into **timing differences**, and fingerprints the leftover
   **permanent** discrepancies as sign errors, transpositions, or unrecorded
   transactions. Fully-reconciled input yields no findings.
4. **Consume.** `run.py` prints per-day status and, on any mismatch, the
   classified "likely causes." The test suite checks both passes against the
   `expected.json` / `expected_findings.json` fixtures.

Note the two passes are **independent and parallel** — `classify` does not call
`reconcile`; it only borrows the `Transaction` / `Balance` types. That keeps the
core balance check a pure function and layers diagnostics on top.
