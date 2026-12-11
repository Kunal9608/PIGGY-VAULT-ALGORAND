# Financial Invariants Report

- **Exact Integer Storage**: All ALGO balances, targets, fees, and MBR reserves use `BigInteger` `microALGO` (`1 ALGO = 1,000,000 microALGO`).
- **Exact Decimal FX**: CoinGecko quotes and INR snapshots use `Numeric(18, 6)` / `Decimal` — zero floating-point balances.
- **Double-Entry Operational Ledger**: `record_verified_deposit_ledger` and `record_verified_withdrawal_ledger` enforce distinct debit/credit accounts and positive amounts.
- **Idempotency**: Confirmed transactions settle at most once (`apply_confirmed_transaction` + unique `idempotency_key` & `(tx_id, network)` constraint).
- **Verified**: `tests/financial/test_ledger_and_reconciliation.py` passes all 3 tests.
