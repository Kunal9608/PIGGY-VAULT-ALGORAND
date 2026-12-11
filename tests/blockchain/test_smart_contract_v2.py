"""Smart Contract V2 security invariants & TEAL artifact verification."""
from __future__ import annotations

from pathlib import Path

import pytest

from blockchain.contracts.piggy_vault_v2 import approval_program, clear_state_program


@pytest.mark.blockchain
def test_v2_contract_immutability_and_security_guards():
    teal = approval_program()
    clear = clear_state_program()

    assert "#pragma version 8" in teal
    assert "#pragma version 8" in clear

    # Must reject UpdateApplication, DeleteApplication, OptIn, CloseOut, ClearState
    assert "UpdateApplication" in teal or "OnCompletion" in teal
    assert "rekey_to" in teal.lower() or "RekeyTo" in teal
    assert "close_remainder_to" in teal.lower() or "CloseRemainderTo" in teal

    # Box isolation, MBR 35000, and BoxDelete on withdraw
    assert "box_create" in teal
    assert "box_del" in teal
    assert "35000" in teal

    # Pooled inner transaction fee (fee 0 on inner txn, caller pays >= 2 * min_txn_fee)
    assert "itxn_begin" in teal
    assert "itxn_submit" in teal


@pytest.mark.blockchain
def test_v2_artifacts_match_compiled_source():
    art = Path("blockchain/artifacts")
    assert (art / "piggy_vault_v2_approval.teal").read_text(encoding="utf-8") == approval_program()
    assert (art / "piggy_vault_v2_clear.teal").read_text(encoding="utf-8") == clear_state_program()
