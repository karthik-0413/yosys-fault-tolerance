"""Check that the mapped TMR counter masks a single upset in any lane."""

from pathlib import Path

import cocotb
from cocotb.handle import Deposit, HierarchyObject
from cocotb.triggers import Timer

from test_enabled_counter import run_simulation


@cocotb.test()
async def masks_single_bit_upsets(dut):
    lanes = (dut.lane_a, dut.lane_b, dut.lane_c)
    width = len(dut.count)
    states = 1 << width
    masked = 0
    dut.clk.value = 0

    async def tick():
        await Timer(5, unit="ns")
        dut.clk.value = 1
        await Timer(5, unit="ns")
        dut.clk.value = 0

    for lane in lanes:
        flops = [
            cell for cell in lane
            if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"
        ]
        assert len(flops) == width, f"{lane._name} must contain {width} flip-flops"

        for starting_count in range(states):
            flipped_bits = set()
            for flop in flops:
                dut.reset.value = 1
                dut.enable.value = 0
                await tick()
                assert int(dut.count.value) == 0

                dut.reset.value = 0
                dut.enable.value = 1
                for _ in range(starting_count):
                    await tick()
                assert all(int(replica.count.value) == starting_count for replica in lanes)

                # Q is the stored bit in the Verilog DFF model.
                dut.enable.value = 0
                flop.Q.value = Deposit(1 - int(flop.Q.value))
                await tick()
                corrupted = int(lane.count.value)
                flipped = corrupted ^ starting_count
                trial = f"{lane._name}/{flop._name}, start={starting_count}"
                assert flipped and flipped & (flipped - 1) == 0, f"{trial}: expected one flipped bit"
                assert int(dut.count.value) == starting_count, f"{trial}: voter leaked the upset"
                flipped_bits.add(flipped)

                dut.enable.value = 1
                await tick()
                expected = (starting_count + 1) % states
                assert int(lane.count.value) == (corrupted + 1) % states, (
                    f"{trial}: faulty lane did not count from the corrupted state"
                )
                assert all(
                    int(replica.count.value) == expected
                    for replica in lanes if replica is not lane
                ), f"{trial}: a healthy lane was affected"
                assert int(dut.count.value) == expected, f"{trial}: voter returned the wrong count"
                masked += 1

            assert len(flipped_bits) == width, f"{lane._name}: did not exercise every count bit"

    dut._log.info("Masked %d/%d single-bit upsets", masked, len(lanes) * states * width)


if __name__ == "__main__":
    example = Path(__file__).resolve().parent
    build = example.parents[1] / "build/yosys_tmr"
    run_simulation(
        build / "enabled_counter_tmr_netlist.v",
        build / "sfi_sim",
        "test_tmr_sfi",
        example / "yosys_cells/cmos_cells.v",
    )
