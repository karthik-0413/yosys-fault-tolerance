# Project overview

The project takes a **mapped Verilog netlist** and a **JSON file listing the flip-flops to protect**. A C++ Yosys pass writes a hardened netlist with a sticky `error` output. Cocotb tests normal behavior and injects faults. EQY checks that the original outputs still match in fault-free operation.

```text
Mapped Verilog + target JSON + Liberty file
                    ↓
             C++ hardening pass
                    ↓
        Hardened Verilog with error output
              ↙                  ↘
       Cocotb fault tests      EQY equivalence
```

Start with [commands.md](commands.md) when you want to run something, or the [comparison report](../results/comparison.md) when you want the results.

## The hardening pass and its inputs

| File | What it does |
|---|---|
| [mitigation_passes.cc](../yosys-passes/mitigation_passes.cc) | Registers `harden` for JSON-selected flip-flops, `tmr` for whole-design triplication, and `tmr_ff` for triplicating the flip-flop that drives one output bit. |
| [mitigation_plugin.sh](../yosys-passes/mitigation_plugin.sh) | Builds the shared Yosys plugin at `build/mitigation/mitigation_passes.so`. Run it directly with `sh yosys-passes/mitigation_plugin.sh`. |
| [cmos_cells.lib](../inputs/cells/cmos_cells.lib) | Describes the mapped cells, their pins, and their cell areas. The pass also uses it to find a library XOR when one is available. |
| [cmos_cells.v](../inputs/cells/cmos_cells.v) | Gives cocotb and EQY working Verilog models of the cells used in the mapped netlists. |
| [COPYING](../inputs/cells/COPYING) | Contains the license for the shared cell files. |

Parity uses one check bit for a group. DMR compares an original flip-flop with one copy. TMR uses a majority vote across three copies. SEC-DED ECC corrects one flipped bit and detects two flipped bits in a group. For all four techniques, the sampled `error` flag stays high until reset.

## Benchmark designs and target files

The mapped `.v` files are the starting circuits. The JSON files point to those circuits and describe the reset and the exact flip-flops to protect. A plain `.targets.json` below is the parity setup. The suffixed files select the other techniques on that same input.

| Benchmark | RTL and mapped files | JSON target files |
|---|---|---|
| Counter | [enabled_counter.sv](../examples/yosys_cocotb/rtl/enabled_counter.sv) is the existing counter RTL. [enabled_counter.v](../inputs/counter/enabled_counter.v) is its mapped input. | [Parity](../inputs/counter/enabled_counter.targets.json), [DMR](../inputs/counter/enabled_counter.dmr.targets.json), [TMR](../inputs/counter/enabled_counter.tmr.targets.json), [ECC](../inputs/counter/enabled_counter.ecc.targets.json), and [mixed](../inputs/counter/enabled_counter.mixed.targets.json). The mixed file puts parity, DMR, TMR, and ECC on different bits of one counter. |
| Adder | [adder.sv](../examples/yosys_cocotb/rtl/adder.sv) is the registered adder RTL, updated with reset. [adder.v](../inputs/adder/adder.v) is the mapped adder. | [Parity](../inputs/adder/adder.targets.json), [DMR](../inputs/adder/adder.dmr.targets.json), [TMR](../inputs/adder/adder.tmr.targets.json), and [ECC](../inputs/adder/adder.ecc.targets.json) select the five stored sum bits. The [mixed file](../inputs/adder/adder.mixed.targets.json) assigns parity, DMR, TMR, and ECC to different sum bits. |
| MAC | [mac.sv](../examples/yosys_cocotb/rtl/mac.sv) multiplies two inputs and adds the product to an 8-bit accumulator. [mac.v](../inputs/mac/mac.v) is the mapped MAC. | [Parity](../inputs/mac/mac.targets.json), [DMR](../inputs/mac/mac.dmr.targets.json), [TMR](../inputs/mac/mac.tmr.targets.json), and [ECC](../inputs/mac/mac.ecc.targets.json) select the accumulator bits. The [mixed file](../inputs/mac/mac.mixed.targets.json) assigns parity, DMR, TMR, and ECC to different accumulator bits. |
| FSM | [job_fsm.sv](../examples/yosys_cocotb/rtl/job_fsm.sv) is the four-state controller. [job_fsm.v](../inputs/fsm/job_fsm.v) is the mapped FSM. | [Parity](../inputs/fsm/job_fsm.targets.json), [DMR](../inputs/fsm/job_fsm.dmr.targets.json), [TMR](../inputs/fsm/job_fsm.tmr.targets.json), and [ECC](../inputs/fsm/job_fsm.ecc.targets.json) select the two stored state bits. The [mixed file](../inputs/fsm/job_fsm.mixed.targets.json) uses ECC for one bit and TMR for the other. |
| Hierarchical counters | [two_counters.v](../inputs/hierarchy/two_counters.v) puts two instances of the mapped counter inside one top module. | [two_counters.targets.json](../inputs/hierarchy/two_counters.targets.json) uses the path `["u_counter_a", "_38_"]` to select one flip-flop in counter A. |
| Flattened counters | [two_counters.v](../inputs/flattened/two_counters.v) is the same circuit after Yosys moved both counters' cells into the top module. | [two_counters.targets.json](../inputs/flattened/two_counters.targets.json) selects the same flip-flop by its flattened name, `["u_counter_a._38_"]`. |

## Commands and tests

The [cocotb examples](../examples/yosys_cocotb/) keep the main launcher at the top level. Original designs are in `rtl/`, current benchmarks are in `tests/`, shared Python code is in `support/`, and earlier workflows are in `experiments/`.

| File | What it does |
|---|---|
| [commands_hardening.sh](../examples/yosys_cocotb/commands_hardening.sh) | Starts the hardening driver with a manifest path or a bundled benchmark name. |
| [hardening.py](../examples/yosys_cocotb/hardening.py) | Reads the manifest, runs Yosys and area measurement, and launches the bundled cocotb tests or manifest-driven elaboration checks. |
| [test_enabled_counter.py](../examples/yosys_cocotb/tests/test_enabled_counter.py) | Checks normal counter behavior. |
| [simulation.py](../examples/yosys_cocotb/support/simulation.py) | Runs cocotb with Icarus Verilog and provides shared fault-injection helpers. |
| [test_counter_hardening.py](../examples/yosys_cocotb/tests/test_counter_hardening.py) | Sweeps single-bit faults at every reachable counter value. The same test handles parity, DMR, TMR, and the mixed setup with ECC. |
| [test_adder_hardening.py](../examples/yosys_cocotb/tests/test_adder_hardening.py) | Checks every input pair for the registered adder and sweeps single-bit faults at each reachable sum. |
| [test_mac.py](../examples/yosys_cocotb/tests/test_mac.py) | Checks accumulation, wraparound, and reset, then sweeps single-bit faults across the accumulator. |
| [test_fsm.py](../examples/yosys_cocotb/tests/test_fsm.py) | Checks all state and input combinations, the `busy` and `done` outputs, and single-bit state faults. |
| [test_ecc.py](../examples/yosys_cocotb/tests/test_ecc.py) | Tests all single-bit and double-bit faults across the data and ECC check bits. |
| [test_hierarchy.py](../examples/yosys_cocotb/tests/test_hierarchy.py) | Tests both two-counter inputs and confirms that only the selected flip-flop raises the top-level error flag. |
| [commands_eqy.sh](../examples/eqy/commands_eqy.sh) | Passes the supplied `.eqy` config to EQY and saves the proof under `build/eqy/<config name>/`. |
| [counter.eqy](../examples/eqy/templates/counter.eqy), [adder.eqy](../examples/eqy/templates/adder.eqy), [mac.eqy](../examples/eqy/templates/mac.eqy), [fsm.eqy](../examples/eqy/templates/fsm.eqy) | Tell EQY which files and outputs to compare for each of the four main benchmarks. |
| [hierarchy.eqy](../examples/eqy/templates/hierarchy.eqy), [flattened.eqy](../examples/eqy/templates/flattened.eqy) | Check that both count outputs are preserved in the hierarchical and flattened examples. |

## Results and design decisions

| File | What it does |
|---|---|
| [comparison.md](../results/comparison.md) | Puts area, wrong outputs, and detections for all four techniques and benchmarks into one comparison. |
| [parity.md](../results/parity.md), [dmr.md](../results/dmr.md), [tmr.md](../results/tmr.md), [ecc.md](../results/ecc.md) | Record measured counter and adder results for each technique. The ECC report includes double-bit trials. |
| [hierarchy.md](../results/hierarchy.md), [mixed.md](../results/mixed.md) | Record the hierarchy and flattening checks and the mixed-mitigation results for the counter, adder, MAC, and FSM. |
| [README.md](../README.md) | Introduces the project and links to the main commands and results. |
| [GLOSSARY.md](../GLOSSARY.md) | Defines the input netlist, target selector, and hardening target. |
| [commands.md](commands.md) | Lists the setup, testing, and EQY commands in order. |
| [Target selection decision](adr/0001-select-targets-in-the-input-netlist.md) | Explains how the JSON points to a flip-flop in a flat or hierarchical input. |
| [Mitigation and error decision](adr/0002-default-to-parity-and-report-errors.md) | Records the parity default, how each technique is applied, and how sticky error works. |
| [Mapped input decision](adr/0003-harden-mapped-netlists.md) | Lists the required input files and reset, and explains how the pass preserves existing mapped cells. |

Runs write the new `hardened.v`, target reports, area reports, test logs, and EQY proof files under `build/`. The hardening launcher writes the generated config to `examples/eqy/<top>.eqy`. The measured results we want to keep are in `results/`.

## Earlier TMR experiments and cleanup

We kept the earlier TMR experiments as separate workflows and updated their scripts to use the shared cell library and virtual environment.

- [commands_tmr.sh](../examples/yosys_cocotb/experiments/commands_tmr.sh) and [test_tmr_sfi.py](../examples/yosys_cocotb/experiments/test_tmr_sfi.py) run and test the whole-counter TMR experiment.
- [commands_adder.sh](../examples/yosys_cocotb/experiments/commands_adder.sh) and [test_adder.py](../examples/yosys_cocotb/experiments/test_adder.py) run and test the earlier whole-adder TMR experiments. The test also handles the adder's new reset.
- [sweep_adder.sh](../examples/yosys_cocotb/experiments/sweep_adder.sh) runs the `tmr_ff` pass and [test_sweep.py](../examples/yosys_cocotb/experiments/test_sweep.py) to evaluate protecting one adder flip-flop at a time.

The early `harden_parity.py` prototype and Verilog testbench `enabled_counter_baseline_tb.v` were removed as the C++ pass and cocotb flow took over. Cleanup also removed the old counter demo `commands.sh`, the earlier `commands_counter_baseline.sh` and `commands_adder_parity.sh` launchers, `benchmark_tools.sh`, and the duplicate cell library directory.
