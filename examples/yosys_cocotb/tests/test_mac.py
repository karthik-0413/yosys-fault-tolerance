"""Check the mapped MAC and sweep accumulator faults."""

import argparse
from itertools import product
import os
from pathlib import Path

import cocotb
from cocotb.handle import HierarchyObject
from cocotb.triggers import Timer

from ..support.simulation import fault_sites, inject_stored_bit, run_simulation, sweep_ecc_pairs


async def load_accumulator(cycle, value, max_operand):
    """Reach a known state from reset using only normal MAC inputs."""
    while value >= max_operand:
        b = min(value // max_operand, max_operand)
        await cycle(enable=1, a=max_operand, b=b)
        value -= max_operand * b
    if value:
        await cycle(enable=1, a=1, b=value)


async def check_mac(dut, cycle, error):
    mask = (1 << len(dut.acc)) - 1
    operands = range(1 << len(dut.a))
    await cycle(reset=1, enable=1, a=15, b=15)
    assert int(dut.acc.value) == 0
    expected = 0
    for a, b in product(operands, repeat=2):
        await cycle(enable=1, a=a, b=b)
        expected = (expected + a * b) & mask
        assert int(dut.acc.value) == expected, f"MAC failed accumulating {a} × {b}"
        if error is not None:
            assert int(error.value) == 0, "Fault-free accumulation raised error"
    await cycle(a=15, b=15)
    assert int(dut.acc.value) == expected, "Disabled MAC did not hold the accumulator"
    await cycle(reset=1)
    assert int(dut.acc.value) == 0
    if error is not None:
        assert int(error.value) == 0


@cocotb.test()
async def checks_accumulation_and_single_bit_upsets(dut):
    error = getattr(dut, "error", None)
    if os.environ.get("MAC_EXPECT_ERROR") == "1":
        assert error is not None, "The hardened MAC must have an error output"
    if os.environ.get("PARITY_BASELINE") == "1":
        assert error is None, "The MAC baseline already has an error output"
    dut.clk.value = 0

    async def cycle(reset=0, enable=0, a=0, b=0):
        dut.reset.value = reset
        dut.enable.value = enable
        dut.a.value = a
        dut.b.value = b
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    await check_mac(dut, cycle, error)
    if os.environ.get("MAC_SWEEP") != "1":
        return

    width = len(dut.acc)
    values = 1 << width
    max_operand = (1 << len(dut.a)) - 1
    flops = [cell for cell in dut if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"]
    assert len(flops) == width

    async def prepare(initial):
        await cycle(reset=1)
        await load_accumulator(cycle, initial, max_operand)
        assert int(dut.acc.value) == initial

    for role, masked, sites in fault_sites(dut, flops):
        wrong_outputs = detections = 0
        trials = values * len(sites)
        for initial in range(values):
            flipped_bits = set()
            for primary, victim in sites:
                trial = f"{victim._path}, accumulator={initial}"
                await prepare(initial)
                if error is not None:
                    assert int(error.value) == 0, f"{trial}: unexpected error before injection"

                observed, flipped = await inject_stored_bit(primary, victim, dut.acc, initial, trial, masked=masked)
                flipped_bits.add(flipped)
                await cycle()
                assert int(dut.acc.value) == observed, f"{trial}: hold changed the output"
                wrong_outputs += observed != initial

                if error is not None:
                    detected = int(error.value)
                    detections += detected
                    await cycle(enable=1, a=2, b=3)
                    assert int(dut.acc.value) == (observed + 6) % values
                    assert int(error.value) == detected, f"{trial}: later write changed sticky error"
                    await cycle(reset=1)
                    assert int(error.value) == 0, f"{trial}: reset did not clear error"
            if not masked:
                assert len(flipped_bits) == len(sites)

        dut._log.info("Fault sweep (%s): %d/%d wrong outputs", role, wrong_outputs, trials)
        if error is not None:
            dut._log.info("Fault sweep (%s): %d/%d errors detected", role, detections, trials)
            assert detections == trials

    await sweep_ecc_pairs(dut, dut.acc, values, prepare, cycle)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--cell-library", type=Path, action="append", default=[])
    parser.add_argument("--expect-error", action="store_true")
    parser.add_argument("--sweep", action="store_true")
    parser.add_argument("--top", default="mac")
    args = parser.parse_args()
    os.environ["MAC_EXPECT_ERROR"] = str(int(args.expect_error))
    os.environ["MAC_SWEEP"] = str(int(args.sweep or args.expect_error))
    run_simulation(args.source, args.build_dir, __spec__.name, hdl_toplevel=args.top, simulation_models=args.cell_library)
