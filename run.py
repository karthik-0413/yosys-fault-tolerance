#!/usr/bin/env python3
"""Usage:
  python3 run.py rtl                      functional test on adder.v
  python3 run.py net <build>              functional test on build/<build>/netlist.v
  python3 run.py sfi <build> [trials]     SFI on build/<build>/netlist.v
"""
import sys
from pathlib import Path

from cocotb_tools.runner import get_results, get_runner

HERE = Path(__file__).resolve().parent
CELLS = HERE / "cmos_cells.v"


def run(sources, build_dir, test_module, env=None):
    runner = get_runner("icarus")
    runner.build(sources=sources, hdl_toplevel="adder4", build_dir=build_dir,
                 timescale=("1ns", "1ps"), always=True)
    results = runner.test(hdl_toplevel="adder4", test_module=test_module,
                          extra_env=env or {})
    tests, fails = get_results(results)
    if tests != 1 or fails:
        sys.exit(f"{test_module}: {fails} of {tests} tests failed")


if __name__ == "__main__":
    mode = sys.argv[1]
    if mode == "rtl":
        run([HERE / "adder.v"], HERE / "build" / "rtl_sim", "test_adder")
    else:
        d = HERE / "build" / sys.argv[2]
        sources = [d / "netlist.v", CELLS]
        if mode == "net":
            run(sources, d / "net_sim", "test_adder")
        elif mode == "sfi":
            trials = sys.argv[3] if len(sys.argv) > 3 else "5000"
            run(sources, d / "sfi_sim", "test_sfi",
                {"SFI_OUT": str(d / "sfi.json"), "SFI_TRIALS": trials})
        else:
            sys.exit(__doc__)
