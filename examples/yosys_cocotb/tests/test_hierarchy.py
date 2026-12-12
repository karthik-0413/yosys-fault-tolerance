"""Verify that only the selected flip-flop in one counter is hardened."""

import argparse
import json
import os
from pathlib import Path

import cocotb
from cocotb.handle import Deposit, HierarchyObject
from cocotb.triggers import Timer

from ..support.simulation import run_simulation


@cocotb.test()
async def selects_one_counter_instance(dut):
    error = getattr(dut, "error", None)
    baseline = os.environ.get("PARITY_BASELINE") == "1"
    flattened = os.environ.get("FLATTENED_COUNTERS") == "1"
    assert (error is None) == baseline
    dut.clk.value = 0

    async def cycle(reset=0, enable_a=0, enable_b=0):
        dut.reset.value = reset
        dut.enable_a.value = enable_a
        dut.enable_b.value = enable_b
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    def counts():
        return int(dut.count_a.value), int(dut.count_b.value)

    await cycle(reset=1)
    assert counts() == (0, 0)
    for a in range(1, 17):
        await cycle(enable_a=1)
        assert counts() == (a % 16, 0)
        if error is not None:
            assert int(error.value) == 0
    for b in range(1, 17):
        await cycle(enable_b=1)
        assert counts() == (0, b % 16)
        if error is not None:
            assert int(error.value) == 0

    if baseline:
        if not flattened:
            assert dut.u_counter_a._def_name == dut.u_counter_b._def_name
        return

    report = json.loads(Path(os.environ["HARDENING_REPORT"]).read_text())
    if flattened:
        assert report["groups"] == [[["u_counter_a._38_"]]] and "instances" not in report
        cells = {cell._name.removeprefix("\\"): cell for cell in dut
                 if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"}
        assert len(cells) == 8

        def stored_bit(instance, cell):
            # Discover the port from the handle so Icarus does not parse the dot as hierarchy.
            return next(port for port in cells[f"{instance}.{cell}"] if port._name == "Q")
    else:
        [selection] = report["instances"]
        assert selection["path"] == ["u_counter_a"] and selection["groups"] == [[["_38_"]]]
        assert dut.u_counter_a._def_name == selection["module"]
        assert dut.u_counter_b._def_name == "enabled_counter"

        def stored_bit(instance, cell):
            return dut[instance][cell].Q

    for instance, cell, expected, detected in (
        ("u_counter_a", "_38_", (1, 0), 1),
        ("u_counter_b", "_38_", (0, 1), 0),
        ("u_counter_a", "_39_", (2, 0), 0),
    ):
        await cycle(reset=1)
        assert counts() == (0, 0) and int(error.value) == 0
        stored_bit(instance, cell).value = Deposit(1)
        await Timer(2, unit="ns")
        assert counts() == expected
        await cycle()
        assert counts() == expected
        assert int(error.value) == detected, f"{instance}/{cell}: wrong error status"
        await cycle(enable_a=1)
        assert int(error.value) == detected

    await cycle(reset=1)
    assert counts() == (0, 0) and int(error.value) == 0
    dut._log.info("Only u_counter_a/_38_ raised the top-level error flag")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--cell-library", type=Path, action="append", required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--flattened", action="store_true")
    parser.add_argument("--top", default="two_counters")
    args = parser.parse_args()
    os.environ["FLATTENED_COUNTERS"] = str(int(args.flattened))
    run_simulation(args.source, args.build_dir, __spec__.name, hdl_toplevel=args.top, simulation_models=args.cell_library,
                   includes=[args.source.resolve().parent])
