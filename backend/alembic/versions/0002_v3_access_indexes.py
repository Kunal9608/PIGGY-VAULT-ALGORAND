"""Protect API-only tables from direct public access and index hot query paths.

Revision ID: 0002_v3_access_indexes
Revises: 0001_v2_initial
"""
from alembic import op

revision = "0002_v3_access_indexes"
down_revision = "0001_v2_initial"
branch_labels = None
depends_on = None

# No anon/authenticated policies: clients must use the authenticated FastAPI API.
# The server/migration owner retains access. Separate least-privilege tenant roles
# and per-user policies require a subsequent, integration-tested role rollout.
TABLES = (
    "users", "roles", "user_roles", "user_settings", "auth_challenges", "auth_sessions",
    "login_attempts", "wallet_accounts", "wallet_verification_challenges", "vaults",
    "vault_events", "transaction_intents", "financial_transactions", "ledger_accounts",
    "ledger_entries", "price_quotes", "idempotency_keys", "blockchain_applications",
    "blockchain_sync_state", "reconciliation_runs", "reconciliation_findings",
    "notifications", "email_outbox", "email_delivery_events", "audit_logs",
    "security_events", "background_jobs", "event_outbox", "system_settings",
)
INDEXES = (
    ("ix_price_pair_fetched_v3", "price_quotes", ["pair", "fetched_at"]),
    ("ix_auth_challenge_user_created_v3", "auth_challenges", ["user_id", "created_at"]),
    ("ix_auth_challenge_ip_created_v3", "auth_challenges", ["request_ip_hash", "created_at"]),
    ("ix_vault_status_deadline_v3", "vaults", ["status", "deadline_at"]),
    ("ix_vault_user_created_v3", "vaults", ["user_id", "created_at"]),
    ("ix_fin_tx_status_created_v3", "financial_transactions", ["status", "created_at"]),
    ("ix_notification_user_created_v3", "notifications", ["user_id", "created_at"]),
)

def upgrade():
    for table in TABLES:
        op.execute(f'ALTER TABLE "{table}" ENABLE ROW LEVEL SECURITY')
    for name, table, columns in INDEXES:
        op.create_index(name, table, columns)

def downgrade():
    for name, table, _ in reversed(INDEXES):
        op.drop_index(name, table_name=table)
    # Retain RLS as a protective baseline; downgrades must not expose financial data.
