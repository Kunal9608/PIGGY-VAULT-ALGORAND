# Production Preflight Report

- **Script**: `python scripts/production_preflight.py`
- **Verified Local Checks**:
  - `[PASS]` `frontend/index.html`
  - `[PASS]` `frontend/vendor/algorand/algosdk.esm.js`
  - `[PASS]` `frontend/vendor/pera-wallet/pera-wallet-connect.esm.js`
  - `[PASS]` `blockchain/artifacts/piggy_vault_v2_approval.teal`
  - `[PASS]` `blockchain/artifacts/piggy_vault_v2_clear.teal`
  - `[PASS]` `https://testnet-api.algonode.cloud/v2/status` reachable
- **Production Runtime Requirements**:
  1. Valid `DATABASE_URL` credentials & `cd backend && alembic upgrade head`.
  2. Live Redis URL (`REDIS_URL`).
  3. Live `BREVO_API_KEY` & verified `BREVO_SENDER_EMAIL`.
  4. Deploy `blockchain/deployment/deploy_v2.py` and set `ALGORAND_V2_APP_ID`.
