"""Run a short RV32I program and test the mixed protections."""

from itertools import combinations
import json
import os
from pathlib import Path

import cocotb
from cocotb.handle import Deposit
from cocotb.triggers import Timer

from examples.yosys_cocotb.support.simulation import hardening_report


PROGRAM = {
    0x00: 0x02800093,  # addi x1, x0, 40    - Result: 40 in x1
    0x04: 0x00208113,  # addi x2, x1, 2     - Result: 42 in x2
    0x08: 0x04202023,  # sw   x2, 64(x0)    - Store 42 at address 64
    0x0C: 0x04002183,  # lw   x3, 64(x0)    - Load 42 into x3
    0x10: 0x00118193,  # addi x3, x3, 1     - Result: 43 in x3
    0x14: 0x04302223,  # sw   x3, 68(x0)    - Store 43 at address 68
    0x18: 0x0000006F,  # jal  x0, 0         - Infinite loop
}
EXPECTED_STORES = [(0x40, 42), (0x44, 43)]  # Result - The program stores 42 at address 64 (0x40) and 43 at address 68 (0x44).


@cocotb.test()
async def runs_program_and_checks_mixed_protections(dut):
    report = hardening_report()
    manifest = json.loads(Path(os.environ["HARDENING_MANIFEST"]).read_text())
    targets = {
        entry["mitigation"]: [name for [name] in entry["flip_flops"]]
        for entry in manifest["targets"]
    }
    [parity_target] = targets["parity"]
    [dmr_target] = targets["dmr"]
    [tmr_target] = targets["tmr"]
    error = getattr(dut, "error", None)
    assert (error is None) == (report is None)

    async def tick():
        dut.clk.value = 0
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")

    async def reset_core():
        dut.resetn.value = 0
        dut.mem_ready.value = 0
        dut.mem_rdata.value = 0
        dut.irq.value = 0
        dut.pcpi_wr.value = 0
        dut.pcpi_rd.value = 0
        dut.pcpi_wait.value = 0
        dut.pcpi_ready.value = 0
        for _ in range(5):
            await tick()
        if error is not None:
            assert int(error.value) == 0, "Reset must clear sticky error"
        dut.resetn.value = 1

    async def wait_for_first_fetch():
        await reset_core()
        # Leave mem_ready low so the first request stays pending during injection.
        for _ in range(40):
            await tick()
            if int(dut.mem_valid.value):
                assert int(dut.mem_instr.value) == 1
                assert int(dut.mem_addr.value) == 0
                return
        raise AssertionError("The core never requested its first instruction")

    async def run_program(*, expect_error):
        memory = {}
        stores = []
        for _ in range(200):
            valid = int(dut.mem_valid.value)
            dut.mem_ready.value = valid
            if valid:
                address = int(dut.mem_addr.value)
                strobe = int(dut.mem_wstrb.value)
                if strobe:
                    assert strobe == 0b1111, f"Unexpected byte enables at {address:#x}"
                    word = int(dut.mem_wdata.value)
                    assert (address, word) == EXPECTED_STORES[len(stores)]
                    memory[address] = word
                    stores.append((address, word))
                elif int(dut.mem_instr.value):
                    assert address in PROGRAM, f"Unexpected instruction fetch at {address:#x}"
                    dut.mem_rdata.value = PROGRAM[address]
                else:
                    assert address in memory, f"Unexpected data read at {address:#x}"
                    dut.mem_rdata.value = memory[address]
            await tick()
            assert int(dut.trap.value) == 0, "PicoRV32 trapped"
            if error is not None:
                assert int(error.value) == expect_error
            if stores == EXPECTED_STORES:
                return
        raise AssertionError(f"Program timed out after stores {stores}")

    async def check_fault(label, output, victims, changed_bits, *, finish_program=False):
        await wait_for_first_fetch()
        expected = int(output.value) ^ changed_bits
        flipped = [(victim, 1 - int(victim.value)) for victim in victims]
        for victim, value in flipped:
            victim.value = Deposit(value)
        await Timer(2, unit="ns")
        for victim, value in flipped:
            assert int(victim.value) == value, f"Fault did not reach {victim._path}"
        assert int(output.value) == expected, label
        if error is not None:
            if finish_program:
                await run_program(expect_error=True)
            else:
                await tick()
                assert int(error.value) == 1, label
        dut._log.info("%s passed (%s)", label, ", ".join(victim._path for victim in victims))

    await wait_for_first_fetch()
    await run_program(expect_error=False)

    await check_fault("Parity original", dut.trap, [dut[parity_target].Q], 1)
    await check_fault("DMR original", dut.reg_next_pc, [dut[dmr_target].Q], 1 << 2)
    await check_fault(
        "TMR original", dut.mem_valid, [dut[tmr_target].Q], int(report is None),
        finish_program=True,
    )
    ecc_sites = [(dut[name].Q, 1 << bit) for bit, name in enumerate(targets["ecc"])]
    for victim, mask in ecc_sites:
        await check_fault(
            "ECC data bit", dut.mem_state, [victim], mask if report is None else 0,
            finish_program=True,
        )

    if report is not None:
        dmr_replica = dut[report["dmr_replicas"][dmr_target]]
        await check_fault("DMR replica", dut.reg_next_pc, [dmr_replica], 0, finish_program=True)
        for name in report["tmr_replicas"][tmr_target]:
            await check_fault("TMR replica", dut.mem_valid, [dut[name]], 0, finish_program=True)

        [ecc_group] = report["ecc_groups"]
        assert ecc_group["targets"] == targets["ecc"]
        for name in ecc_group["check_bits"]:
            victim = dut[name]
            await check_fault("ECC check bit", dut.mem_state, [victim], 0, finish_program=True)
            ecc_sites.append((victim, 0))
        for (first, first_mask), (second, second_mask) in combinations(ecc_sites, 2):
            await check_fault("ECC double-bit", dut.mem_state, [first, second], first_mask | second_mask)

    await reset_core()
