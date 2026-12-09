"""Inject single-bit upsets into the RTL counter's stored count."""

from itertools import product
from pathlib import Path

import cocotb
from cocotb.handle import Deposit
from cocotb.triggers import Timer

from ..support.simulation import run_simulation


@cocotb.test()
async def single_bit_upsets(dut):
    width = len(dut.count)  # 4
    states = 1 << width # 16
    observed_faults = 0
    dut.clk.value = 0

    async def tick():
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    # Try every starting count with each bit flipped once.
    for starting_count, bit in product(range(states), range(width)):

        # Reset the counter, then count up to the chosen starting value.
        dut.reset.value = 1
        dut.enable.value = 0
        await tick()

        dut.reset.value = 0
        dut.enable.value = 1
        for _ in range(starting_count):
            await tick()
        assert int(dut.count.value) == starting_count

        # Pause counting and flip the chosen bit.
        dut.enable.value = 0
        corrupted_count = starting_count ^ (1 << bit)
        dut.count.value = Deposit(corrupted_count)
        await tick()
        assert int(dut.count.value) == corrupted_count  # 6

        # Count once and check that the fault changed the answer.
        dut.enable.value = 1
        await tick()
        actual = int(dut.count.value)   # 7
        assert actual == (corrupted_count + 1) % states # 7 == (6 + 1) % 16?
        assert actual != (starting_count + 1) % states # 7 != (5 + 1) % 16?
        observed_faults += 1

        dut.reset.value = 1
        await tick()
        assert int(dut.count.value) == 0, "Reset did not clear the upset"

    dut._log.info("Observed %d/%d single-bit upsets in the next count", observed_faults, states * width)


if __name__ == "__main__":
    example = Path(__file__).resolve().parents[1]
    run_simulation(
        example / "rtl/enabled_counter.sv",
        example.parents[1] / "build/yosys_demo/sfi_sim",
        __spec__.name,
    )
