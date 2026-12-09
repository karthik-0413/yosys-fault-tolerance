#!/bin/sh
set -eu
export HARDENING_INVOKE_DIR="$PWD"
cd "$(dirname "$0")/../.."

python="${VIRTUAL_ENV:-$PWD/build/yosys_cocotb/venv}/bin/python"
if [ ! -x "$python" ]; then
    if ! python=$(command -v python3); then
        echo 'Install Python 3 or set up the virtual environment in docs/commands.md.' >&2
        exit 1
    fi
fi
export PYTHONDONTWRITEBYTECODE=1
exec "$python" -m examples.yosys_cocotb.hardening "$@"
