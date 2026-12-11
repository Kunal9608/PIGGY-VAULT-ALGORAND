# Blockchain Reconciliation Report

- **Engine**: `backend/app/services/reconciliation/service.py` inspects pending transactions, evaluates unverified legacy vaults, checks on-chain application escrow balance, writes `ReconciliationRun` & `ReconciliationFinding` records, and updates `BlockchainSyncState`.
- **Legacy Discrepancy Confirmed**: Baseline audit of App `757858796` showed `0` active boxes on Testnet while V1 SQLite held 1 row (`bike`, `2.0 ALGO`). V2 flags this row as `legacy_unverified` rather than trusting unverified balances.
