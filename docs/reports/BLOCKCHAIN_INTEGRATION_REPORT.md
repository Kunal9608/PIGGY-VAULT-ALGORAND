# Blockchain Integration Report

- **Wallet SDKs**: Locally packaged browser ES modules in `frontend/vendor/algorand/algosdk.esm.js` and `frontend/vendor/pera-wallet/pera-wallet-connect.esm.js` (documented in `docs/architecture/VENDOR_PACKAGING.md`).
- **Ownership Proof**: `wallet_service.py` issues domain/nonce/network-bound challenges verified server-side via ed25519 (`algosdk.util.verify_bytes`).
- **Transaction Engine**: `tx_engine.py` constructs transaction intents, computes group IDs, and independently verifies confirmed transactions via Algod/Indexer before updating PostgreSQL.
- **External Action Required**: Deploy V2 contract (`python blockchain/deployment/deploy_v2.py`) with a funded Testnet account and set `ALGORAND_V2_APP_ID` in `.env`.
