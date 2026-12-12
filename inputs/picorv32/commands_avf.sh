#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."

export PATH="$PWD/build/tools/oss-cad-suite/bin:$PATH"
export PYTHONDONTWRITEBYTECODE=1
export PICORV32_AVF_DIR="$PWD/build/picorv32-avf"
export TMPDIR="$PICORV32_AVF_DIR/tmp"
mkdir -p "$TMPDIR"
python="${VIRTUAL_ENV:-$PWD/build/yosys_cocotb/venv}/bin/python"
if [ ! -x "$python" ]; then
    python=$(command -v python3)
fi

exec "$python" -m examples.yosys_cocotb.support.user_simulation \
    "$PWD/inputs/picorv32/picorv32.v" "$PWD/inputs/picorv32/test_picorv32.py" \
    --top picorv32 --build-dir "$PICORV32_AVF_DIR/sim" \
    --cell-library "$PWD/inputs/cells/cmos_cells.v"
