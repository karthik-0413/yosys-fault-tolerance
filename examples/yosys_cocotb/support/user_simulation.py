"""Run one manifest-provided cocotb file against a netlist."""

import argparse
import os
from pathlib import Path
import runpy
import sys


if __name__ == "__main__":
    from .simulation import run_simulation

    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("test_file", type=Path)
    parser.add_argument("--top", required=True)
    parser.add_argument("--build-dir", type=Path, required=True)
    parser.add_argument("--cell-library", type=Path, action="append", default=[])
    args = parser.parse_args()

    os.environ["HARDENING_TEST_FILE"] = str(args.test_file)
    includes = tuple(dict.fromkeys(path.parent for path in [args.source, *args.cell_library]))
    run_simulation(args.source, args.build_dir, __spec__.name, hdl_toplevel=args.top,
                   includes=includes, simulation_models=args.cell_library, require_single_test=False)
else:
    # Cocotb imports this module to discover the tests from the selected file.
    test_file = Path(os.environ["HARDENING_TEST_FILE"])
    sys.path.insert(0, str(test_file.parent))
    test_namespace = runpy.run_path(str(test_file), run_name=__name__)
    globals().update({name: value for name, value in test_namespace.items() if not name.startswith("__")})
