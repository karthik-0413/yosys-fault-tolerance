#!/bin/bash
# Usage: ./synth.sh <build_name> [instance ...]
#   ./synth.sh base                 no TMR
#   ./synth.sh tmr_fa0 fa0          TMR on fa0
#   ./synth.sh tmr_all fa0 fa1 fa2 fa3
set -e
NAME=$1; shift
TMR=""
if [ $# -gt 0 ]; then TMR="tmr_inst $*"; fi
mkdir -p build/$NAME

yosys -m ./tmr_inst.so -p "
read_liberty -lib cmos_cells.lib
read_verilog adder.v voter.v
$TMR
synth -top adder4
abc -liberty cmos_cells.lib
clean
check -assert
stat -liberty cmos_cells.lib -top adder4
write_verilog -noattr -noexpr build/$NAME/netlist.v
" | tee build/$NAME/yosys.log
