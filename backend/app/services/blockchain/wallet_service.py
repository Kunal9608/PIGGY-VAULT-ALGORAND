"""Wallet ownership verification (ARC-60/SIWA challenge) and legacy vault claiming."""
from __future__ import annotations

import secrets
import uuid
from datetime import datetime, timedelta, timezone
from urllib.parse import urlparse

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from backend.app.core.config import settings
from backend.app.core.constants import EmailPriority, WalletStatus
from backend.app.core.encryption import decrypt_field
from backend.app.core.exceptions import AuthenticationError, ConflictError, NotFoundError, ValidationError
from backend.app.events.bus import event_bus
from backend.app.integrations.algorand.client import algorand_client
from backend.app.models.auth import User
from backend.app.models.wallet_vault import Vault, WalletAccount, WalletVerificationChallenge
from backend.app.services.auth.service import record_audit_log
from backend.app.services.email.outbox import enqueue_email
from backend.app.services.notifications.service import create_notification


async def create_wallet_challenge(
    db: AsyncSession,
    *,
    user: User,
    wallet_address: str,
    intended_action: str = "link_wallet",
) -> WalletVerificationChallenge:
    if not algorand_client.is_valid_address(wallet_address):
        raise ValidationError("Invalid Algorand wallet address.")

    now = datetime.now(timezone.utc)
    nonce = secrets.token_hex(16)
    domain = urlparse(settings.APP_BASE_URL).netloc or "localhost:8000"
    expires_at = now + timedelta(minutes=5)

    message = (
        f"{domain} wants you to sign in with your Algorand account:\n"
        f"{wallet_address}\n\n"
        f"Action: {intended_action}\n"
        f"Network: {settings.ALGORAND_NETWORK}\n"
        f"User ID: {user.id}\n"
        f"Nonce: {nonce}\n"
        f"Issued At: {now.isoformat()}\n"
        f"Expiration Time: {expires_at.isoformat()}"
    )
    challenge = WalletVerificationChallenge(
        user_id=user.id,
        wallet_address=wallet_address,
        network=settings.ALGORAND_NETWORK,
        domain=domain,
        intended_action=intended_action,
        nonce=nonce,
        challenge_message=message,
        expires_at=expires_at,
    )
    db.add(challenge)
    await db.flush()
    return challenge


async def verify_wallet_ownership(
    db: AsyncSession,
    *,
    user: User,
    challenge_id: str,
    signature_b64: str,
    provider: str = "pera",
    ip_addr: str | None = None,
) -> WalletAccount:
    try:
        cid = uuid.UUID(challenge_id)
    except ValueError as exc:
        raise ValidationError("Invalid wallet challenge ID.") from exc

    ch = (
        await db.execute(
            select(WalletVerificationChallenge)
            .where(WalletVerificationChallenge.id == cid, WalletVerificationChallenge.user_id == user.id)
            .with_for_update()
        )
    ).scalar_one_or_none()
    if ch is None:
        raise NotFoundError("Wallet verification challenge not found.")
    now = datetime.now(timezone.utc)
    if ch.verified_at is not None:
        raise ConflictError("Wallet verification challenge already consumed.")
    if now > ch.expires_at:
        raise AuthenticationError("Wallet verification challenge expired.")

    if not algorand_client.verify_wallet_signature(ch.wallet_address, ch.challenge_message, signature_b64):
        raise AuthenticationError("Wallet ownership signature verification failed.", code="INVALID_WALLET_SIGNATURE")

    ch.verified_at = now

    existing_other = (
        await db.execute(
            select(WalletAccount).where(
                WalletAccount.address == ch.wallet_address,
                WalletAccount.network == ch.network,
                WalletAccount.user_id != user.id,
                WalletAccount.status == WalletStatus.VERIFIED.value,
            )
        )
    ).scalar_one_or_none()
    if existing_other is not None:
        raise ConflictError("This wallet is already verified and linked to another account.")

    wallet = (
        await db.execute(
            select(WalletAccount).where(
                WalletAccount.address == ch.wallet_address,
                WalletAccount.network == ch.network,
            )
        )
    ).scalar_one_or_none()

    balance_microalgo = 0
    try:
        acct_info = await algorand_client.get_account_info(ch.wallet_address)
        balance_microalgo = int(acct_info.get("amount", 0))
    except Exception:
        balance_microalgo = 0

    if wallet is None:
        wallet = WalletAccount(
            user_id=user.id,
            address=ch.wallet_address,
            network=ch.network,
            provider=provider,
            status=WalletStatus.VERIFIED.value,
            is_primary=True,
            verified_at=now,
            last_known_balance_microalgo=balance_microalgo,
            last_synced_at=now,
        )
        db.add(wallet)
    else:
        wallet.user_id = user.id
        wallet.provider = provider
        wallet.status = WalletStatus.VERIFIED.value
        wallet.verified_at = now
        wallet.unlinked_at = None
        wallet.is_primary = True
        wallet.last_known_balance_microalgo = balance_microalgo
        wallet.last_synced_at = now

    # Claim any unclaimed legacy vaults belonging to this verified wallet address
    await db.execute(
        update(Vault)
        .where(Vault.wallet_address == ch.wallet_address, Vault.user_id.is_(None))
        .values(user_id=user.id)
    )
    await db.flush()

    email_plain = decrypt_field(user.email_encrypted, aad=str(user.id)) or ""
    await enqueue_email(
        db,
        user_id=user.id,
        recipient_email=email_plain,
        template_name="wallet_linked",
        subject="Algorand Wallet Verified & Linked",
        priority=EmailPriority.SECURITY,
        context={"username": user.username, "wallet_address": ch.wallet_address, "network": ch.network},
    )
    await create_notification(
        db,
        user_id=user.id,
        category="wallet",
        title="Wallet verified",
        body=f"Wallet {ch.wallet_address[:8]}...{ch.wallet_address[-6:]} is verified on {ch.network}.",
        severity="success",
    )
    await event_bus.publish(
        db,
        user_id=user.id,
        event_type="wallet.linked",
        payload={"wallet_address": ch.wallet_address, "network": ch.network, "balance_microalgo": balance_microalgo},
    )
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="wallet.verified_and_linked",
        resource_type="wallet_account",
        resource_id=str(wallet.id),
        ip_addr=ip_addr,
        details={"address": ch.wallet_address, "network": ch.network},
    )
    return wallet


async def unlink_wallet(
    db: AsyncSession,
    *,
    user: User,
    wallet_id: uuid.UUID,
    ip_addr: str | None = None,
) -> WalletAccount:
    wallet = (
        await db.execute(
            select(WalletAccount).where(WalletAccount.id == wallet_id, WalletAccount.user_id == user.id)
        )
    ).scalar_one_or_none()
    if wallet is None:
        raise NotFoundError("Wallet not found.")
    now = datetime.now(timezone.utc)
    wallet.status = WalletStatus.UNLINKED.value
    wallet.is_primary = False
    wallet.unlinked_at = now
    await db.flush()

    email_plain = decrypt_field(user.email_encrypted, aad=str(user.id)) or ""
    await enqueue_email(
        db,
        user_id=user.id,
        recipient_email=email_plain,
        template_name="wallet_unlinked",
        subject="Algorand Wallet Unlinked",
        priority=EmailPriority.SECURITY,
        context={"username": user.username, "wallet_address": wallet.address},
    )
    await record_audit_log(
        db,
        actor_user_id=user.id,
        action="wallet.unlinked",
        resource_type="wallet_account",
        resource_id=str(wallet.id),
        ip_addr=ip_addr,
        details={"address": wallet.address},
    )
    return wallet
