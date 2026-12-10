#!/bin/sh
set -eu
cd "$(dirname "$0")"

# The manifest names the mapped netlist, Liberty file, cell models, and test.
export HARDENING_MANIFEST="${HARDENING_MANIFEST:-inputs/picorv32/picorv32.mixed.targets.json}"
# Set this to the manifest's top module when switching designs.
export TOP_MODULE="${TOP_MODULE:-picorv32}"
export PYTHON_BIN="${PYTHON_BIN:-python3.11}"
export VENV_DIR="${VENV_DIR:-${VIRTUAL_ENV:-$PWD/build/yosys_cocotb/venv}}"
export OSS_CAD_SUITE_ARCHIVE="${OSS_CAD_SUITE_ARCHIVE:-$PWD/build/tools/oss-cad-suite.tgz}"
suite_bin="$PWD/build/tools/oss-cad-suite/bin"

printf '%s\n' '1. Set up Python and cocotb'
if [ ! -x "$VENV_DIR/bin/python" ]; then
    "$PYTHON_BIN" -m venv "$VENV_DIR"
fi
. "$VENV_DIR/bin/activate"
python -m pip --disable-pip-version-check install cocotb==2.0.1

printf '%s\n' '2. Set up OSS CAD Suite'
if [ ! -x "$suite_bin/yosys" ] && [ -f "$OSS_CAD_SUITE_ARCHIVE" ]; then
    mkdir -p build/tools
    tar -xzf "$OSS_CAD_SUITE_ARCHIVE" -C build/tools
fi
export PATH="$suite_bin:$PATH"
for tool in yosys yosys-config eqy; do
    if ! command -v "$tool" >/dev/null 2>&1; then
        printf 'Missing %s. Set OSS_CAD_SUITE_ARCHIVE or install OSS CAD Suite under build/tools/.\n' "$tool" >&2
        exit 1
    fi
done
yosys -V

printf '%s\n' '3. Harden and test the netlist'
sh examples/yosys_cocotb/commands_hardening.sh "$HARDENING_MANIFEST"

printf '%s\n' '4. Run equivalence checking'
sh examples/eqy/commands_eqy.sh "examples/eqy/$TOP_MODULE.eqy"
