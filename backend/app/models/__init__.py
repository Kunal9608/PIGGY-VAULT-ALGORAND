"""Export all 29 PostgreSQL models for Alembic metadata discovery."""
from backend.app.models.auth import (
    AuthChallenge,
    AuthSession,
    LoginAttempt,
    Role,
    User,
    UserRoleAssignment,
    UserSettings,
)
from backend.app.models.blockchain_ops import (
    BlockchainApplication,
    BlockchainSyncState,
    ReconciliationFinding,
    ReconciliationRun,
)
from backend.app.models.comms_audit import (
    AuditLog,
    BackgroundJob,
    EmailDeliveryEvent,
    EmailOutbox,
    EventOutbox,
    Notification,
    SecurityEvent,
    SystemSetting,
)
from backend.app.models.financial import (
    FinancialTransaction,
    IdempotencyKey,
    LedgerAccount,
    LedgerEntry,
    PriceQuote,
    TransactionIntent,
)
from backend.app.models.wallet_vault import (
    Vault,
    VaultEvent,
    WalletAccount,
    WalletVerificationChallenge,
)

__all__ = [
    "User",
    "Role",
    "UserRoleAssignment",
    "UserSettings",
    "AuthChallenge",
    "AuthSession",
    "LoginAttempt",
    "WalletAccount",
    "WalletVerificationChallenge",
    "Vault",
    "VaultEvent",
    "FinancialTransaction",
    "TransactionIntent",
    "BlockchainApplication",
    "BlockchainSyncState",
    "ReconciliationRun",
    "ReconciliationFinding",
    "LedgerAccount",
    "LedgerEntry",
    "PriceQuote",
    "Notification",
    "EmailOutbox",
    "EmailDeliveryEvent",
    "AuditLog",
    "SecurityEvent",
    "IdempotencyKey",
    "BackgroundJob",
    "EventOutbox",
    "SystemSetting",
]
