#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1

library_dir=examples/yosys_cocotb/yosys_cells
liberty=$library_dir/cmos_cells.lib

mkdir -p build/yosys_demo
export TMPDIR="$PWD/build/yosys_demo"
python3.11 -m venv build/yosys_cocotb/venv
python=build/yosys_cocotb/venv/bin/python
"$python" -m pip --disable-pip-version-check --no-cache-dir install cocotb==2.0.1

"$python" examples/yosys_cocotb/test_enabled_counter.py \
    examples/yosys_cocotb/enabled_counter.sv --build-dir build/yosys_demo/rtl_sim

# clean - removes leftover wire/cells
yosys -p "
    read_liberty -lib \"$liberty\"
    read_verilog -sv examples/yosys_cocotb/enabled_counter.sv
    synth -top enabled_counter -noabc
    dfflibmap -liberty \"$liberty\"
    abc -liberty \"$liberty\"
    clean
    check -assert -mapped
    stat -liberty \"$liberty\"
    write_json build/yosys_demo/enabled_counter_netlist.json
    write_verilog -noattr -noexpr build/yosys_demo/enabled_counter_netlist.v
"

"$python" examples/yosys_cocotb/test_enabled_counter.py \
    build/yosys_demo/enabled_counter_netlist.v --build-dir build/yosys_demo/netlist_sim \
    --cell-library examples/yosys_cocotb/yosys_cells/cmos_cells.v
