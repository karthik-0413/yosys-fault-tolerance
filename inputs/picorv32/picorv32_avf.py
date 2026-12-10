"""Rank mapped PicoRV32 flip-flops by single-bit faults in the test workload."""

from collections import Counter
import csv
import os
from pathlib import Path
import re

from cocotb.handle import Deposit, HierarchyObject
from cocotb.triggers import Timer


DFF_OUTPUT = re.compile(r"^\s*DFF\s+(\S+)\s*\([^;]*?\.Q\(([^)]+)\)", re.MULTILINE)


def mapped_dffs(dut):
    return {
        cell._name: cell.Q for cell in dut
        if isinstance(cell, HierarchyObject) and cell._def_name == "DFF"
    }


async def sweep_faults(dut, cells, run_program, output_dir):
    netlist = Path(__file__).with_name("picorv32.v").read_text()
    signals = {
        name: "".join(signal.split()).lstrip("\\")
        for name, signal in DFF_OUTPUT.findall(netlist)
    }
    # This workload uses x1, x2, and x3. Include all non-register-file DFFs.
    candidates = {
        name: signal for name, signal in signals.items()
        if not signal.startswith("cpuregs[") or signal.startswith(("cpuregs[1]", "cpuregs[2]", "cpuregs[3]"))
    }
    selected = os.environ.get("PICORV32_AVF_DFFS")
    if selected:
        names = dict.fromkeys(name.strip() for name in selected.split(","))
        unknown = names.keys() - candidates.keys()
        if unknown:
            raise ValueError(f"Unknown AVF candidates: {', '.join(sorted(unknown))}")
        candidates = {name: candidates[name] for name in names}

    assert cells.keys() == signals.keys(), "Simulated flip-flops differ from the mapped input"
    assert candidates, "The AVF sweep needs at least one candidate"
    stored_bits = tuple(cells.values())
    bit_indices = {name: index for index, name in enumerate(cells)}
    memory_inputs = (dut.mem_ready, dut.mem_rdata)
    trace = []

    def capture(cycle, memory, stores):
        trace.append((
            (cycle, memory.copy(), stores.copy()),
            tuple(bit.value for bit in stored_bits),
            tuple(signal.value for signal in memory_inputs),
        ))

    async def restore(values, inputs):
        # The clock stays high between program steps. Restore state without a clock edge.
        changed_bits = [(bit, value) for bit, value in zip(stored_bits, values) if bit.value != value]
        for bit, value in changed_bits:
            bit.value = Deposit(value)
        for signal, value in zip(memory_inputs, inputs):
            signal.value = value
        await Timer(2, unit="ns")
        assert all(bit.value == value for bit, value in changed_bits), "DFF checkpoint restore failed"

    output_dir.mkdir(parents=True, exist_ok=True)
    counts = {name: Counter() for name in candidates}
    with (output_dir / "trials.csv").open("w", newline="") as trials_file, (
        output_dir / "avf.csv"
    ).open("w", newline="") as summary_file:
        trials = csv.writer(trials_file)
        trials.writerow(("dff", "signal", "cycle", "outcome", "detail"))
        summary = csv.writer(summary_file)
        summary.writerow(("dff", "signal", "passed", "failed", "skipped", "avf"))

        await run_program(expect_error=False, capture=capture)
        dut._log.info("AVF sweep: %d candidates across %d cycles", len(candidates), len(trace))
        for checkpoint, values, inputs in trace:    # every cycle
            cycle = checkpoint[0]   
            await restore(values, inputs)
            await run_program(expect_error=False, checkpoint=checkpoint)
            for name, signal in candidates.items():     # every flip-flop candidate
                initial = values[bit_indices[name]]
                if not initial.is_resolvable:
                    outcome, detail = "skipped", f"Stored value was {initial}"
                else:
                    await restore(values, inputs)   # go back to the checkpoint before flipping the bit
                    victim = cells[name]
                    flipped = 1 - int(initial)
                    victim.value = Deposit(flipped) # flip it
                    await Timer(2, unit="ns")
                    assert int(victim.value) == flipped, f"Fault did not reach {name} at cycle {cycle}"
                    try:
                        await run_program(expect_error=False, checkpoint=checkpoint)    # run the rest of program
                    except (AssertionError, ValueError) as failure:
                        outcome, detail = "fail", str(failure)
                    else:
                        outcome, detail = "pass", ""
                counts[name][outcome] += 1
                trials.writerow((name, signal, cycle, outcome, detail))
            dut._log.info("AVF sweep: completed cycle %d of %d", cycle + 1, len(trace))

        results = []
        for name, signal in candidates.items():
            passed, failed, skipped = (counts[name][status] for status in ("pass", "fail", "skipped"))  # skipped means X
            avf = failed / (passed + failed) if passed + failed else None
            results.append((name, signal, passed, failed, skipped, avf))
        results.sort(key=lambda row: (-(row[-1] if row[-1] is not None else -1), row[0]))
        summary.writerows(results)
