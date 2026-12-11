# Test Results

- **Command**: `pytest -v`
- **Outcome**: **15 passed, 0 failed** (duration: `23.13s`).
- **Command**: `ruff check backend blockchain scripts tests`
- **Outcome**: **All checks passed** (exit code 0).
- **Command**: `python blockchain/contracts/piggy_vault_v2.py` + Algorand Testnet `/v2/teal/compile`
- **Outcome**: **Passed** (`XZHF6AQ2MLB75XSRL7X63AUHRNL3KESJXO4N34ESELIYLGWH5GDFWEQAXM`).
- **Harness Note**: Unit, security, financial, and browser DB fixtures used an isolated `aiosqlite` dialect adapter in `tests/conftest.py` while keeping production models 100% PostgreSQL (`alembic upgrade head --sql` verified).
