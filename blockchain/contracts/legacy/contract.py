from pyteal import *

def approval_program():
    box_name = ScratchVar(TealType.bytes)
    deposited = ScratchVar(TealType.uint64)
    target = ScratchVar(TealType.uint64)
    deadline = ScratchVar(TealType.uint64)

    handle_create_goal = Seq(
        Assert(Txn.application_args.length() == Int(4)),
        box_name.store(Concat(Txn.sender(), Txn.application_args[1])),
        (box_len := BoxLen(box_name.load())),
        Assert(Not(box_len.hasValue())),
        Assert(BoxCreate(box_name.load(), Int(24))),
        BoxReplace(box_name.load(), Int(0), Txn.application_args[2]),
        BoxReplace(box_name.load(), Int(8), Txn.application_args[3]),
        BoxReplace(box_name.load(), Int(16), Itob(Int(0))),
        Approve()
    )

    handle_deposit = Seq(
        Assert(Txn.application_args.length() == Int(2)),
        box_name.store(Concat(Txn.sender(), Txn.application_args[1])),
        (box_len := BoxLen(box_name.load())),
        Assert(box_len.hasValue()),
        Assert(Gtxn[Txn.group_index() - Int(1)].type_enum() == TxnType.Payment),
        Assert(Gtxn[Txn.group_index() - Int(1)].receiver() == Global.current_application_address()),
        Assert(Gtxn[Txn.group_index() - Int(1)].sender() == Txn.sender()),
        deposited.store(Btoi(BoxExtract(box_name.load(), Int(16), Int(8)))),
        BoxReplace(box_name.load(), Int(16), Itob(deposited.load() + Gtxn[Txn.group_index() - Int(1)].amount())),
        Approve()
    )

    handle_withdraw = Seq(
        Assert(Txn.application_args.length() == Int(2)),
        box_name.store(Concat(Txn.sender(), Txn.application_args[1])),
        (box_len := BoxLen(box_name.load())),
        Assert(box_len.hasValue()),
        target.store(Btoi(BoxExtract(box_name.load(), Int(0), Int(8)))),
        deadline.store(Btoi(BoxExtract(box_name.load(), Int(8), Int(8)))),
        deposited.store(Btoi(BoxExtract(box_name.load(), Int(16), Int(8)))),
        Assert(Or(
            deposited.load() >= target.load(),
            Global.latest_timestamp() >= deadline.load()
        )),
        InnerTxnBuilder.Begin(),
        InnerTxnBuilder.SetFields({
            TxnField.type_enum: TxnType.Payment,
            TxnField.receiver: Txn.sender(),
            TxnField.amount: deposited.load(),
            TxnField.fee: Int(1000)
        }),
        InnerTxnBuilder.Submit(),
        Assert(BoxDelete(box_name.load())),
        Approve()
    )

    program = Cond(
        [Txn.application_id() == Int(0), Approve()],
        [Txn.on_completion() == OnComplete.DeleteApplication, Return(Txn.sender() == Global.creator_address())],
        [Txn.on_completion() == OnComplete.UpdateApplication, Return(Txn.sender() == Global.creator_address())],
        [Txn.on_completion() == OnComplete.ClearState, Approve()],
        [Txn.on_completion() == OnComplete.NoOp, 
            Cond(
                [Txn.application_args[0] == Bytes("create_goal"), handle_create_goal],
                [Txn.application_args[0] == Bytes("deposit"), handle_deposit],
                [Txn.application_args[0] == Bytes("withdraw"), handle_withdraw]
            )
        ]
    )
    return compileTeal(program, mode=Mode.Application, version=8)

def clear_state_program():
    return compileTeal(Approve(), mode=Mode.Application, version=8)

if __name__ == "__main__":
    with open("approval.teal", "w") as f:
        f.write(approval_program())
    with open("clear.teal", "w") as f:
        f.write(clear_state_program())
