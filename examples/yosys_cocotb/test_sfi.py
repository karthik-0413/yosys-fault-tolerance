"""Inject single-bit upsets into the RTL counter's stored count."""

from pathlib import Path

import cocotb
from cocotb.handle import Deposit
from cocotb.triggers import Timer

from test_enabled_counter import run_simulation


@cocotb.test()
async def single_bit_upsets(dut):
    width = len(dut.count)
    states = 1 << width
    observed_faults = 0
    dut.clk.value = 0

    async def tick():
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    for starting_count in range(states):
        for bit in range(width):
            dut.reset.value = 1
            dut.enable.value = 0
            await tick()
            assert int(dut.count.value) == 0

            dut.reset.value = 0
            dut.enable.value = 1
            for _ in range(starting_count):
                await tick()
            assert int(dut.count.value) == starting_count

            # The RTL count port is the actual stored variable, so this changes its state.
            dut.enable.value = 0
            corrupted_count = starting_count ^ (1 << bit)
            dut.count.value = Deposit(corrupted_count)
            await tick()
            assert int(dut.count.value) == corrupted_count, f"Bit {bit} upset did not stick"

            dut.enable.value = 1
            await tick()
            actual = int(dut.count.value)
            assert actual == (corrupted_count + 1) % states
            assert actual != (starting_count + 1) % states
            observed_faults += 1

            dut.reset.value = 1
            await tick()
            assert int(dut.count.value) == 0, "Reset did not clear the upset"

    dut._log.info("Observed %d/%d single-bit upsets in the next count", observed_faults, states * width)


if __name__ == "__main__":
    example = Path(__file__).resolve().parent
    run_simulation(
        example / "enabled_counter.sv",
        example.parents[1] / "build/yosys_demo/sfi_sim",
        "test_sfi",
    )
