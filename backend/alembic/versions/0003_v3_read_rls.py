"""Database-enforced tenant isolation for authenticated investor read endpoints.

Revision ID: 0003_v3_read_rls
Revises: 0002_v3_access_indexes
"""
from alembic import op

revision = "0003_v3_read_rls"
down_revision = "0002_v3_access_indexes"
branch_labels = None
depends_on = None

OWNER = "NULLIF(current_setting('piggy.user_id', true), '')::uuid"
POLICIES = {
    "users": f"id = {OWNER}",
    "user_settings": f"user_id = {OWNER}",
    "auth_sessions": f"user_id = {OWNER}",
    "wallet_accounts": f"user_id = {OWNER}",
    "vaults": f"user_id = {OWNER}",
    "financial_transactions": f"user_id = {OWNER}",
    "notifications": f"user_id = {OWNER}",
    "event_outbox": f"user_id = {OWNER}",
    "vault_events": f"EXISTS (SELECT 1 FROM vaults v WHERE v.id = vault_id AND v.user_id = {OWNER})",
    "ledger_entries": f"EXISTS (SELECT 1 FROM financial_transactions t WHERE t.id = transaction_id AND t.user_id = {OWNER})",
}

def upgrade():
    op.execute("""
        DO $$
        BEGIN
            IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'piggy_vault_reader') THEN
                CREATE ROLE piggy_vault_reader NOLOGIN NOSUPERUSER NOCREATEDB NOCREATEROLE NOINHERIT NOBYPASSRLS;
            END IF;
            IF EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'piggy_vault_reader'
                       AND (rolsuper OR rolbypassrls OR rolcanlogin OR rolcreaterole OR rolcreatedb)) THEN
                RAISE EXCEPTION 'Unsafe existing piggy_vault_reader role';
            END IF;
        END $$;
    """)
    op.execute("GRANT piggy_vault_reader TO CURRENT_USER")
    op.execute("GRANT USAGE ON SCHEMA public TO piggy_vault_reader")
    for table, predicate in POLICIES.items():
        op.execute(f'GRANT SELECT ON "{table}" TO piggy_vault_reader')
        op.execute(f'CREATE POLICY piggy_read_own ON "{table}" FOR SELECT TO piggy_vault_reader USING ({predicate})')

def downgrade():
    for table in POLICIES:
        op.execute(f'DROP POLICY IF EXISTS piggy_read_own ON "{table}"')
        op.execute(f'REVOKE SELECT ON "{table}" FROM piggy_vault_reader')
    # Role can be shared by test databases; never drop it from a shared cluster.
