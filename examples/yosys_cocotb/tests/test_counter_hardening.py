"""Sweep single-bit upsets and pairs in ECC groups in the mapped counter."""

import os

import cocotb
from cocotb.handle import HierarchyObject
from cocotb.triggers import Timer

from ..support.simulation import fault_sites, inject_stored_bit, sweep_ecc_pairs
from .test_enabled_counter import check_counter

# The test first checks that the counter works normally, then for each copy,
# each starting count, and each stored bit, it resets and counts up to that value,
# flips the bit, and checks whether the count stays correct and the error flag goes high.

@cocotb.test()
async def detects_single_bit_upsets(dut):
    error = getattr(dut, "error", None)
    expect_error = os.environ.get("PARITY_BASELINE") != "1"
    assert (error is not None) == expect_error, "Unexpected error port for this counter configuration"
    await check_counter(dut, error)
    flops = [cell for cell in dut if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"]
    assert len(flops) == 4

    async def tick(reset, enable):
        dut.reset.value = reset
        dut.enable.value = enable
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    async def prepare(initial):
        await tick(reset=1, enable=0)
        for _ in range(initial):
            await tick(reset=0, enable=1)
        assert int(dut.count.value) == initial

    async def hold():
        await tick(reset=0, enable=0)

    width = len(dut.count)
    states = 1 << width
    for role, masked, sites in fault_sites(dut, flops):
        trials = states * len(sites)
        wrong_outputs = detections = 0
        for initial in range(states):
            flipped_bits = set()
            for primary, victim in sites:
                trial = f"{victim._path}, count={initial}"
                await prepare(initial)
                if error is not None:
                    assert int(error.value) == 0, f"{trial}: unexpected error before injection"

                observed, flipped = await inject_stored_bit(primary, victim, dut.count, initial, trial, masked=masked)
                flipped_bits.add(flipped)

                # Hold for one clock edge so the checker can sample the upset.
                await hold()
                actual = int(dut.count.value)
                assert actual == observed, f"{trial}: hold changed the output"
                wrong_outputs += actual != initial
                if error is not None:
                    detected = int(error.value)
                    detections += detected
                    await tick(reset=0, enable=1)
                    assert int(dut.count.value) == (observed + 1) % states
                    assert int(error.value) == detected, f"{trial}: a later write changed sticky error"
                    await tick(reset=1, enable=0)
                    assert int(error.value) == 0, f"{trial}: reset did not clear error"
            if not masked:
                assert len(flipped_bits) == len(sites)

        dut._log.info("Fault sweep (%s): %d/%d wrong outputs", role, wrong_outputs, trials)
        if error is not None:
            dut._log.info("Fault sweep (%s): %d/%d errors detected", role, detections, trials)
            assert detections == trials

    await sweep_ecc_pairs(dut, dut.count, states, prepare, hold)
