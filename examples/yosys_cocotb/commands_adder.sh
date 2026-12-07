#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
export PYTHONDONTWRITEBYTECODE=1

example=examples/yosys_cocotb
liberty=$example/yosys_cells/cmos_cells.lib
build=build/yosys_adder
plugin=$build/tmr.so
venv=build/yosys_cocotb/venv
python=$venv/bin/python

mkdir -p "$build/rtl"
export TMPDIR="$PWD/$build"
if [ ! -x "$python" ]; then
    python3.11 -m venv "$venv"
fi
"$python" -m pip --disable-pip-version-check --no-cache-dir install cocotb==2.0.1

run_simulation() {
    setup=$1
    log="$build/$setup/sim.log"
    if ! "$python" "$example/test_adder.py" "$setup" > "$log" 2>&1; then
        cat "$log"
        return 1
    fi
    printf '\n%s\n' "$setup"
    grep -E 'Checked all|Wrong outputs after injection|TESTS=' "$log"
}

run_simulation rtl
yosys-config --build "$plugin" tmr.cc

for setup in baseline before_synth after_coarse after_fine; do
    run_dir="$build/$setup"
    mkdir -p "$run_dir"
    cell_checks='select -assert-count 3 adder/t:adder_tmr_lane'
    case $setup in
        baseline)
            flow='synth -top adder -noabc'
            cell_checks='select -assert-count 0 adder/t:adder_tmr_lane'
            ;;
        before_synth)
            flow="hierarchy -check -top adder;
                tmr adder;
                show -format svg -viewer none -prefix $run_dir/adder_tmr adder;
                synth -top adder -noabc"
            ;;
        after_coarse)
            flow="synth -top adder -noabc -run begin:fine;
                tmr adder;
                show -format svg -viewer none -prefix $run_dir/adder_tmr adder;
                synth -top adder -noabc -run fine:"
            ;;
        after_fine)
            flow="synth -top adder -noabc -run begin:check;
                tmr adder;
                show -format svg -viewer none -prefix $run_dir/adder_tmr adder;
                techmap adder;
                opt -fast adder;
                synth -top adder -noabc -run check:"
            ;;
    esac

    yosys -Q -q -l "$run_dir/synth.log" -m "$plugin" -p "
        read_liberty -lib \"$liberty\"
        read_verilog -sv \"$example/adder.sv\"
        $flow
        dfflibmap -liberty \"$liberty\"
        abc -liberty \"$liberty\"
        clean
        check -assert -mapped
        $cell_checks
        stat -hierarchy -liberty \"$liberty\"
        write_json \"$run_dir/adder_netlist.json\"
        write_verilog -noattr -noexpr \"$run_dir/adder_netlist.v\"
    "
    run_simulation "$setup"
done
