"""Verify controller transitions and sweep state and ECC check-bit faults."""

import argparse
from itertools import product
import os
from pathlib import Path

import cocotb
from cocotb.handle import HierarchyObject
from cocotb.triggers import Timer

from ..support.simulation import fault_sites, inject_stored_bit, run_simulation, sweep_ecc_pairs


async def cycle_fsm(dut, reset=0, enable=0, start=0, ready=0):
    dut.reset.value = reset
    dut.enable.value = enable
    dut.start.value = start
    dut.ready.value = ready
    await Timer(5, unit="ns")
    dut.clk.value = 1
    await Timer(5, unit="ns")
    dut.clk.value = 0


def check_state(dut, expected):
    assert int(dut.state.value) == expected
    assert int(dut.busy.value) == int(expected in (1, 2))
    assert int(dut.done.value) == int(expected == 3)


async def load_state(dut, state):
    await cycle_fsm(dut, reset=1, enable=1, start=1, ready=1)
    check_state(dut, 0)
    for _ in range(state):
        await cycle_fsm(dut, enable=1, start=1, ready=1)
    check_state(dut, state)


async def check_fsm(dut, error):
    dut.clk.value = 0
    for state, enable, start, ready in product(range(4), range(2), range(2), range(2)):
        await load_state(dut, state)
        advance = start if state in (0, 3) else ready
        await cycle_fsm(dut, enable=enable, start=start, ready=ready)
        check_state(dut, (state + int(enable and advance)) % 4)
        if error is not None:
            assert int(error.value) == 0, "Fault-free state transition raised error"
    dut._log.info("Checked all 32 state and input combinations")


@cocotb.test()
async def checks_transitions_and_single_bit_upsets(dut):
    error = getattr(dut, "error", None)
    if os.environ.get("FSM_EXPECT_ERROR") == "1":
        assert error is not None, "The hardened FSM must have an error output"
    if os.environ.get("PARITY_BASELINE") == "1":
        assert error is None, "The FSM baseline already has an error output"
    await check_fsm(dut, error)
    if os.environ.get("FSM_SWEEP") != "1":
        return

    width = len(dut.state)
    values = 1 << width
    flops = [cell for cell in dut if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"]
    assert len(flops) == width

    async def prepare(initial):
        await load_state(dut, initial)

    async def hold():
        expected = int(dut.state.value)
        check_state(dut, expected)
        await cycle_fsm(dut)
        check_state(dut, expected)

    for role, masked, sites in fault_sites(dut, flops):
        wrong_outputs = detections = 0
        trials = values * len(sites)
        for initial in range(values):
            flipped_bits = set()
            for primary, victim in sites:
                trial = f"{victim._path}, state={initial}"
                await prepare(initial)
                if error is not None:
                    assert int(error.value) == 0
                observed, flipped = await inject_stored_bit(primary, victim, dut.state, initial, trial, masked=masked)
                flipped_bits.add(flipped)
                check_state(dut, observed)
                await cycle_fsm(dut)
                check_state(dut, observed)
                wrong_outputs += observed != initial
                if error is not None:
                    detected = int(error.value)
                    detections += detected
                    await cycle_fsm(dut, enable=1, start=1, ready=1)
                    check_state(dut, (observed + 1) % values)
                    assert int(error.value) == detected, f"{trial}: later write changed sticky error"
                    await cycle_fsm(dut, reset=1)
                    check_state(dut, 0)
                    assert int(error.value) == 0, f"{trial}: reset did not clear error"
            if not masked:
                assert len(flipped_bits) == len(sites)

        dut._log.info("Fault sweep (%s): %d/%d wrong outputs", role, wrong_outputs, trials)
        if error is not None:
            dut._log.info("Fault sweep (%s): %d/%d errors detected", role, detections, trials)
            assert detections == trials

    await sweep_ecc_pairs(dut, dut.state, values, prepare, hold)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--cell-library", type=Path, action="append", default=[])
    parser.add_argument("--expect-error", action="store_true")
    parser.add_argument("--sweep", action="store_true")
    parser.add_argument("--top", default="job_fsm")
    args = parser.parse_args()
    os.environ["FSM_EXPECT_ERROR"] = str(int(args.expect_error))
    os.environ["FSM_SWEEP"] = str(int(args.sweep or args.expect_error))
    run_simulation(args.source, args.build_dir, __spec__.name, hdl_toplevel=args.top, simulation_models=args.cell_library)
