"""Wallet ownership verification and investor savings vault models."""
from __future__ import annotations

import uuid
from datetime import datetime
from decimal import Decimal
from typing import Optional

from sqlalchemy import (
    BigInteger,
    Boolean,
    CheckConstraint,
    DateTime,
    ForeignKey,
    Index,
    Numeric,
    String,
    Text,
    UniqueConstraint,
)
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.core.constants import VaultStatus, WalletStatus
from backend.app.database.base import Base, TimestampMixin, new_uuid


class WalletAccount(Base, TimestampMixin):
    __tablename__ = "wallet_accounts"
    __table_args__ = (
        UniqueConstraint("address", "network", name="uq_wallet_address_network"),
        Index("ix_wallet_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    address: Mapped[str] = mapped_column(String(58), nullable=False, index=True)
    network: Mapped[str] = mapped_column(String(16), nullable=False, default="testnet")
    provider: Mapped[str] = mapped_column(String(32), nullable=False, default="pera")
    status: Mapped[str] = mapped_column(String(24), nullable=False, default=WalletStatus.PENDING.value)
    is_primary: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    unlinked_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    last_known_balance_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class WalletVerificationChallenge(Base, TimestampMixin):
    __tablename__ = "wallet_verification_challenges"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    user_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="CASCADE"), nullable=False, index=True)
    wallet_address: Mapped[str] = mapped_column(String(58), nullable=False, index=True)
    network: Mapped[str] = mapped_column(String(16), nullable=False, default="testnet")
    domain: Mapped[str] = mapped_column(String(255), nullable=False)
    intended_action: Mapped[str] = mapped_column(String(64), nullable=False, default="link_wallet")
    nonce: Mapped[str] = mapped_column(String(64), nullable=False, unique=True)
    challenge_message: Mapped[str] = mapped_column(Text, nullable=False)
    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class Vault(Base, TimestampMixin):
    __tablename__ = "vaults"
    __table_args__ = (
        CheckConstraint("target_microalgo > 0", name="vault_positive_target"),
        CheckConstraint("deposited_microalgo >= 0", name="vault_non_negative_deposited"),
        CheckConstraint("mbr_reserved_microalgo >= 0", name="vault_non_negative_mbr"),
        UniqueConstraint("box_key_hex", "app_id", name="uq_vault_box_app"),
        Index("ix_vaults_user_status", "user_id", "status"),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    user_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("users.id", ondelete="SET NULL"), nullable=True, index=True)
    wallet_address: Mapped[str] = mapped_column(String(58), nullable=False, index=True)
    app_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    network: Mapped[str] = mapped_column(String(16), nullable=False, default="testnet")
    vault_code: Mapped[str] = mapped_column(String(32), nullable=False, unique=True)
    box_key_hex: Mapped[str] = mapped_column(String(128), nullable=False)
    name: Mapped[str] = mapped_column(String(120), nullable=False)
    category: Mapped[str] = mapped_column(String(48), nullable=False, default="general")
    icon_name: Mapped[str] = mapped_column(String(48), nullable=False, default="vault")
    description: Mapped[Optional[str]] = mapped_column(Text, nullable=True)
    display_currency: Mapped[str] = mapped_column(String(8), nullable=False, default="INR")
    target_inr_snapshot: Mapped[Optional[Decimal]] = mapped_column(Numeric(18, 6), nullable=True)
    target_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False)
    deposited_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    mbr_reserved_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    deadline_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False, index=True)
    status: Mapped[str] = mapped_column(String(32), nullable=False, default=VaultStatus.DRAFT.value, index=True)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    legacy_unverified: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    onchain_verified_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    withdrawn_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)


class VaultEvent(Base, TimestampMixin):
    __tablename__ = "vault_events"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    vault_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("vaults.id", ondelete="CASCADE"), nullable=False, index=True)
    event_type: Mapped[str] = mapped_column(String(48), nullable=False, index=True)
    tx_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True, index=True)
    amount_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    confirmed_round: Mapped[Optional[int]] = mapped_column(BigInteger, nullable=True)
    metadata_json: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)
