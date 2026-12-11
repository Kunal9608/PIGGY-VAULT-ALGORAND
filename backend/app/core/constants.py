"""Application-wide constants and domain enumerations."""
from enum import Enum

MICROALGO_PER_ALGO = 1_000_000
ALGO_DECIMALS = 6

# Unambiguous uppercase alphanumeric OTP alphabet (excludes O, 0, I, 1)
OTP_ALPHABET = "ABCDEFGHJKLMNPQRSTUVWXYZ23456789"
OTP_LETTERS = "ABCDEFGHJKLMNPQRSTUVWXYZ"
OTP_DIGITS = "23456789"

VAULT_BOX_SIZE_BYTES = 72
VAULT_MBR_MICROALGO = 35_000  # Conservative box MBR reserve per vault box
MIN_TXN_FEE_MICROALGO = 1_000


class UserRole(str, Enum):
    ADMIN = "admin"
    INVESTOR = "investor"


class AccountStatus(str, Enum):
    PENDING_VERIFICATION = "pending_verification"
    ACTIVE = "active"
    SUSPENDED = "suspended"


class OtpPurpose(str, Enum):
    LOGIN = "login"
    REGISTER = "register"
    SENSITIVE_OP = "sensitive_op"


class WalletStatus(str, Enum):
    PENDING = "pending"
    VERIFIED = "verified"
    UNLINKED = "unlinked"


class VaultStatus(str, Enum):
    DRAFT = "draft"
    CREATION_PENDING = "creation_pending"
    ACTIVE = "active"
    TARGET_REACHED = "target_reached"
    DEADLINE_REACHED = "deadline_reached"
    ELIGIBLE_FOR_WITHDRAWAL = "eligible_for_withdrawal"
    WITHDRAWAL_PENDING = "withdrawal_pending"
    WITHDRAWN = "withdrawn"
    REQUIRES_RECONCILIATION = "requires_reconciliation"


class TxType(str, Enum):
    CREATE_VAULT = "create_vault"
    DEPOSIT = "deposit"
    WITHDRAW = "withdraw"
    LEGACY_RECONCILE = "legacy_reconcile"


class TxStatus(str, Enum):
    CREATED = "created"
    AWAITING_SIGNATURE = "awaiting_signature"
    SIGNED = "signed"
    SUBMITTED = "submitted"
    PENDING = "pending"
    CONFIRMED = "confirmed"
    FAILED = "failed"
    REJECTED = "rejected"
    EXPIRED = "expired"
    UNKNOWN = "unknown"
    REQUIRES_RECONCILIATION = "requires_reconciliation"


class EmailPriority(int, Enum):
    CRITICAL_OTP = 0
    SECURITY = 1
    FINANCIAL = 2
    GENERAL = 3


class OutboxStatus(str, Enum):
    PENDING = "pending"
    PROCESSING = "processing"
    SENT = "sent"
    DELIVERED = "delivered"
    FAILED = "failed"
    DEAD_LETTER = "dead_letter"
    CANCELLED = "cancelled"


class JobStatus(str, Enum):
    PENDING = "pending"
    RUNNING = "running"
    COMPLETED = "completed"
    FAILED = "failed"
    DEAD_LETTER = "dead_letter"
