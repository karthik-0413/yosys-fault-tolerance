"""Test addition and inject single-bit faults into the mapped sum register."""

# The test first checks every possible pair of inputs adds correctly,
# and then, unless it's the RTL setup, for each lane, every possible sum, and
# every flip-flop, it loads that sum, flips that one bit, and checks the output is
# wrong in baseline but still correct with TMR.

import argparse
import os
from pathlib import Path

import cocotb
from cocotb.handle import Deposit, HierarchyObject
from cocotb.triggers import Timer

from ..support.simulation import run_simulation


@cocotb.test()
async def adds_and_checks_faults(dut):
    setup = os.environ["ADDER_TEST_SETUP"]
    width = len(dut.sum)
    operand_count = 1 << len(dut.a)
    max_operand = operand_count - 1
    dut.clk.value = 0

    async def tick():
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    if hasattr(dut, "reset"):
        dut.reset.value = 1
        dut.enable.value = 0
        await tick()
        assert int(dut.sum.value) == 0
        dut.reset.value = 0

    async def load_sum(a, b):
        dut.enable.value = 1
        dut.a.value = a
        dut.b.value = b
        await tick()
        assert int(dut.sum.value) == a + b, f"Wrong sum for {a} + {b}"

    for a in range(operand_count):
        for b in range(operand_count):
            await load_sum(a, b)
    dut._log.info("Checked all %d input pairs", operand_count ** 2)

    if setup == "rtl":
        return

    protected = setup != "baseline"
    lanes = (dut.lane_a, dut.lane_b, dut.lane_c) if protected else (dut,)
    wrong_outputs = 0
    trials = 0
    bit_masks = {1 << bit for bit in range(width)}
    for lane in lanes:
        flops = [
            cell for cell in lane
            if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"
        ]
        assert len(flops) == width, f"{lane._name}: expected {width} sum flip-flops"

        # Biggest sum is 15 + 15 = 30, so go from 0 to 31
        for value in range(2 * max_operand + 1):
            flipped_bits = set()
            # Do injection for each flop (5)
            for flop in flops:
                a = min(value, max_operand)
                await load_sum(a, value - a)
                assert all(int(replica.sum.value) == value for replica in lanes)

                # Hold the sum so normal clocking does not overwrite the injected bit.
                dut.enable.value = 0
                flop.Q.value = Deposit(1 - int(flop.Q.value))
                await tick()
                corrupted = int(lane.sum.value)
                flipped = corrupted ^ value
                trial = f"{lane._name}/{flop._name}, sum={value}"
                assert flipped in bit_masks, f"{trial}: expected exactly one flipped bit"
                flipped_bits.add(flipped)

                actual = int(dut.sum.value)
                expected = value if protected else corrupted
                assert actual == expected, f"{trial}: expected output {expected}, got {actual}"
                assert all(
                    int(replica.sum.value) == value
                    for replica in lanes if replica is not lane
                ), f"{trial}: another copy was affected"
                wrong_outputs += int(actual != value)
                trials += 1
            assert flipped_bits == bit_masks, f"{lane._name}: some bits were not tested"

    await load_sum(max_operand, max_operand)
    assert all(int(replica.sum.value) == 2 * max_operand for replica in lanes)
    dut._log.info("Wrong outputs after injection: %d/%d", wrong_outputs, trials)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("setup", choices=("rtl", "baseline", "before_synth", "after_coarse", "after_fine"))
    args = parser.parse_args()

    example = Path(__file__).resolve().parents[1]
    output = example.parents[1] / "build/yosys_adder" / args.setup
    os.environ["ADDER_TEST_SETUP"] = args.setup
    if args.setup == "rtl":
        source = example / "rtl/adder.sv"
        library = None
    else:
        source = output / "adder_netlist.v"
        library = example.parents[1] / "inputs/cells/cmos_cells.v"
    run_simulation(source, output / "sim", __spec__.name, library, hdl_toplevel="adder")
