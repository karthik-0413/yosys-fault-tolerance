"""Strike every flip-flop at every sum and record how wrong the output gets.

Measures only; it does not pass or fail on faults. Results go to $SWEEP_OUT.
"""

import json
import os

import cocotb
from cocotb.handle import Deposit, HierarchyObject
from cocotb.triggers import Timer


@cocotb.test()
async def sweep_strikes(dut):
    max_operand = (1 << len(dut.a)) - 1
    dut.clk.value = 0
    if hasattr(dut, "reset"):
        dut.reset.value = 0

    async def tick():
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    async def load_sum(a, b):
        dut.enable.value = 1
        dut.a.value = a
        dut.b.value = b
        await tick()

    flops = [c for c in dut if isinstance(c, HierarchyObject) and c._def_name == "DFF"]
    strikes = wrong = total_error = 0

    for value in range(2 * max_operand + 1):          # every sum 0..30
        for flop in flops:                            # every flip-flop, copies included
            a = min(value, max_operand)
            await load_sum(a, value - a)
            assert int(dut.sum.value) == value, "circuit wrong before any strike"

            dut.enable.value = 0                      # hold, so the strike is not overwritten
            flop.Q.value = Deposit(1 - int(flop.Q.value))
            await tick()

            actual = int(dut.sum.value)
            strikes += 1
            if actual != value:
                wrong += 1
                total_error += abs(actual - value)

    dut._log.info("%d flip-flops, %d strikes, %d wrong, average error %.2f",
                  len(flops), strikes, wrong, total_error / strikes)
    with open(os.environ["SWEEP_OUT"], "w") as f:
        json.dump({"flops": len(flops), "strikes": strikes, "wrong": wrong,
                   "total_error": total_error}, f)
