"""Blockchain registry, sync checkpoints, and reconciliation tracking models."""
from __future__ import annotations

import uuid
from datetime import datetime
from typing import Optional

from sqlalchemy import BigInteger, Boolean, DateTime, ForeignKey, Integer, String, Text, UniqueConstraint
from sqlalchemy.dialects.postgresql import JSONB, UUID
from sqlalchemy.orm import Mapped, mapped_column

from backend.app.database.base import Base, TimestampMixin, new_uuid


class BlockchainApplication(Base, TimestampMixin):
    __tablename__ = "blockchain_applications"
    __table_args__ = (UniqueConstraint("app_id", "network", name="uq_blockchain_app_network"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    app_id: Mapped[int] = mapped_column(BigInteger, nullable=False, index=True)
    network: Mapped[str] = mapped_column(String(16), nullable=False)
    version: Mapped[str] = mapped_column(String(16), nullable=False)  # legacy_v1 | v2
    app_address: Mapped[str] = mapped_column(String(58), nullable=False)
    creator_address: Mapped[Optional[str]] = mapped_column(String(58), nullable=True)
    is_active: Mapped[bool] = mapped_column(Boolean, nullable=False, default=True)
    is_legacy: Mapped[bool] = mapped_column(Boolean, nullable=False, default=False)
    approval_hash: Mapped[Optional[str]] = mapped_column(String(128), nullable=True)


class BlockchainSyncState(Base, TimestampMixin):
    __tablename__ = "blockchain_sync_state"
    __table_args__ = (UniqueConstraint("app_id", "network", name="uq_sync_state_app_network"),)

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    app_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    network: Mapped[str] = mapped_column(String(16), nullable=False)
    last_synced_round: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    last_synced_tx_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    last_synced_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="idle")


class ReconciliationRun(Base, TimestampMixin):
    __tablename__ = "reconciliation_runs"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    network: Mapped[str] = mapped_column(String(16), nullable=False)
    app_id: Mapped[int] = mapped_column(BigInteger, nullable=False)
    started_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    completed_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    status: Mapped[str] = mapped_column(String(24), nullable=False, default="running")
    checked_vaults: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    checked_transactions: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    findings_count: Mapped[int] = mapped_column(Integer, nullable=False, default=0)
    onchain_escrow_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    projected_escrow_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    summary_json: Mapped[Optional[dict]] = mapped_column(JSONB, nullable=True)


class ReconciliationFinding(Base, TimestampMixin):
    __tablename__ = "reconciliation_findings"

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), primary_key=True, default=new_uuid)
    run_id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True), ForeignKey("reconciliation_runs.id", ondelete="CASCADE"), nullable=False, index=True)
    vault_id: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), ForeignKey("vaults.id", ondelete="SET NULL"), nullable=True, index=True)
    tx_id: Mapped[Optional[str]] = mapped_column(String(64), nullable=True)
    severity: Mapped[str] = mapped_column(String(16), nullable=False, default="high")
    finding_type: Mapped[str] = mapped_column(String(64), nullable=False)
    expected_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    actual_microalgo: Mapped[int] = mapped_column(BigInteger, nullable=False, default=0)
    description: Mapped[str] = mapped_column(Text, nullable=False)
    resolution_status: Mapped[str] = mapped_column(String(24), nullable=False, default="open", index=True)
    resolved_at: Mapped[Optional[datetime]] = mapped_column(DateTime(timezone=True), nullable=True)
    resolved_by: Mapped[Optional[uuid.UUID]] = mapped_column(UUID(as_uuid=True), nullable=True)
