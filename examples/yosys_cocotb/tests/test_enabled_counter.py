import argparse
from pathlib import Path

import cocotb
from cocotb.triggers import Timer

from ..support.simulation import run_simulation


@cocotb.test()
async def counts_holds_wraps_and_resets(dut):
    await check_counter(dut)


async def check_counter(dut, error=None):
    dut.clk.value = 0

    async def cycle(reset, enable, expected, previous=None):
        dut.reset.value = reset
        dut.enable.value = enable
        await Timer(5, unit="ns")

        if previous is not None:
            assert int(dut.count.value) == previous, "Count changed before the rising edge"

        dut.clk.value = 1
        await Timer(5, unit="ns")
        actual = int(dut.count.value)
        assert actual == expected, f"reset={reset}, enable={enable}: expected {expected}, got {actual}"
        if error is not None:
            assert int(error.value) == 0, "Fault-free counting raised error"
        dut.clk.value = 0

    await cycle(reset=1, enable=0, expected=0)
    await cycle(reset=0, enable=0, expected=0, previous=0)
    for previous in range(16):
        await cycle(reset=0, enable=1, expected=(previous + 1) % 16, previous=previous)

    await cycle(reset=0, enable=1, expected=1, previous=0)
    await cycle(reset=0, enable=0, expected=1, previous=1)
    await cycle(reset=0, enable=1, expected=2, previous=1)
    await cycle(reset=1, enable=1, expected=0, previous=2)
    await cycle(reset=0, enable=1, expected=1, previous=0)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the same cocotb test on RTL or a netlist.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--cell-library", type=Path, action="append", default=[])
    parser.add_argument("--test-module", default=__spec__.name)
    parser.add_argument("--top", default="enabled_counter")
    args = parser.parse_args()

    run_simulation(args.source, args.build_dir, args.test_module, hdl_toplevel=args.top, simulation_models=args.cell_library)
