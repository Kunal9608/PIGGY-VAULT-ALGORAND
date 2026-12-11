"""Explicitly authorized deployment script for PIGGY VAULT V2 smart contract."""
from __future__ import annotations

import base64
import getpass
import sys
from pathlib import Path

from algosdk import account, mnemonic, transaction
from algosdk.v2client import algod

ROOT_DIR = Path(__file__).resolve().parents[2]
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

from backend.app.core.config import settings


def deploy_v2_contract(creator_mnemonic: str, *, confirm_mainnet: bool = False) -> int:
    if settings.ALGORAND_NETWORK.lower() == "mainnet" and not confirm_mainnet:
        raise RuntimeError("Mainnet deployment requires explicit --confirm-mainnet authorization.")

    artifacts = ROOT_DIR / "blockchain" / "artifacts"
    approval_src = (artifacts / "piggy_vault_v2_approval.teal").read_text(encoding="utf-8")
    clear_src = (artifacts / "piggy_vault_v2_clear.teal").read_text(encoding="utf-8")

    client = algod.AlgodClient(settings.ALGORAND_ALGOD_TOKEN, settings.ALGORAND_ALGOD_URL)
    private_key = mnemonic.to_private_key(creator_mnemonic.strip())
    sender = account.address_from_private_key(private_key)

    approval_prog = base64.b64decode(client.compile(approval_src)["result"])
    clear_prog = base64.b64decode(client.compile(clear_src)["result"])

    sp = client.suggested_params()
    txn = transaction.ApplicationCreateTxn(
        sender=sender,
        sp=sp,
        on_complete=transaction.OnComplete.NoOpOC,
        approval_program=approval_prog,
        clear_program=clear_prog,
        global_schema=transaction.StateSchema(0, 0),
        local_schema=transaction.StateSchema(0, 0),
    )
    signed = txn.sign(private_key)
    tx_id = client.send_transaction(signed)
    result = transaction.wait_for_confirmation(client, tx_id, 6)
    return int(result["application-index"])


if __name__ == "__main__":
    import argparse

    parser = argparse.ArgumentParser(description="Deploy PIGGY VAULT V2 Smart Contract")
    parser.add_argument("--confirm-mainnet", action="store_true")
    args = parser.parse_args()

    print(f"Network: {settings.ALGORAND_NETWORK} ({settings.ALGORAND_ALGOD_URL})")
    phrase = getpass.getpass("Enter deployer mnemonic (not logged or stored): ")
    app_id = deploy_v2_contract(phrase, confirm_mainnet=args.confirm_mainnet)
    print(f"Deployed V2 App ID: {app_id}")
    print(f"Set ALGORAND_V2_APP_ID={app_id} in your root .env")
