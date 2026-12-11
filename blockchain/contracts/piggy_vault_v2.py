"""PIGGY VAULT V2.0 — Hardened Non-Custodial PyTeal Smart Contract (TEAL v8).

Box Layout (32 bytes per vault, fixed 48-byte key = Txn.sender()[32] || vault_id_16[16]):
  [0..8)   target_microalgo (uint64)
  [8..16)  deadline_unix    (uint64)
  [16..24) deposited        (uint64)
  [24..32) mbr_reserved     (uint64)

Security Invariants:
- Immutable contract: UpdateApplication & DeleteApplication unconditionally rejected.
- No admin/creator backdoor or emergency drain.
- RekeyTo and CloseRemainderTo rejected across all outer and grouped transactions.
- Caller-funded pooled inner transaction fee (TxnField.fee = 0, outer fee >= 2000).
- Explicit box MBR reserve funded on create_goal (35,000 microALGO) and refunded on BoxDelete.
- Overflow-safe deposit arithmetic.
"""
from __future__ import annotations

from pathlib import Path

from pyteal import (
    Approve,
    Assert,
    BoxCreate,
    BoxDelete,
    BoxExtract,
    BoxLen,
    BoxReplace,
    Btoi,
    Bytes,
    Concat,
    Cond,
    Global,
    Gtxn,
    InnerTxnBuilder,
    Int,
    Itob,
    Len,
    Mode,
    Not,
    OnComplete,
    Or,
    Reject,
    ScratchVar,
    Seq,
    TealType,
    Txn,
    TxnField,
    TxnType,
    compileTeal,
)

VAULT_MBR_MICROALGO = 35_000
VAULT_BOX_SIZE = 32
VAULT_ID_BYTES = 16
MAX_UINT64 = (1 << 64) - 1


def approval_program() -> str:
    box_key = ScratchVar(TealType.bytes)
    target = ScratchVar(TealType.uint64)
    deadline = ScratchVar(TealType.uint64)
    deposited = ScratchVar(TealType.uint64)
    mbr_reserved = ScratchVar(TealType.uint64)
    pay_amt = ScratchVar(TealType.uint64)
    payout_amt = ScratchVar(TealType.uint64)

    safe_outer_fields = Seq(
        Assert(Txn.rekey_to() == Global.zero_address()),
        Assert(Txn.close_remainder_to() == Global.zero_address()),
    )

    handle_create_goal = Seq(
        safe_outer_fields,
        Assert(Global.group_size() == Int(2)),
        Assert(Txn.group_index() == Int(1)),
        Assert(Txn.application_args.length() == Int(4)),
        Assert(Len(Txn.application_args[1]) == Int(VAULT_ID_BYTES)),
        # Validate grouped MBR reserve payment at Gtxn[0]
        Assert(Gtxn[0].type_enum() == TxnType.Payment),
        Assert(Gtxn[0].sender() == Txn.sender()),
        Assert(Gtxn[0].receiver() == Global.current_application_address()),
        Assert(Gtxn[0].amount() == Int(VAULT_MBR_MICROALGO)),
        Assert(Gtxn[0].rekey_to() == Global.zero_address()),
        Assert(Gtxn[0].close_remainder_to() == Global.zero_address()),
        # Validate goal parameters
        target.store(Btoi(Txn.application_args[2])),
        deadline.store(Btoi(Txn.application_args[3])),
        Assert(target.load() > Int(0)),
        Assert(deadline.load() > Global.latest_timestamp()),
        # Fixed-length isolated box key
        box_key.store(Concat(Txn.sender(), Txn.application_args[1])),
        (existing_len := BoxLen(box_key.load())),
        Assert(Not(existing_len.hasValue())),
        Assert(BoxCreate(box_key.load(), Int(VAULT_BOX_SIZE))),
        BoxReplace(box_key.load(), Int(0), Itob(target.load())),
        BoxReplace(box_key.load(), Int(8), Itob(deadline.load())),
        BoxReplace(box_key.load(), Int(16), Itob(Int(0))),
        BoxReplace(box_key.load(), Int(24), Itob(Int(VAULT_MBR_MICROALGO))),
        Approve(),
    )

    handle_deposit = Seq(
        safe_outer_fields,
        Assert(Global.group_size() == Int(2)),
        Assert(Txn.group_index() == Int(1)),
        Assert(Txn.application_args.length() == Int(2)),
        Assert(Len(Txn.application_args[1]) == Int(VAULT_ID_BYTES)),
        # Validate grouped deposit payment at Gtxn[0]
        Assert(Gtxn[0].type_enum() == TxnType.Payment),
        Assert(Gtxn[0].sender() == Txn.sender()),
        Assert(Gtxn[0].receiver() == Global.current_application_address()),
        Assert(Gtxn[0].rekey_to() == Global.zero_address()),
        Assert(Gtxn[0].close_remainder_to() == Global.zero_address()),
        pay_amt.store(Gtxn[0].amount()),
        Assert(pay_amt.load() > Int(0)),
        # Load isolated box
        box_key.store(Concat(Txn.sender(), Txn.application_args[1])),
        (existing_len := BoxLen(box_key.load())),
        Assert(existing_len.hasValue()),
        Assert(existing_len.value() == Int(VAULT_BOX_SIZE)),
        deposited.store(Btoi(BoxExtract(box_key.load(), Int(16), Int(8)))),
        # Overflow guard
        Assert(deposited.load() <= Int(MAX_UINT64) - pay_amt.load()),
        BoxReplace(box_key.load(), Int(16), Itob(deposited.load() + pay_amt.load())),
        Approve(),
    )

    handle_withdraw = Seq(
        safe_outer_fields,
        Assert(Global.group_size() == Int(1)),
        Assert(Txn.application_args.length() == Int(2)),
        Assert(Len(Txn.application_args[1]) == Int(VAULT_ID_BYTES)),
        # Caller covers pooled inner transaction fee (min 2000 microALGO)
        Assert(Txn.fee() >= Global.min_txn_fee() * Int(2)),
        box_key.store(Concat(Txn.sender(), Txn.application_args[1])),
        (existing_len := BoxLen(box_key.load())),
        Assert(existing_len.hasValue()),
        Assert(existing_len.value() == Int(VAULT_BOX_SIZE)),
        target.store(Btoi(BoxExtract(box_key.load(), Int(0), Int(8)))),
        deadline.store(Btoi(BoxExtract(box_key.load(), Int(8), Int(8)))),
        deposited.store(Btoi(BoxExtract(box_key.load(), Int(16), Int(8)))),
        mbr_reserved.store(Btoi(BoxExtract(box_key.load(), Int(24), Int(8)))),
        # Enforce non-custodial unlock invariant
        Assert(
            Or(
                deposited.load() >= target.load(),
                Global.latest_timestamp() >= deadline.load(),
            )
        ),
        Assert(deposited.load() <= Int(MAX_UINT64) - mbr_reserved.load()),
        payout_amt.store(deposited.load() + mbr_reserved.load()),
        Assert(payout_amt.load() > Int(0)),
        # Delete box BEFORE/WITH payout so duplicate withdrawal is impossible
        Assert(BoxDelete(box_key.load())),
        InnerTxnBuilder.Begin(),
        InnerTxnBuilder.SetFields(
            {
                TxnField.type_enum: TxnType.Payment,
                TxnField.receiver: Txn.sender(),
                TxnField.amount: payout_amt.load(),
                TxnField.fee: Int(0),
            }
        ),
        InnerTxnBuilder.Submit(),
        Approve(),
    )

    program = Cond(
        [Txn.application_id() == Int(0), Seq(safe_outer_fields, Approve())],
        [Txn.on_completion() == OnComplete.DeleteApplication, Reject()],
        [Txn.on_completion() == OnComplete.UpdateApplication, Reject()],
        [Txn.on_completion() == OnComplete.OptIn, Reject()],
        [Txn.on_completion() == OnComplete.CloseOut, Reject()],
        [Txn.on_completion() == OnComplete.ClearState, Reject()],
        [
            Txn.on_completion() == OnComplete.NoOp,
            Cond(
                [Txn.application_args[0] == Bytes("create_goal"), handle_create_goal],
                [Txn.application_args[0] == Bytes("deposit"), handle_deposit],
                [Txn.application_args[0] == Bytes("withdraw"), handle_withdraw],
            ),
        ],
    )
    return compileTeal(program, mode=Mode.Application, version=8)


def clear_state_program() -> str:
    return compileTeal(Approve(), mode=Mode.Application, version=8)


if __name__ == "__main__":
    artifacts_dir = Path(__file__).resolve().parents[1] / "artifacts"
    artifacts_dir.mkdir(parents=True, exist_ok=True)
    (artifacts_dir / "piggy_vault_v2_approval.teal").write_text(approval_program(), encoding="utf-8")
    (artifacts_dir / "piggy_vault_v2_clear.teal").write_text(clear_state_program(), encoding="utf-8")
    print("Compiled PIGGY VAULT V2 TEAL artifacts into", artifacts_dir)
