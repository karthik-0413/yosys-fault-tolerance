"""Check the resettable adder before and after hardening."""

import argparse
from itertools import product
import os
from pathlib import Path

import cocotb
from cocotb.handle import HierarchyObject
from cocotb.triggers import Timer

from ..support.simulation import fault_sites, inject_stored_bit, run_simulation, sweep_ecc_pairs


@cocotb.test()
async def checks_addition_and_sticky_error(dut):
    error = getattr(dut, "error", None)
    sweep = os.environ.get("ADDER_SWEEP") == "1" or error is not None
    if os.environ.get("PARITY_BASELINE") == "1":
        assert error is None, "The adder baseline already has an error output"
    if os.environ.get("ADDER_EXPECT_ERROR") == "1":
        assert error is not None, "The hardened adder must have an error output"
    dut.clk.value = 0

    async def cycle(reset, enable, a, b, expected):
        dut.reset.value = reset
        dut.enable.value = enable
        dut.a.value = a
        dut.b.value = b
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        actual = int(dut.sum.value)
        assert actual == expected, f"reset={reset}, enable={enable}, a={a}, b={b}: sum={actual}, expected {expected}"
        dut.clk.value = 0

    await cycle(1, 1, 15, 15, 0)
    for a, b in product(range(16), repeat=2):
        await cycle(0, 1, a, b, a + b)
        if error is not None:
            assert int(error.value) == 0, f"Fault-free addition raised error for {a} + {b}"
    await cycle(0, 0, 0, 0, 30)
    dut._log.info("Checked all 256 operand pairs, reset, and hold")
    if not sweep:
        return

    flops = [cell for cell in dut if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"]
    width = len(dut.sum)
    assert len(flops) == width
    max_operand = (1 << len(dut.a)) - 1
    reachable_sums = 2 * max_operand + 1

    async def prepare(initial):
        a = min(initial, max_operand)
        await cycle(1, 0, 0, 0, 0)
        await cycle(0, 1, a, initial - a, initial)

    async def hold():
        await cycle(0, 0, 0, 0, int(dut.sum.value))

    for role, masked, sites in fault_sites(dut, flops):
        trials = reachable_sums * len(sites)
        wrong_outputs = detections = 0
        for initial in range(reachable_sums):
            flipped_bits = set()
            for primary, victim in sites:
                trial = f"{victim._path}, sum={initial}"
                await prepare(initial)
                if error is not None:
                    assert int(error.value) == 0, f"{trial}: unexpected error before injection"

                observed, flipped = await inject_stored_bit(primary, victim, dut.sum, initial, trial, masked=masked)
                flipped_bits.add(flipped)

                await cycle(0, 0, 0, 0, observed)
                wrong_outputs += int(dut.sum.value) != initial
                if error is not None:
                    detected = int(error.value)
                    detections += detected
                    await cycle(0, 1, 2, 3, 5)
                    assert int(error.value) == detected, f"{trial}: a later write changed sticky error"
                    await cycle(1, 0, 0, 0, 0)
                    assert int(error.value) == 0, f"{trial}: reset did not clear error"
            if not masked:
                assert len(flipped_bits) == len(sites)

        dut._log.info("Fault sweep (%s): %d/%d wrong outputs", role, wrong_outputs, trials)
        if error is not None:
            dut._log.info("Fault sweep (%s): %d/%d errors detected", role, detections, trials)
            assert detections == trials

    await sweep_ecc_pairs(dut, dut.sum, reachable_sums, prepare, hold)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--cell-library", type=Path, action="append", default=[])
    parser.add_argument("--expect-error", "--parity", action="store_true")
    parser.add_argument("--sweep", action="store_true", help="inject faults in the mapped baseline")
    parser.add_argument("--top", default="adder")
    args = parser.parse_args()
    os.environ["ADDER_EXPECT_ERROR"] = str(int(args.expect_error))
    os.environ["ADDER_SWEEP"] = str(int(args.sweep or args.expect_error))
    run_simulation(args.source, args.build_dir, __spec__.name, hdl_toplevel=args.top, simulation_models=args.cell_library)
