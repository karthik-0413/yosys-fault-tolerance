from itertools import combinations
import json
import os
from pathlib import Path
from xml.etree import ElementTree

from cocotb.handle import Deposit
from cocotb.triggers import Timer
from cocotb_tools.runner import get_results, get_runner


def hardening_report():
    report_path = os.environ.get("HARDENING_REPORT")
    return json.loads(Path(report_path).read_text()) if report_path else None


def fault_sites(dut, flops):
    originals = {flop._name: flop.Q for flop in flops}
    report = hardening_report()
    if report is None:
        return [("original", False, [(q, q) for q in originals.values()])]

    parity = [name for group in report.get("groups", []) for [name] in group]
    dmr = report.get("dmr_replicas", {})
    tmr = report.get("tmr_replicas", {})
    ecc = report.get("ecc_groups", [])
    ecc_targets = [name for group in ecc for name in group["targets"]]
    check_names = [name for group in ecc for name in group["check_bits"]]
    methods = {"parity": parity, "dmr": list(dmr), "tmr": list(tmr), "ecc": ecc_targets}
    assigned = {name: method for method, names in methods.items() for name in names}
    assert len(assigned) == sum(map(len, methods.values()))
    assert set(assigned) == set(originals)

    manifest_path = os.environ.get("HARDENING_MANIFEST")
    if manifest_path:
        manifest = json.loads(Path(manifest_path).read_text())
        expected = {name: entry.get("mitigation", "parity")
                    for entry in manifest["targets"] for [name] in entry["flip_flops"]}
        assert assigned == expected

    assert all(len(names) == 2 for names in tmr.values())
    replica_names = list(dmr.values()) + [name for names in tmr.values() for name in names]
    added_names = replica_names + check_names
    assert len(set(added_names)) == len(added_names)

    mixed = sum(bool(names) for names in methods.values()) > 1
    cohorts = []
    for method, names in methods.items():
        if names:
            label = f"{method} original" if mixed else "original"
            cohorts.append((label, method in ("tmr", "ecc"), [(originals[name], originals[name]) for name in names]))
    if dmr:
        label = "dmr replica" if mixed else "replica"
        cohorts.append((label, True, [(originals[name], getattr(dut, replica)) for name, replica in dmr.items()]))
    if tmr:
        for lane in range(2):
            label = f"tmr replica {lane + 1}" if mixed else f"replica {lane + 1}"
            cohorts.append((label, True, [(originals[name], getattr(dut, replicas[lane]))
                                          for name, replicas in tmr.items()]))
    if check_names:
        check_bits = [dut[name] for name in check_names]
        cohorts.append(("ecc check bit", True, [(bit, bit) for bit in check_bits]))
    return cohorts


async def inject_stored_bit(primary, victim, output, initial, trial, *, masked):
    previous = int(victim.value)
    assert previous == int(primary.value), f"{trial}: copies disagree before injection"
    victim.value = Deposit(1 - previous)
    await Timer(2, unit="ns")
    assert int(victim.value) == 1 - previous, f"{trial}: expected the stored bit to flip"
    actual = int(output.value)
    flipped = actual ^ initial
    assert flipped.bit_count() == int(not masked), f"{trial}: unexpected output value after injection"
    return actual, flipped


async def sweep_ecc_pairs(dut, output, values, prepare, hold):
    """Check every two-bit fault within each ECC word in the mixed design."""
    report = hardening_report() or {}
    for group in report.get("ecc_groups", []):
        sites = [(dut[name].Q, 1) for name in group["targets"]]
        sites.extend((dut[name], 0) for name in group["check_bits"])
        trials = wrong_outputs = detections = 0
        for initial in range(values):
            for (first, first_data), (second, second_data) in combinations(sites, 2):
                await prepare(initial)
                trial = f"{first._path} and {second._path}, initial={initial}"
                assert int(output.value) == initial and int(dut.error.value) == 0, trial
                first_flipped = 1 - int(first.value)
                second_flipped = 1 - int(second.value)
                first.value = Deposit(first_flipped)
                second.value = Deposit(second_flipped)
                await Timer(2, unit="ns")
                assert int(first.value) == first_flipped and int(second.value) == second_flipped, trial
                observed = int(output.value)
                assert (observed ^ initial).bit_count() == first_data + second_data, trial
                await hold()
                assert int(output.value) == observed, trial
                assert int(dut.error.value) == 1, f"{trial}: ECC missed a double-bit fault"
                trials += 1
                wrong_outputs += observed != initial
                detections += int(dut.error.value)
        dut._log.info("Mixed ECC sweep (2-bit): %d/%d errors detected, %d/%d wrong outputs",
                      detections, trials, wrong_outputs, trials)


def run_simulation(source, build_dir, test_module, cell_library=None, *,
                   hdl_toplevel="enabled_counter", includes=(), simulation_models=(), require_single_test=True):
    sources = [source]
    if cell_library:
        sources.append(cell_library)
    sources.extend(simulation_models)

    runner = get_runner("icarus")
    runner.build(
        sources=sources,
        includes=includes,
        hdl_toplevel=hdl_toplevel,
        build_dir=build_dir,
        timescale=("1ns", "1ps"),
        always=True,
    )
    result = runner.test(
        hdl_toplevel=hdl_toplevel,
        test_module=test_module,
    )
    tests, failures = get_results(result)
    if not require_single_test:
        cases = list(ElementTree.parse(result).iter("testcase"))
        completed = sum(case.find("skipped") is None for case in cases)
        if not completed or failures:
            raise SystemExit(f"Expected at least one passing cocotb test, got {completed} run and {failures} failures")
    elif tests != 1 or failures:
        raise SystemExit(f"Expected one passing cocotb test, got {tests} tests and {failures} failures")
