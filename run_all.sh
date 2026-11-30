#!/bin/bash
# Full flow: build pass -> RTL test -> for each config: synth, netlist test, SFI -> compare
set -e
yosys-config --build tmr_inst.so tmr_inst.cc
python3 run.py rtl

for cfg in "base" "tmr_fa0 fa0" "tmr_fa1 fa1" "tmr_fa2 fa2" "tmr_fa3 fa3" "tmr_all fa0 fa1 fa2 fa3"; do
  set -- $cfg
  ./synth.sh "$@"
  python3 run.py net "$1"
  python3 run.py sfi "$1"
done

python3 compare.py
