#!/bin/sh
set -eu
cd "$(dirname "$0")/../../.."
export PYTHONDONTWRITEBYTECODE=1

example_dir=examples/yosys_cocotb
library_dir=inputs/cells
liberty=$library_dir/cmos_cells.lib
output_dir=build/yosys_tmr
visuals=$output_dir/visuals
netlist=$output_dir/enabled_counter_tmr_netlist
python="${VIRTUAL_ENV:-$PWD/build/yosys_cocotb/venv}/bin/python"

mkdir -p "$visuals"
export TMPDIR="$PWD/$output_dir"
export PATH="$PWD/build/tools/oss-cad-suite/bin:$PATH"
mitigation_plugin=$(sh yosys-passes/mitigation_plugin.sh)

yosys -l "$output_dir/synth.log" -m "$mitigation_plugin" -p "
    read_liberty -lib \"$liberty\"
    read_verilog -sv \"$example_dir/rtl/enabled_counter.sv\"
    hierarchy -check -top enabled_counter
    show -format svg -viewer none -stretch -width -prefix $visuals/01-source-rtl enabled_counter
    synth -top enabled_counter -noabc -run begin:check
    show -format svg -viewer none -stretch -width -prefix $visuals/02-before-triplication enabled_counter
    tmr enabled_counter
    show -format svg -viewer none -prefix build/yosys_tmr/enabled_counter_tmr enabled_counter
    show -format svg -viewer none -stretch -width -color royalblue c:lane_* -prefix $visuals/03-three-counter-lanes enabled_counter
    techmap enabled_counter
    opt -fast enabled_counter
    synth -top enabled_counter -noabc -run check:
    dfflibmap -liberty \"$liberty\"
    abc -liberty \"$liberty\"
    clean
    check -assert -mapped
    select -assert-count 3 enabled_counter/t:enabled_counter_tmr_lane
    show -format svg -viewer none -stretch -width -prefix $visuals/04-mapped-wrapper enabled_counter
    show -format svg -viewer none -stretch -width -prefix $visuals/05-mapped-counter-lane enabled_counter_tmr_lane
    stat -hierarchy -liberty \"$liberty\"
    write_json \"$netlist.json\"
    write_verilog -noattr -noexpr \"$netlist.v\"
"

"$python" -m examples.yosys_cocotb.tests.test_enabled_counter \
    "$netlist.v" --build-dir "$output_dir/netlist_sim" \
    --cell-library "$library_dir/cmos_cells.v"

"$python" -m examples.yosys_cocotb.experiments.test_tmr_sfi
