"""Financial invariants, double-entry ledger, wallet signature, and legacy migration tests."""
from __future__ import annotations

import uuid
from datetime import datetime, timedelta, timezone
from decimal import Decimal

import pytest
from algosdk import account, encoding, transaction, util
from sqlalchemy import select

from backend.app.core.constants import MICROALGO_PER_ALGO, TxStatus, TxType, VaultStatus
from backend.app.core.encryption import encrypt_field
from backend.app.core.exceptions import ValidationError
from backend.app.integrations.algorand.client import algorand_client
from backend.app.models.auth import User
from backend.app.models.financial import FinancialTransaction, LedgerEntry, TransactionIntent
from backend.app.models.wallet_vault import Vault
from backend.app.services.blockchain.tx_engine import (
    apply_confirmed_transaction,
    validate_intent_tx_id,
    verify_indexer_confirmation,
)
from backend.app.services.reconciliation.service import run_reconciliation
from scripts.migrate_legacy_data import map_legacy_goal_row


@pytest.mark.financial
def test_legacy_sqlite_row_maps_to_unverified_exact_microalgo():
    row = {
        "id": 1,
        "wallet_address": "DPQUPYYFAO3652AJVKYMIEJDH6YXH3VF7MGI2DEIOREYUYJNINM7ID62EE",
        "goal_name": "bike",
        "target_inr": 20.0,
        "target_algo": 2.5380710659898478,
        "deadline": 1775347200,
        "deposited_algo": 2.0,
        "status": "active",
    }
    mapped = map_legacy_goal_row(row, 757858796)
    assert mapped["legacy_unverified"] is True
    assert mapped["status"] == VaultStatus.REQUIRES_RECONCILIATION.value
    assert mapped["target_microalgo"] == 2538071
    assert mapped["deposited_microalgo"] == 2000000
    assert isinstance(mapped["target_inr_snapshot"], Decimal)


@pytest.mark.financial
def test_algorand_ed25519_ownership_signature_verification():
    pk, addr = account.generate_account()
    msg = "localhost:8000 wants you to sign in with your Algorand account:\nNonce: test123"
    sig_b64 = util.sign_bytes(msg.encode("utf-8"), pk)
    assert algorand_client.verify_wallet_signature(addr, msg, sig_b64) is True
    assert algorand_client.verify_wallet_signature(addr, msg + "tampered", sig_b64) is False


@pytest.mark.financial
async def test_idempotent_tx_settlement_and_reconciliation_flag(db_session):
    _, addr = account.generate_account()
    uid = uuid.uuid4()
    user = User(
        id=uid,
        username="fin_tester",
        username_normalized="fin_tester",
        email_encrypted=encrypt_field("fin@example.com", aad=str(uid)) or "",
        email_blind_index="0" * 64,
        full_name_encrypted=encrypt_field("Fin Tester", aad=str(uid)) or "",
        status="active",
    )
    db_session.add(user)
    await db_session.flush()

    vault = Vault(
        user_id=uid,
        wallet_address=addr,
        app_id=757858796,
        network="testnet",
        vault_code="V2-FIN001",
        box_key_hex="aa" * 48,
        name="Laptop Goal",
        target_microalgo=5 * MICROALGO_PER_ALGO,
        deposited_microalgo=0,
        mbr_reserved_microalgo=35000,
        deadline_at=datetime.now(timezone.utc) + timedelta(days=30),
        status=VaultStatus.ACTIVE.value,
    )
    db_session.add(vault)
    await db_session.flush()

    tx = FinancialTransaction(
        user_id=uid,
        vault_id=vault.id,
        tx_id="TESTTXID1234567890",
        network="testnet",
        app_id=757858796,
        wallet_address=addr,
        tx_type=TxType.DEPOSIT.value,
        amount_microalgo=2 * MICROALGO_PER_ALGO,
        fee_microalgo=2000,
        idempotency_key="idem-fin-1",
        status=TxStatus.PENDING.value,
    )
    db_session.add(tx)
    await db_session.flush()

    await apply_confirmed_transaction(db_session, fin_tx=tx, intent=None, confirmed_round=1001)
    # Second invocation MUST be idempotent (no double-credit!)
    await apply_confirmed_transaction(db_session, fin_tx=tx, intent=None, confirmed_round=1001)
    await db_session.commit()

    await db_session.refresh(vault)
    assert vault.deposited_microalgo == 2 * MICROALGO_PER_ALGO
    entries = (await db_session.execute(select(LedgerEntry).where(LedgerEntry.transaction_id == tx.id))).scalars().all()
    assert len(entries) == 1
    assert entries[0].amount_microalgo == 2 * MICROALGO_PER_ALGO

    # Reconciliation flags unverified legacy vault
    leg_vault = Vault(
        wallet_address=addr,
        app_id=757858796,
        network="testnet",
        vault_code="LEG-1-TEST",
        box_key_hex="bb" * 48,
        name="Legacy Bike",
        target_microalgo=2_538_071,
        deposited_microalgo=2_000_000,
        deadline_at=datetime.now(timezone.utc) + timedelta(days=10),
        status=VaultStatus.REQUIRES_RECONCILIATION.value,
        is_legacy=True,
        legacy_unverified=True,
    )
    db_session.add(leg_vault)
    await db_session.commit()

    run = await run_reconciliation(db_session, app_id=757858796)
    assert run.findings_count >= 1


@pytest.mark.financial
def test_intent_rejects_unrelated_transaction_id():
    import base64

    _, sender = account.generate_account()
    _, receiver = account.generate_account()
    sp = transaction.SuggestedParams(1000, 1, 100, base64.b64encode(bytes(32)).decode(), flat_fee=True)
    expected = transaction.PaymentTxn(sender, sp, receiver, 1000)
    unrelated = transaction.PaymentTxn(sender, sp, receiver, 2000)
    intent = TransactionIntent(wallet_address=sender, unsigned_txns_json={"txns_b64": [encoding.msgpack_encode(expected)]})
    txid = expected.get_txid()
    validate_intent_tx_id(intent, txid)
    with pytest.raises(ValidationError):
        validate_intent_tx_id(intent, unrelated.get_txid())
    assert verify_indexer_confirmation(intent, txid, {"id": txid, "sender": sender, "confirmed-round": 10}) == 10
    with pytest.raises(ValidationError):
        verify_indexer_confirmation(intent, txid, {"id": txid, "sender": receiver, "confirmed-round": 10})
