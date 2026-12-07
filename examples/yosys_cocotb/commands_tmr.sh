#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1

example_dir=examples/yosys_cocotb
library_dir=$example_dir/yosys_cells
liberty=$library_dir/cmos_cells.lib
output_dir=build/yosys_tmr
plugin=$output_dir/tmr.so
netlist=$output_dir/enabled_counter_tmr_netlist
venv=build/yosys_cocotb/venv
python=$venv/bin/python

mkdir -p "$output_dir"
export TMPDIR="$PWD/$output_dir"
yosys-config --build "$plugin" tmr.cc

yosys -l "$output_dir/synth.log" -m "$plugin" -p "
    read_liberty -lib \"$liberty\"
    read_verilog -sv \"$example_dir/enabled_counter.sv\"
    synth -top enabled_counter -noabc -run begin:check
    tmr enabled_counter
    show -format svg -viewer none -prefix build/yosys_tmr/enabled_counter_tmr enabled_counter
    techmap enabled_counter
    opt -fast enabled_counter
    synth -top enabled_counter -noabc -run check:
    dfflibmap -liberty \"$liberty\"
    abc -liberty \"$liberty\"
    clean
    check -assert -mapped
    select -assert-count 3 enabled_counter/t:enabled_counter_tmr_lane
    stat -hierarchy -liberty \"$liberty\"
    write_json \"$netlist.json\"
    write_verilog -noattr -noexpr \"$netlist.v\"
"

if [ ! -x "$python" ]; then
    python3.11 -m venv "$venv"
fi
"$python" -m pip --disable-pip-version-check --no-cache-dir install cocotb==2.0.1
"$python" "$example_dir/test_enabled_counter.py" \
    "$netlist.v" --build-dir "$output_dir/netlist_sim" \
    --cell-library "$library_dir/cmos_cells.v"

"$python" "$example_dir/test_tmr_sfi.py"
