# Smart Contract Security Report

- **Contract**: `blockchain/contracts/piggy_vault_v2.py` (TEAL v8).
- **Testnet Algod Compile**: Verified (`Approval Hash: XZHF6AQ2MLB75XSRL7X63AUHRNL3KESJXO4N34ESELIYLGWH5GDFWEQAXM`, 796 bytes compiled).
- **Hardened Invariants**:
  - `UpdateApplication`, `DeleteApplication`, `OptIn`, `CloseOut`, `ClearState` unconditionally rejected.
  - `RekeyTo == ZeroAddress` and `CloseRemainderTo == ZeroAddress` enforced on all outer & grouped transactions.
  - Fixed 48-byte box key (`sender[32] || vault_id[16]`) isolating 32-byte vault state.
  - Overflow guards on deposits and payouts; `BoxDelete` executed on `withdraw` to prevent duplicate payouts.
  - Explicit `35,000 microALGO` MBR reserve funded on `create_goal` and refunded on `withdraw`; caller pays pooled inner txn fee (`Txn.fee() >= 2 * min_txn_fee`).
- **Legacy Preservation**: V1 App `757858796` archived under `blockchain/contracts/legacy/` and never modified or overwritten.
