"""Check serial shifting and fault handling before and after hardening."""

import os

import cocotb
from cocotb.handle import HierarchyObject
from cocotb.triggers import Timer

from examples.yosys_cocotb.support.simulation import (
    fault_sites,
    inject_stored_bit,
    sweep_ecc_pairs,
)


@cocotb.test()
async def checks_shift_register_and_faults(dut):
    width = len(dut.data)
    states = 1 << width
    flops = [cell for cell in dut if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"]
    assert len(flops) == width
    error = getattr(dut, "error", None)
    assert (error is None) == (os.environ["PARITY_BASELINE"] == "1")

    async def tick(*, reset=0, enable=0, serial_in=0):
        dut.clk.value = 0
        dut.reset.value = reset
        dut.enable.value = enable
        dut.serial_in.value = serial_in
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    async def prepare(initial):
        await tick(reset=1, enable=1, serial_in=1)
        assert int(dut.data.value) == 0
        if error is not None:
            assert int(error.value) == 0
        expected = 0
        for index in reversed(range(width)):
            bit = (initial >> index) & 1
            await tick(enable=1, serial_in=bit)
            expected = (expected << 1) | bit
            assert int(dut.data.value) == expected
            if error is not None:
                assert int(error.value) == 0

    async def hold():
        await tick(serial_in=1)

    for initial in range(states):
        await prepare(initial)
        await hold()
        assert int(dut.data.value) == initial

    for role, masked, sites in fault_sites(dut, flops):
        for initial in range(states):
            for primary, victim in sites:
                await prepare(initial)
                trial = f"{role}, {victim._path}, data={initial}"
                observed, _ = await inject_stored_bit(
                    primary, victim, dut.data, initial, trial, masked=masked
                )
                await hold()
                assert int(dut.data.value) == observed, trial
                if error is not None:
                    assert int(error.value) == 1, trial
                await tick(enable=1)
                assert int(dut.data.value) == (observed << 1) % states, trial
                if error is not None:
                    assert int(error.value) == 1, f"{trial}: error did not stay set"
        dut._log.info("Single-bit fault sweep (%s): %d trials passed", role, states * len(sites))

    await sweep_ecc_pairs(dut, dut.data, states, prepare, hold)
