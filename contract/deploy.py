import os
import base64
from algosdk import account, mnemonic
from algosdk.v2client import algod
from algosdk import transaction

# ALGORAND TESTNET
ALGOD_ADDRESS = "https://testnet-api.algonode.cloud"
ALGOD_TOKEN = ""

def deploy_app(creator_mnemonic):
    client = algod.AlgodClient(ALGOD_TOKEN, ALGOD_ADDRESS)
    private_key = mnemonic.to_private_key(creator_mnemonic)
    sender = account.address_from_private_key(private_key)
    with open("approval.teal", "r") as f:
        approval_source = f.read()
    with open("clear.teal", "r") as f:
        clear_source = f.read()
    approval_compiled = client.compile(approval_source)
    clear_compiled = client.compile(clear_source)
    approval_program = base64.b64decode(approval_compiled['result'])
    clear_program = base64.b64decode(clear_compiled['result'])
    params = client.suggested_params()
    txn = transaction.ApplicationCreateTxn(
        sender=sender, sp=params, on_complete=transaction.OnComplete.NoOpOC,
        approval_program=approval_program, clear_program=clear_program,
        global_schema=transaction.StateSchema(0, 0), local_schema=transaction.StateSchema(0, 0)
    )
    signed_txn = txn.sign(private_key)
    tx_id = client.send_transaction(signed_txn)
    result = transaction.wait_for_confirmation(client, tx_id, 4)
    app_id = result['application-index']
    return app_id

if __name__ == "__main__":
    print("--- Savings Vault Deployer ---")
    m = input("Enter Testnet Mnemonic: ")
    if m:
        try:
            aid = deploy_app(m)
            print(f"Deployed App ID: {aid}")
            print(f"Update app.js with: const APP_ID = {aid};")
        except Exception as e: print(f"Error: {e}")
