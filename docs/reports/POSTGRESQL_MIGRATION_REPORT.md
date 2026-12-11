# PostgreSQL Migration Report

- **Schema**: 29 normalized PostgreSQL tables defined across `backend/app/models/` and initialized in `backend/alembic/versions/0001_v2_initial_schema.py`.
- **Offline DDL Verification**: `alembic upgrade head --sql` verified cleanly for PostgreSQL dialect.
- **SQLite Migration Utility**: `scripts/migrate_legacy_data.py` supports `--dry-run`, exact `Decimal`-to-`microALGO` conversion, duplicate detection, and imports V1 records with `legacy_unverified=True` and `status='requires_reconciliation'`.
- **External Dependency Note**: Live `alembic upgrade head` against local PostgreSQL requires setting a valid `DATABASE_URL` password in `.env`.
