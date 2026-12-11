"""Enterprise Algorand transaction intent creation, verification, and settlement."""
from __future__ import annotations

import base64
import hashlib
import secrets
import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal
from typing import Optional

from algosdk import encoding, logic, transaction
from sqlalchemy import select
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.constants import (
    MICROALGO_PER_ALGO,
    MIN_TXN_FEE_MICROALGO,
    VAULT_MBR_MICROALGO,
    EmailPriority,
    TxStatus,
    TxType,
    VaultStatus,
    WalletStatus,
)
from backend.app.core.encryption import decrypt_field
from backend.app.core.exceptions import ConflictError, ForbiddenError, NotFoundError, ValidationError
from backend.app.events.bus import event_bus
from backend.app.integrations.algorand.client import algorand_client
from backend.app.integrations.coingecko.client import price_service
from backend.app.models.auth import User
from backend.app.models.financial import FinancialTransaction, TransactionIntent
from backend.app.models.wallet_vault import Vault, VaultEvent, WalletAccount
from backend.app.services.auth.service import record_audit_log
from backend.app.services.email.outbox import enqueue_email
from backend.app.services.financial.ledger import (
    record_verified_deposit_ledger,
    record_verified_withdrawal_ledger,
)
from backend.app.services.notifications.service import create_notification


def compute_v2_box_key(sender_address: str, vault_code: str) -> bytes:
    """Fixed-length 48-byte box key: 32-byte pubkey + 16-byte SHA256(vault_code)[:16]."""
    pk = encoding.decode_address(sender_address)
    digest = hashlib.sha256(vault_code.encode("utf-8")).digest()[:16]
    return pk + digest


def _suggested_params_from_algod(raw: dict) -> transaction.SuggestedParams:
    return transaction.SuggestedParams(
        fee=int(raw.get("fee", MIN_TXN_FEE_MICROALGO)),
        first=int(raw.get("last-round", 1)),
        last=int(raw.get("last-round", 1)) + 1000,
        gh=raw["genesis-hash"],
        gen=raw.get("genesis-id", "testnet-v1.0"),
        flat_fee=False,
        min_fee=int(raw.get("min-fee", MIN_TXN_FEE_MICROALGO)),
    )


async def _require_verified_wallet(db: AsyncSession, user_id: uuid.UUID, wallet_address: str) -> WalletAccount:
    wallet = (
        await db.execute(
            select(WalletAccount).where(
                WalletAccount.user_id == user_id,
                WalletAccount.address == wallet_address,
                WalletAccount.network == settings.ALGORAND_NETWORK,
                WalletAccount.status == WalletStatus.VERIFIED.value,
            )
        )
    ).scalar_one_or_none()
    if wallet is None:
        raise ForbiddenError("Wallet must be cryptographically verified before financial operations.")
    return wallet


async def create_vault_and_intent(
    db: AsyncSession,
    *,
    user: User,
    wallet_address: str,
    name: str,
    category: str,
    icon_name: str,
    description: Optional[str],
    display_currency: str,
    target_microalgo: int,
    target_inr_snapshot: Optional[Decimal],
    deadline_at: datetime,
    idempotency_key: str,
) -> tuple[Vault, TransactionIntent]:
    if target_microalgo <= 0:
        raise ValidationError("Target amount must be greater than zero microALGO.")
    now = datetime.now(timezone.utc)
    if deadline_at <= now:
        raise ValidationError("Vault deadline must be in the future.")

    await _require_verified_wallet(db, user.id, wallet_address)

    existing_intent = (
        await db.execute(select(TransactionIntent).where(TransactionIntent.idempotency_key == idempotency_key))
    ).scalar_one_or_none()
    if existing_intent is not None:
        if existing_intent.user_id != user.id or existing_intent.tx_type != TxType.CREATE_VAULT.value:
            raise ConflictError("Idempotency key already used.")
        vault = (await db.execute(select(Vault).where(Vault.id == existing_intent.vault_id))).scalar_one()
        return vault, existing_intent

    app_id = settings.ALGORAND_V2_APP_ID
    if not app_id or app_id == settings.ALGORAND_LEGACY_APP_ID:
        raise ValidationError("V2 Testnet contract is not configured; new vault creation is unavailable.")
    vault_code = f"V2-{secrets.token_hex(6).upper()}"
    box_key = compute_v2_box_key(wallet_address, vault_code)

    vault = Vault(
        user_id=user.id,
        wallet_address=wallet_address,
        app_id=app_id,
        network=settings.ALGORAND_NETWORK,
        vault_code=vault_code,
        box_key_hex=box_key.hex(),
        name=name.strip(),
        category=category.strip() or "general",
        icon_name=icon_name.strip() or "vault",
        description=description,
        display_currency=display_currency,
        target_inr_snapshot=target_inr_snapshot,
        target_microalgo=target_microalgo,
        deposited_microalgo=0,
        mbr_reserved_microalgo=VAULT_MBR_MICROALGO,
        deadline_at=deadline_at,
        status=VaultStatus.CREATION_PENDING.value,
        is_legacy=(app_id == settings.ALGORAND_LEGACY_APP_ID and not settings.ALGORAND_V2_APP_ID),
    )
    db.add(vault)
    await db.flush()

    raw_sp = await algorand_client.get_suggested_params()
    sp = _suggested_params_from_algod(raw_sp)
    app_addr = logic.get_application_address(app_id)
    deadline_unix = int(deadline_at.timestamp())

    pay_mbr = transaction.PaymentTxn(
        sender=wallet_address,
        sp=sp,
        receiver=app_addr,
        amt=VAULT_MBR_MICROALGO,
    )
    app_call = transaction.ApplicationNoOpTxn(
        sender=wallet_address,
        sp=sp,
        index=app_id,
        app_args=[
            b"create_goal",
            box_key[32:],
            target_microalgo.to_bytes(8, "big"),
            deadline_unix.to_bytes(8, "big"),
        ],
        boxes=[(app_id, box_key)],
    )
    group_id = base64.b64encode(transaction.calculate_group_id([pay_mbr, app_call])).decode("ascii")
    for t in (pay_mbr, app_call):
        t.group = base64.b64decode(group_id)

    intent = TransactionIntent(
        user_id=user.id,
        vault_id=vault.id,
        wallet_address=wallet_address,
        network=settings.ALGORAND_NETWORK,
        app_id=app_id,
        tx_type=TxType.CREATE_VAULT.value,
        amount_microalgo=0,
        mbr_microalgo=VAULT_MBR_MICROALGO,
        fee_microalgo=MIN_TXN_FEE_MICROALGO * 2,
        expected_group_id=group_id,
        unsigned_txns_json={
            "txns_b64": [
                encoding.msgpack_encode(pay_mbr),
                encoding.msgpack_encode(app_call),
            ],
            "box_key_b64": base64.b64encode(box_key).decode("ascii"),
            "vault_code": vault_code,
        },
        status=TxStatus.AWAITING_SIGNATURE.value,
        idempotency_key=idempotency_key,
        expires_at=now + timedelta(minutes=10),
    )
    db.add(intent)
    await db.flush()
    return vault, intent


async def create_deposit_intent(
    db: AsyncSession,
    *,
    user: User,
    vault_id: uuid.UUID,
    amount_microalgo: int,
    idempotency_key: str,
) -> TransactionIntent:
    if amount_microalgo <= 0:
        raise ValidationError("Deposit amount must be positive.")

    existing = (
        await db.execute(select(TransactionIntent).where(TransactionIntent.idempotency_key == idempotency_key))
    ).scalar_one_or_none()
    if existing is not None:
        if (existing.user_id != user.id or existing.vault_id != vault_id
                or existing.tx_type != TxType.DEPOSIT.value or existing.amount_microalgo != amount_microalgo):
            raise ConflictError("Idempotency key already used.")
        return existing

    vault = (
        await db.execute(select(Vault).where(Vault.id == vault_id, Vault.user_id == user.id))
    ).scalar_one_or_none()
    if vault is None:
        raise NotFoundError("Vault not found.")
    if vault.status in {VaultStatus.WITHDRAWN.value, VaultStatus.WITHDRAWAL_PENDING.value}:
        raise ConflictError("Cannot deposit into a withdrawn vault.")

    await _require_verified_wallet(db, user.id, vault.wallet_address)

    acct_info = await algorand_client.get_account_info(vault.wallet_address)
    available = int(acct_info.get("amount", 0)) - int(acct_info.get("min-balance", 100_000))
    needed = amount_microalgo + MIN_TXN_FEE_MICROALGO * 2
    if available < needed:
        raise ValidationError(
            f"Insufficient available wallet balance. Need {needed / MICROALGO_PER_ALGO:.6f} ALGO above minimum balance."
        )

    raw_sp = await algorand_client.get_suggested_params()
    sp = _suggested_params_from_algod(raw_sp)
    app_addr = logic.get_application_address(vault.app_id)
    box_key = bytes.fromhex(vault.box_key_hex)

    pay_txn = transaction.PaymentTxn(
        sender=vault.wallet_address,
        sp=sp,
        receiver=app_addr,
        amt=amount_microalgo,
    )
    call_txn = transaction.ApplicationNoOpTxn(
        sender=vault.wallet_address,
        sp=sp,
        index=vault.app_id,
        app_args=[b"deposit", box_key[32:]],
        boxes=[(vault.app_id, box_key)],
    )
    group_id = base64.b64encode(transaction.calculate_group_id([pay_txn, call_txn])).decode("ascii")
    for t in (pay_txn, call_txn):
        t.group = base64.b64decode(group_id)

    intent = TransactionIntent(
        user_id=user.id,
        vault_id=vault.id,
        wallet_address=vault.wallet_address,
        network=vault.network,
        app_id=vault.app_id,
        tx_type=TxType.DEPOSIT.value,
        amount_microalgo=amount_microalgo,
        mbr_microalgo=0,
        fee_microalgo=MIN_TXN_FEE_MICROALGO * 2,
        expected_group_id=group_id,
        unsigned_txns_json={
            "txns_b64": [encoding.msgpack_encode(pay_txn), encoding.msgpack_encode(call_txn)],
        },
        status=TxStatus.AWAITING_SIGNATURE.value,
        idempotency_key=idempotency_key,
        expires_at=datetime.now(timezone.utc) + timedelta(minutes=10),
    )
    db.add(intent)
    await db.flush()
    return intent


async def create_withdraw_intent(
    db: AsyncSession,
    *,
    user: User,
    vault_id: uuid.UUID,
    idempotency_key: str,
) -> TransactionIntent:
    existing = (
        await db.execute(select(TransactionIntent).where(TransactionIntent.idempotency_key == idempotency_key))
    ).scalar_one_or_none()
    if existing is not None:
        if existing.user_id != user.id or existing.vault_id != vault_id or existing.tx_type != TxType.WITHDRAW.value:
            raise ConflictError("Idempotency key already used.")
        return existing

    vault = (
        await db.execute(select(Vault).where(Vault.id == vault_id, Vault.user_id == user.id))
    ).scalar_one_or_none()
    if vault is None:
        raise NotFoundError("Vault not found.")
    if vault.status == VaultStatus.WITHDRAWN.value:
        raise ConflictError("Vault funds have already been withdrawn.")
    if vault.deposited_microalgo <= 0:
        raise ValidationError("Vault has zero deposited principal.")

    now = datetime.now(timezone.utc)
    eligible = (vault.deposited_microalgo >= vault.target_microalgo) or (now >= vault.deadline_at)
    if not eligible:
        raise ConflictError("Withdrawal conditions not met: neither target amount nor deadline has been reached.")

    await _require_verified_wallet(db, user.id, vault.wallet_address)
    raw_sp = await algorand_client.get_suggested_params()
    sp = _suggested_params_from_algod(raw_sp)
    sp.fee = MIN_TXN_FEE_MICROALGO * 2
    sp.flat_fee = True
    box_key = bytes.fromhex(vault.box_key_hex)

    call_txn = transaction.ApplicationNoOpTxn(
        sender=vault.wallet_address,
        sp=sp,
        index=vault.app_id,
        app_args=[b"withdraw", box_key[32:]],
        boxes=[(vault.app_id, box_key)],
    )

    intent = TransactionIntent(
        user_id=user.id,
        vault_id=vault.id,
        wallet_address=vault.wallet_address,
        network=vault.network,
        app_id=vault.app_id,
        tx_type=TxType.WITHDRAW.value,
        amount_microalgo=vault.deposited_microalgo,
        mbr_microalgo=vault.mbr_reserved_microalgo,
        fee_microalgo=MIN_TXN_FEE_MICROALGO * 2,
        expected_group_id=None,
        unsigned_txns_json={"txns_b64": [encoding.msgpack_encode(call_txn)]},
        status=TxStatus.AWAITING_SIGNATURE.value,
        idempotency_key=idempotency_key,
        expires_at=now + timedelta(minutes=10),
    )
    db.add(intent)
    await db.flush()
    return intent


def validate_intent_tx_id(intent: TransactionIntent, tx_id: str) -> None:
    """A transaction ID commits to the exact unsigned bytes including its atomic group."""
    try:
        expected = {encoding.msgpack_decode(raw).get_txid()
                    for raw in (intent.unsigned_txns_json or {}).get("txns_b64", [])}
    except Exception as exc:
        raise ValidationError("Invalid stored transaction intent.") from exc
    if not expected or tx_id not in expected:
        raise ValidationError("Transaction ID does not match the authorized intent.")


def verify_indexer_confirmation(intent: TransactionIntent, tx_id: str, chain_tx: dict) -> int:
    validate_intent_tx_id(intent, tx_id)
    confirmed_round = int(chain_tx.get("confirmed-round") or 0)
    if (confirmed_round <= 0 or chain_tx.get("id") != tx_id
            or chain_tx.get("sender") != intent.wallet_address
            or (intent.expected_group_id and chain_tx.get("group") != intent.expected_group_id)):
        raise ValidationError("Blockchain confirmation does not match the authorized intent.")
    return confirmed_round


async def confirm_submitted_transaction(
    db: AsyncSession,
    *,
    user: User,
    intent_id: uuid.UUID,
    tx_id: str,
    ip_addr: Optional[str] = None,
) -> FinancialTransaction:
    """Independently verify blockchain transaction before applying financial projection."""
    intent = (
        await db.execute(
            select(TransactionIntent)
            .where(TransactionIntent.id == intent_id, TransactionIntent.user_id == user.id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if intent is None:
        raise NotFoundError("Transaction intent not found.")
    validate_intent_tx_id(intent, tx_id)

    existing_tx = (
        await db.execute(
            select(FinancialTransaction).where(
                FinancialTransaction.tx_id == tx_id,
                FinancialTransaction.network == intent.network,
            )
        )
    ).scalar_one_or_none()
    if existing_tx is not None:
        if existing_tx.intent_id != intent.id or existing_tx.user_id != user.id:
            raise ConflictError("Transaction is already associated with a different intent.")
        if existing_tx.status == TxStatus.CONFIRMED.value:
            return existing_tx
    # Only one projection per atomic group/intent, regardless of which member ID is submitted.
    prior_tx = (await db.execute(select(FinancialTransaction).where(
        FinancialTransaction.intent_id == intent.id,
        FinancialTransaction.status == TxStatus.CONFIRMED.value,
    ).limit(1))).scalar_one_or_none()
    if prior_tx is not None:
        return prior_tx

    chain_tx = await algorand_client.get_indexer_transaction(tx_id)
    pending_tx = None if chain_tx else await algorand_client.get_pending_transaction(tx_id)

    quote = await price_service.get_algo_inr_quote(db)
    inr_quote = Decimal(quote["price_inr"]) if quote.get("price_inr") else None

    if existing_tx is None:
        fin_tx = FinancialTransaction(
            intent_id=intent.id,
            user_id=user.id,
            vault_id=intent.vault_id,
            tx_id=tx_id,
            group_id=intent.expected_group_id,
            network=intent.network,
            app_id=intent.app_id,
            wallet_address=intent.wallet_address,
            tx_type=intent.tx_type,
            amount_microalgo=intent.amount_microalgo,
            fee_microalgo=intent.fee_microalgo,
            inr_quote_at_tx=inr_quote,
            idempotency_key=f"tx:{intent.id}:{tx_id}",
            status=TxStatus.PENDING.value,
        )
        db.add(fin_tx)
        await db.flush()
    else:
        fin_tx = existing_tx

    confirmed_round = None
    if chain_tx and chain_tx.get("confirmed-round", 0) > 0:
        confirmed_round = verify_indexer_confirmation(intent, tx_id, chain_tx)
    elif pending_tx and pending_tx.get("confirmed-round", 0) > 0:
        # The configured Algod returned a confirmed response for an exact expected ID.
        confirmed_round = int(pending_tx["confirmed-round"])
    else:
        intent.status = TxStatus.PENDING.value
        await db.flush()
        await event_bus.publish(
            db,
            user_id=user.id,
            event_type="transaction.pending",
            payload={"tx_id": tx_id, "vault_id": str(intent.vault_id), "tx_type": intent.tx_type},
        )
        return fin_tx

    await apply_confirmed_transaction(db, fin_tx=fin_tx, intent=intent, confirmed_round=int(confirmed_round), ip_addr=ip_addr)
    return fin_tx


async def apply_confirmed_transaction(
    db: AsyncSession,
    *,
    fin_tx: FinancialTransaction,
    intent: Optional[TransactionIntent],
    confirmed_round: int,
    ip_addr: Optional[str] = None,
) -> None:
    """Idempotent state projection once blockchain confirmation is independently verified."""
    if fin_tx.status == TxStatus.CONFIRMED.value:
        return
    now = datetime.now(timezone.utc)
    fin_tx.status = TxStatus.CONFIRMED.value
    fin_tx.confirmed_round = confirmed_round
    fin_tx.verified_at = now
    if intent is not None:
        intent.status = TxStatus.CONFIRMED.value

    vault = (
        await db.execute(select(Vault).where(Vault.id == fin_tx.vault_id).with_for_update())
    ).scalar_one_or_none()
    if vault is None:
        return

    user = (await db.execute(select(User).where(User.id == vault.user_id))).scalar_one_or_none()
    email_plain = decrypt_field(user.email_encrypted, aad=str(user.id)) if user else None

    if fin_tx.tx_type == TxType.CREATE_VAULT.value:
        vault.status = VaultStatus.ACTIVE.value
        vault.onchain_verified_at = now
        if user and email_plain:
            await enqueue_email(
                db,
                user_id=user.id,
                recipient_email=email_plain,
                template_name="vault_created",
                subject=f"Vault Created: {vault.name}",
                priority=EmailPriority.FINANCIAL,
                context={
                    "username": user.username,
                    "vault_name": vault.name,
                    "tx_id": fin_tx.tx_id,
                    "target_algo": f"{vault.target_microalgo / MICROALGO_PER_ALGO:.6f}",
                },
            )
    elif fin_tx.tx_type == TxType.DEPOSIT.value:
        vault.deposited_microalgo += fin_tx.amount_microalgo
        vault.onchain_verified_at = now
        if vault.deposited_microalgo >= vault.target_microalgo:
            vault.status = VaultStatus.TARGET_REACHED.value
        else:
            vault.status = VaultStatus.ACTIVE.value
        await record_verified_deposit_ledger(db, tx=fin_tx, vault_id=vault.id, user_id=vault.user_id)
        if user and email_plain:
            await enqueue_email(
                db,
                user_id=user.id,
                recipient_email=email_plain,
                template_name="deposit_confirmed",
                subject=f"Deposit Confirmed: {vault.name}",
                priority=EmailPriority.FINANCIAL,
                context={
                    "username": user.username,
                    "vault_name": vault.name,
                    "amount_algo": f"{fin_tx.amount_microalgo / MICROALGO_PER_ALGO:.6f}",
                    "confirmed_round": confirmed_round,
                    "tx_id": fin_tx.tx_id,
                },
            )
            if vault.status == VaultStatus.TARGET_REACHED.value:
                await enqueue_email(
                    db,
                    user_id=user.id,
                    recipient_email=email_plain,
                    template_name="goal_completed",
                    subject=f"Goal Reached: {vault.name}",
                    priority=EmailPriority.GENERAL,
                    context={"username": user.username, "vault_name": vault.name},
                    dedup_key=f"goal_completed:{vault.id}",
                )
    elif fin_tx.tx_type == TxType.WITHDRAW.value:
        await record_verified_withdrawal_ledger(db, tx=fin_tx, vault_id=vault.id, user_id=vault.user_id)
        vault.deposited_microalgo = 0
        vault.status = VaultStatus.WITHDRAWN.value
        vault.withdrawn_at = now
        if user and email_plain:
            await enqueue_email(
                db,
                user_id=user.id,
                recipient_email=email_plain,
                template_name="withdrawal_confirmed",
                subject=f"Withdrawal Confirmed: {vault.name}",
                priority=EmailPriority.FINANCIAL,
                context={
                    "username": user.username,
                    "vault_name": vault.name,
                    "amount_algo": f"{fin_tx.amount_microalgo / MICROALGO_PER_ALGO:.6f}",
                    "confirmed_round": confirmed_round,
                    "tx_id": fin_tx.tx_id,
                },
            )
            if vault.status == VaultStatus.TARGET_REACHED.value:
                await enqueue_email(
                    db,
                    user_id=user.id,
                    recipient_email=email_plain,
                    template_name="goal_completed",
                    subject=f"Goal Reached: {vault.name}",
                    priority=EmailPriority.GENERAL,
                    context={"username": user.username, "vault_name": vault.name},
                    dedup_key=f"goal_completed:{vault.id}",
                )

    db.add(
        VaultEvent(
            vault_id=vault.id,
            event_type=f"{fin_tx.tx_type}.confirmed",
            tx_id=fin_tx.tx_id,
            amount_microalgo=fin_tx.amount_microalgo,
            confirmed_round=confirmed_round,
        )
    )
    await db.flush()

    if vault.user_id:
        await create_notification(
            db,
            user_id=vault.user_id,
            category="financial",
            title=f"{fin_tx.tx_type.replace('_', ' ').title()} confirmed",
            body=f"Vault {vault.name} updated on round {confirmed_round}.",
            severity="success",
        )
        await event_bus.publish(
            db,
            user_id=vault.user_id,
            event_type="transaction.confirmed",
            payload={
                "tx_id": fin_tx.tx_id,
                "vault_id": str(vault.id),
                "tx_type": fin_tx.tx_type,
                "status": vault.status,
                "deposited_microalgo": vault.deposited_microalgo,
                "confirmed_round": confirmed_round,
            },
        )
    await record_audit_log(
        db,
        actor_user_id=vault.user_id,
        action=f"blockchain.{fin_tx.tx_type}_confirmed",
        resource_type="financial_transaction",
        resource_id=str(fin_tx.id),
        ip_addr=ip_addr,
        details={"tx_id": fin_tx.tx_id, "round": confirmed_round, "amount_microalgo": fin_tx.amount_microalgo},
    )
