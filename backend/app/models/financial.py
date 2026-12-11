"""Financial transactions, intents, double-entry ledger, price quotes, and idempotency."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    Numeric,
    String,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.constants import TxStatus
from backend.app.database.base import Base, TimestampMixin, new_uuid


class TransactionIntent(Base, TimestampMixin):
    __tablename__ = "transaction_intents"
    __table_args__ = (
        CheckConstraint("amount_microalgo >= 0", name="intent_non_negative_amount"),
        CheckConstraint("fee_microalgo >= 0", name="intent_non_negative_fee"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    vault_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("vaults.id", ondelete="CASCADE"), nullable=False, index=True)
    wallet_address: Mapped[str] = mapped_column(String(58), nullable=False, index=True)
    network: Mapped[str] = mapped_column(String(16), nullable=False, default="testnet")
    app_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    tx_type: Mapped[str] = mapped_column(String(32), nullable=False)
    amount_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    mbr_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    fee_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=1000)
    expected_group_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    unsigned_txns_json: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=TxStatus.CREATED.value, index=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)


class FinancialTransaction(Base, TimestampMixin):
    __tablename__ = "financial_transactions"
    __table_args__ = (
        CheckConstraint("amount_microalgo >= 0", name="tx_non_negative_amount"),
        CheckConstraint("fee_microalgo >= 0", name="tx_non_negative_fee"),
        UniqueConstraint("tx_id", "network", name="uq_fin_tx_id_network"),
        Index("ix_fin_tx_user_created", "user_id", "created_at"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    intent_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("transaction_intents.id", ondelete="SET NULL"), nullable=True, index=True)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    vault_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("vaults.id", ondelete="SET NULL"), nullable=True, index=True)
    tx_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    group_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    network: Mapped[str] = mapped_column(String(16), nullable=False, default="testnet")
    app_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    wallet_address: Mapped[str] = mapped_column(String(58), nullable=False, index=True)
    tx_type: Mapped[str] = mapped_column(String(32), nullable=False)
    amount_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    fee_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    inr_quote_at_tx: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    confirmed_round: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    chain_timestamp: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    idempotency_key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=TxStatus.PENDING.value, index=True)
    failure_reason: Mapped[Optional[str]] = mapped_column(String(255), nullable=True)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class LedgerAccount(Base, TimestampMixin):
    __tablename__ = "ledger_accounts"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    code: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    name: Mapped[str] = mapped_column(String(128), nullable=False)
    account_type: Mapped[str] = mapped_column(String(32), nullable=False)  # asset | liability | reserve | fee
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    vault_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("vaults.id", ondelete="SET NULL"), nullable=True, index=True)


class LedgerEntry(Base, TimestampMixin):
    __tablename__ = "ledger_entries"
    __table_args__ = (
        CheckConstraint("amount_microalgo > 0", name="ledger_positive_amount"),
        CheckConstraint("debit_account_id != credit_account_id", name="ledger_distinct_accounts"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    transaction_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("financial_transactions.id", ondelete="RESTRICT"), nullable=False, index=True)
    debit_account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ledger_accounts.id", ondelete="RESTRICT"), nullable=False, index=True)
    credit_account_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("ledger_accounts.id", ondelete="RESTRICT"), nullable=False, index=True)
    amount_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False)
    entry_type: Mapped[str] = mapped_column(String(32), nullable=False)
    description: Mapped[str] = mapped_column(String(255), nullable=False, default="")


class PriceQuote(Base, TimestampMixin):
    __tablename__ = "price_quotes"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    pair: Mapped[str] = mapped_column(String(16), nullable=False, default="ALGO/INR", index=True)
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="coingecko")
    price_inr: Mapped[Decimal] = mapped_column(Numeric(18, 6), nullable=False)
    fetched_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    is_stale: Mapped[bool] = mapped_column(nullable=False, default=False)


class IdempotencyKey(Base, TimestampMixin):
    __tablename__ = "idempotency_keys"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    key: Mapped[str] = mapped_column(String(128), nullable=False, unique=True, index=True)
    scope: Mapped[str] = mapped_column(String(64), nullable=False)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
    request_hash: Mapped[str] = mapped_column(String(64), nullable=False)
    response_status: Mapped[Optional[int]] = mapped_column(Integer, nullable=True)
    response_body_json: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
