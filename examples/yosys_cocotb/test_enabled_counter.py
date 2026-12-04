import argparse
from pathlib import Path

import cocotb
from cocotb.triggers import Timer
from cocotb_tools.runner import get_results, get_runner


@cocotb.test()
async def counts_holds_wraps_and_resets(dut):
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


def run_simulation(source, build_dir, test_module, cell_library=None, *, hdl_toplevel="enabled_counter"):
    sources = [source]
    if cell_library:
        sources.append(cell_library)

    runner = get_runner("icarus")
    runner.build(
        sources=sources,
        hdl_toplevel=hdl_toplevel,
        build_dir=build_dir,
        timescale=("1ns", "1ps"),
        always=True,
    )
    result = runner.test(
        hdl_toplevel=hdl_toplevel,
        test_module=test_module,
    )
    tests, failures = get_results(result)
    if tests != 1 or failures:
        raise SystemExit(f"Expected one passing cocotb test, got {tests} tests and {failures} failures")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description="Run the same cocotb test on RTL or a netlist.")
    parser.add_argument("source", type=Path)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--cell-library", type=Path)
    args = parser.parse_args()

    run_simulation(args.source, args.build_dir, "test_enabled_counter", args.cell_library)
