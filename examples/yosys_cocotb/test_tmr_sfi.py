"""Check that the mapped TMR counter masks a single upset in any lane."""

# The test runs 192 times, and each time it picks a random lane, a random flip-flop,
# and a random starting count, then resets and counts up to that value, flips that one bit, and checks
# that the bad lane goes wrong while the voted output stays correct, both right away and after one more count.

from pathlib import Path
import random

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

    flops_by_lane = [
        [
            cell for cell in lane
            if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"
        ]
        for lane in lanes
    ]
    assert all(len(flops) == width for flops in flops_by_lane)

    trials = len(lanes) * states * width  # 3 × 16 × 4 = 192

    for _ in range(trials):
        lane_index = random.randrange(len(lanes))
        lane = lanes[lane_index]
        flop = random.choice(flops_by_lane[lane_index])
        starting_count = random.randrange(states)

        # Reset all three copies and count up to the chosen value.
        dut.reset.value = 1
        dut.enable.value = 0
        await tick()
        assert int(dut.count.value) == 0

        dut.reset.value = 0
        dut.enable.value = 1
        for _ in range(starting_count):
            await tick()
        assert all(int(replica.count.value) == starting_count for replica in lanes)

        # Pause counting and flip one stored bit in the chosen copy.
        dut.enable.value = 0
        flop.Q.value = Deposit(1 - int(flop.Q.value))
        await tick()
        corrupted = int(lane.count.value)
        assert (corrupted ^ starting_count).bit_count() == 1
        assert int(dut.count.value) == starting_count

        # Count once. The bad copy counts wrong, but the voter stays correct.
        dut.enable.value = 1
        await tick()
        assert int(lane.count.value) == (corrupted + 1) % states
        assert int(dut.count.value) == (starting_count + 1) % states
        masked += 1

    dut._log.info("Masked %d/%d random single-bit upsets", masked, trials)


if __name__ == "__main__":
    example = Path(__file__).resolve().parent
    build = example.parents[1] / "build/yosys_tmr"
    run_simulation(
        build / "enabled_counter_tmr_netlist.v",
        build / "sfi_sim",
        "test_tmr_sfi",
        example / "yosys_cells/cmos_cells.v",
    )
