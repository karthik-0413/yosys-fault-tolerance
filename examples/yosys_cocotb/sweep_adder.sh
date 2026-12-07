#!/bin/sh
# Selective TMR sweep on adder.sv:
# protect ONE sum flip-flop at a time, strike every flip-flop,
# and report which bit is the most valuable place for TMR.
# Run from anywhere:  sh examples/yosys_cocotb/sweep_adder.sh
set -eu
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1

example=examples/yosys_cocotb
liberty=$example/yosys_cells/cmos_cells.lib
cells=$example/yosys_cells/cmos_cells.v
build=build/yosys_sweep
venv=build/yosys_cocotb/venv
python=$venv/bin/python

mkdir -p "$build"
export TMPDIR="$PWD/$build"
if [ ! -x "$python" ]; then
    python3.11 -m venv "$venv"
fi
"$python" -m pip --disable-pip-version-check --no-cache-dir install cocotb==2.0.1
yosys-config --build "$build/tmr_ff.so" "$example/tmr_ff.cc"

for setup in none 0 1 2 3 4; do
    run_dir="$build/bit_$setup"
    mkdir -p "$run_dir"
    if [ "$setup" = none ]; then
        tmr=""
    else
        tmr="tmr_ff sum $setup
        abc -liberty $liberty
        clean"
    fi

    yosys -Q -q -l "$run_dir/synth.log" -m "$build/tmr_ff.so" -p "
        read_liberty -lib $liberty
        read_verilog -sv $example/adder.sv
        synth -top adder -noabc
        dfflibmap -liberty $liberty
        abc -liberty $liberty
        clean
        $tmr
        check -assert -mapped
        stat -liberty $liberty
        write_verilog -noattr -noexpr $run_dir/adder_netlist.v
    "

    SWEEP_OUT="$PWD/$run_dir/strikes.json" "$python" -c "
import sys
sys.path.insert(0, '$PWD/$example')
from pathlib import Path
from test_enabled_counter import run_simulation
run_simulation(Path('$run_dir/adder_netlist.v'), Path('$run_dir/sim'),
               'test_sweep', Path('$cells'), hdl_toplevel='adder')
"
done

# Results table + best location
"$python" - "$build" << 'PYEOF'
import json, re, sys
from pathlib import Path

build = Path(sys.argv[1])
rows = []
for name in ["none", "0", "1", "2", "3", "4"]:
    d = build / f"bit_{name}"
    r = json.loads((d / "strikes.json").read_text())
    log = (d / "synth.log").read_text()
    m = (re.findall(r"Chip area for (?:top )?module.*?:\s*([\d.]+)", log)
         or re.findall(r"Number of cells:\s+(\d+)", log)
         or re.findall(r"(\d+)\s+cells\b", log))
    size = float(m[-1]) if m else None
    avg = r["total_error"] / r["strikes"]
    rows.append((name, r, avg, size))

print(f"\n{'TMR on':<10}{'flops':>6}{'strikes':>9}{'wrong':>7}{'wrong %':>9}{'avg error':>11}{'size':>8}")
for name, r, avg, size in rows:
    label = "nothing" if name == "none" else f"sum[{name}]"
    s = f"{size:.0f}" if size is not None else "?"
    print(f"{label:<10}{r['flops']:>6}{r['strikes']:>9}{r['wrong']:>7}"
          f"{100 * r['wrong'] / r['strikes']:>8.1f}%{avg:>11.2f}{s:>8}")

base = rows[0]
if base[3] is not None and all(x[3] is not None for x in rows[1:]):
    def value(x):  # error removed per unit of size added
        return (base[2] - x[2]) / (x[3] - base[3])
    best = max(rows[1:], key=value)
    print(f"\nMost valuable place for TMR: sum[{best[0]}] "
          f"(average error {base[2]:.2f} -> {best[2]:.2f} for +{best[3] - base[3]:.0f} size)")
PYEOF
