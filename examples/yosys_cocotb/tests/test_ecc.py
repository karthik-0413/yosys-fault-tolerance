"""Verify SEC-DED correction and detection across each benchmark's stored word."""

import argparse
from itertools import combinations, product
import json
import os
from pathlib import Path

import cocotb
from cocotb.handle import Deposit
from cocotb.triggers import Timer

from ..support.simulation import run_simulation
from .test_enabled_counter import check_counter
from .test_fsm import check_fsm, check_state, cycle_fsm, load_state
from .test_mac import check_mac, load_accumulator


@cocotb.test()
async def checks_single_error_correction_and_double_error_detection(dut):
    adder = hasattr(dut, "sum")
    mac = hasattr(dut, "acc")
    fsm = hasattr(dut, "state")
    if adder:
        output = dut.sum
    elif mac:
        output = dut.acc
    elif fsm:
        output = dut.state
    else:
        output = dut.count
    error = dut.error
    width = len(output)
    [group] = json.loads(Path(os.environ["HARDENING_REPORT"]).read_text())["ecc_groups"]
    assert len(group["targets"]) == width
    assert len(set(group["check_bits"])) == len(group["check_bits"])
    parity_bits = 0
    while (1 << parity_bits) < width + parity_bits + 1:
        parity_bits += 1
    assert len(group["check_bits"]) == parity_bits + 1
    # The benchmark target names are ordered from least to most significant data bit.
    sites = [(dut[name].Q, 1 << index) for index, name in enumerate(group["targets"])]
    sites.extend((dut[name], 0) for name in group["check_bits"])

    dut.clk.value = 0

    async def cycle(reset=0, enable=0, a=0, b=0):
        if fsm:
            await cycle_fsm(dut, reset=reset, enable=enable, start=1, ready=1)
            return
        dut.reset.value = reset
        dut.enable.value = enable
        if adder or mac:
            dut.a.value = a
            dut.b.value = b
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    if adder or mac:
        max_operand = (1 << len(dut.a)) - 1
    if mac:
        values = 1 << width
        await check_mac(dut, cycle, error)
    elif fsm:
        values = 1 << width
        await check_fsm(dut, error)
    elif adder:
        values = 2 * max_operand + 1
        await cycle(reset=1, enable=1, a=15, b=15)
        assert int(output.value) == 0 and int(error.value) == 0
        for a, b in product(range(max_operand + 1), repeat=2):
            await cycle(enable=1, a=a, b=b)
            assert int(output.value) == a + b and int(error.value) == 0
        await cycle()
        assert int(output.value) == 2 * max_operand
    else:
        values = 1 << width
        await check_counter(dut, error)

    for faults in (1, 2):
        wrong_outputs = detections = trials = 0
        for initial in range(values):
            for selected in combinations(sites, faults):
                await cycle(reset=1)
                assert int(output.value) == 0 and int(error.value) == 0
                if adder:
                    a = min(initial, max_operand)
                    await cycle(enable=1, a=a, b=initial - a)
                elif mac:
                    await load_accumulator(cycle, initial, max_operand)
                elif fsm:
                    await load_state(dut, initial)
                else:
                    for _ in range(initial):
                        await cycle(enable=1)
                assert int(output.value) == initial and int(error.value) == 0

                expected = initial
                injected = []
                for signal, data_mask in selected:
                    before = int(signal.value)
                    if data_mask:
                        assert before == int(bool(initial & data_mask))
                    signal.value = Deposit(1 - before)
                    injected.append((signal, 1 - before))
                    if faults == 2:
                        expected ^= data_mask
                await Timer(2, unit="ns")
                trial = f"value={initial}, faults={','.join(signal._path for signal, _ in injected)}"
                for signal, flipped in injected:
                    assert int(signal.value) == flipped, f"{trial}: injection failed"
                actual = int(output.value)
                assert actual == expected, f"{trial}: expected {expected}, got {actual}"
                if fsm:
                    check_state(dut, expected)
                wrong_outputs += actual != initial
                trials += 1

                await cycle()
                assert int(output.value) == expected, f"{trial}: hold changed the output"
                detections += int(error.value)
                await cycle(enable=1, a=2, b=3)
                if adder:
                    expected_after_write = 5
                else:
                    increment = 6 if mac else 1
                    expected_after_write = (expected + increment) % values
                assert int(output.value) == expected_after_write, f"{trial}: later write produced the wrong value"
                if fsm:
                    check_state(dut, expected_after_write)
                assert int(error.value) == 1, f"{trial}: sticky error was not set"
                await cycle(reset=1)
                assert int(error.value) == 0, f"{trial}: reset did not clear error"

        dut._log.info("ECC sweep (%d-bit): %d/%d errors detected, %d/%d wrong outputs",
                      faults, detections, trials, wrong_outputs, trials)
        assert detections == trials


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("--top", choices=("adder", "enabled_counter", "mac", "job_fsm"), required=True)
    parser.add_argument("--cell-library", type=Path, action="append", required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    args = parser.parse_args()
    run_simulation(args.source, args.build_dir, __spec__.name, hdl_toplevel=args.top, simulation_models=args.cell_library)
