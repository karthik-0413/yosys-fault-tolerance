"""Functional test: all 512 input combinations. Same test runs on RTL and on every netlist."""
import cocotb
from cocotb.triggers import Timer


@cocotb.test()
async def exhaustive(dut):
    errors = 0
    for a in range(16):
        for b in range(16):
            for cin in range(2):
                dut.a.value = a
                dut.b.value = b
                dut.cin.value = cin
                await Timer(1, unit="ns")
                got = (int(dut.cout.value) << 4) | int(dut.sum.value)
                if got != a + b + cin:
                    errors += 1
                    dut._log.error(f"a={a} b={b} cin={cin}: expected {a + b + cin}, got {got}")
    dut._log.info(f"{512 - errors}/512 pass")
    assert errors == 0
