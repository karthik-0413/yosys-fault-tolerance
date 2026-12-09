# yosys-fault-tolerance

Open-source tooling for automating fault-tolerant digital design with Yosys.

See the [benchmark comparison](results/comparison.md) for cell area and fault results across all four mitigation techniques.

## Harden your own design

Put a mapped Verilog netlist and target JSON under `inputs/`. The manifest names the top module, netlist, Liberty file, reset, and flip-flops to protect. Paths inside the manifest are relative to `inputs/`. You can reuse the bundled cell library if it matches the cells in your netlist. The launcher uses Tcl-enabled Yosys, which is included in OSS CAD Suite. See the [counter manifest](inputs/counter/enabled_counter.tmr.targets.json) for an example.

```sh
sh examples/yosys_cocotb/commands_hardening.sh inputs/my_design/my_design.targets.json
```

The launcher reads the technique from the targets and saves the hardened Verilog, protection report, and area reports under `build/mitigation_runs/`, mirroring the manifest path. If you list files in `simulation_models` and omit `cocotb_test`, the launcher checks that both netlists elaborate with Icarus Verilog. The bundled manifests list their design-specific cocotb tests.

The launcher also generates an EQY config at `examples/eqy/<top>.eqy`. If you run another mitigation for the same top module, this file points to the latest hardened netlist. The config compares the mapped input against `hardened.v` and excludes the added `error` output. It uses the manifest's Verilog cell models when provided and reads the Liberty cell definitions otherwise. Pass the printed config path to the EQY launcher to run the proof:

```sh
sh examples/eqy/commands_eqy.sh examples/eqy/my_top.eqy
```

To run your own cocotb tests before and after hardening, install the test dependencies using the [setup commands](docs/commands.md) and add `cocotb_test` to the manifest. It accepts one Python file path or an array of paths relative to `inputs/`. Each file gets a simulation and log per phase, such as `baseline_cocotb_1.log` and `hardened_cocotb_1.log`. A file passes when at least one test runs and all tests that run pass. The launcher stops before hardening if the baseline tests fail.

```json
"cocotb_test": ["my_design/test_reset.py", "my_design/test_operation.py"]
```

Use the same expected circuit behavior in both phases. Tests that also check the added protection can use `PARITY_BASELINE=1` to identify the original netlist. `HARDENING_REPORT` is empty during the baseline and points to the generated report during the hardened run.

### Export Yosys schematics

Add `--visuals` to a hardening run to save DOT and SVG schematics in its `visuals/` output folder. The snapshots show the original mapped circuit, the added protection logic, and the hardened circuit after technology mapping. For targets in the top module, the run also saves close-ups of the selected flip-flops and protection. Hierarchical runs include the specialized child modules. SVG rendering uses Graphviz `dot`.

```sh
sh examples/yosys_cocotb/commands_hardening.sh counter tmr --visuals
```

The whole-circuit counter experiment writes its schematics under `build/yosys_tmr/visuals/`, including the three-counter wrapper and a mapped counter lane.

## Parity benchmarks

Set up your Python virtual environment using the [command list](docs/commands.md), then run from the repository root:

```sh
sh examples/yosys_cocotb/commands_hardening.sh counter parity
sh examples/yosys_cocotb/commands_hardening.sh adder parity
```

Each command runs the mapped baseline in cocotb, adds parity using the `harden` pass in `yosys-passes/mitigation_passes.cc`, and tests the hardened output with cocotb fault injection. The tests check normal operation, sticky error reporting after a single-bit upset, and clearing `error` on reset.

The commands use your active virtual environment or the project venv in `build/yosys_cocotb/venv`. They use the local OSS CAD Suite when available. Set `CXX` to select a compiler explicitly.

- `inputs/counter/` and `inputs/adder/` contain the mapped netlists and target JSON files. Both benchmarks use the shared Liberty file and Verilog models in `inputs/cells/`.
- `build/counter_benchmark/parity_cpp/` and `build/adder_benchmark/` hold the hardened netlists, parity reports, and cocotb results.
- The flow supports single-bit mapped D flip-flops with unconditional clocked updates. Hold the specified reset active across a clock edge in each protected group. The optional `parity_group_size` field overrides the default of five.

## Formal equivalence with EQY

After running both parity benchmarks:

```sh
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy
```

EQY compares each mapped input netlist with the hardened Verilog produced from it. Both sides use the same mapped cell models. The configs omit `error` from the comparison and prove that hardening preserves `count` and `sum`. EQY uses `make` to run the proof jobs and writes results under `build/eqy/`.

## DMR benchmarks

```sh
sh examples/yosys_cocotb/commands_hardening.sh counter dmr
sh examples/yosys_cocotb/commands_hardening.sh adder dmr
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy
```

Set `"mitigation": "dmr"` on a target entry to add one replica per selected flip-flop. The original flip-flop drives the design output, and a disagreement between copies sets the sticky `error` flag. The same manifest can select parity for other flip-flops. The benchmark reports fault outcomes for original and replica bits separately and writes Liberty area reports next to each hardened netlist.

## TMR experiments

```sh
sh examples/yosys_cocotb/commands_hardening.sh counter tmr
sh examples/yosys_cocotb/commands_hardening.sh adder tmr
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy
```

Set `"mitigation": "tmr"` to add two replicas per selected flip-flop. The majority vote drives the original net, including feedback, and a disagreement sets sticky `error`. cocotb injects faults into all three copies. EQY proves the original outputs with the voted feedback intact.

The whole-design TMR scripts and selective adder sweep are in `examples/yosys_cocotb/experiments/`. Their `tmr` and `tmr_ff` commands are built into the same Yosys plugin as `harden`. Their earlier results are in `results/`.

## SEC-DED ECC benchmarks

```sh
sh examples/yosys_cocotb/commands_hardening.sh counter ecc
sh examples/yosys_cocotb/commands_hardening.sh adder ecc
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy
```

Set `"mitigation": "ecc"` on a target entry to protect its flip-flops as one word. The flip-flops in that entry must share a clock and edge. The pass corrects single-bit faults on the output and feedback paths, and uses sticky `error` to report both single- and double-bit faults. The benchmark sweeps upsets across the data and check bits and writes the area reports under each benchmark's `ecc_cpp` directory.

## Select a flip-flop inside a submodule

The [two-counter manifest](inputs/hierarchy/two_counters.targets.json) selects `["u_counter_a", "_38_"]`. Both counters use the same module definition. The pass creates a specialized version for instance A and routes its error flag to the top-level output. See the [target selection decision](docs/adr/0001-select-targets-in-the-input-netlist.md) for the path rules.

```sh
sh examples/yosys_cocotb/commands_hardening.sh hierarchy parity
sh examples/eqy/commands_eqy.sh examples/eqy/two_counters.eqy
```

cocotb verifies both counters and injects faults into the selected flip-flop, the same flip-flop in instance B, and a neighboring flip-flop in instance A. Only the selected fault should raise `error`. EQY checks that both original counter outputs are preserved.

The [flattened version](inputs/flattened/two_counters.targets.json) selects the same flip-flop by its exact name, `["u_counter_a._38_"]`, and runs the same fault checks.

```sh
sh examples/yosys_cocotb/commands_hardening.sh flattened parity
sh examples/eqy/commands_eqy.sh examples/eqy/two_counters.eqy
```

## Mixed mitigation

The mixed benchmarks choose different protections within each design and test double-bit faults within the ECC words. Each benchmark reports through one sticky `error` output. See the [measured results](results/mixed.md) and the manifests for the [counter](inputs/counter/enabled_counter.mixed.targets.json), [adder](inputs/adder/adder.mixed.targets.json), [MAC](inputs/mac/mac.mixed.targets.json), and [FSM](inputs/fsm/job_fsm.mixed.targets.json).

```sh
sh examples/yosys_cocotb/commands_hardening.sh counter mixed
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy
sh examples/yosys_cocotb/commands_hardening.sh adder mixed
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy
sh examples/yosys_cocotb/commands_hardening.sh mac mixed
sh examples/eqy/commands_eqy.sh examples/eqy/mac.eqy
sh examples/yosys_cocotb/commands_hardening.sh fsm mixed
sh examples/eqy/commands_eqy.sh examples/eqy/job_fsm.eqy
```

## MAC benchmark

The MAC adds the product of two 4-bit inputs to an 8-bit accumulator. The [mapped input](inputs/mac/mac.v) uses the same CMOS library as the counter and adder. To run the fault sweeps, area measurements, and equivalence checks for all four mitigations:

```sh
for technique in parity dmr tmr ecc; do
    sh examples/yosys_cocotb/commands_hardening.sh mac "$technique" &&
        sh examples/eqy/commands_eqy.sh examples/eqy/mac.eqy || break
done
```

Output files are in `build/mac_benchmark/<technique>_cpp/`. See the [benchmark comparison](results/comparison.md) for the results.

## FSM benchmark

The FSM models a four-state job controller with a two-bit state register and `busy` and `done` outputs. cocotb checks all state and input combinations, then injects faults into the state register and the added replica or ECC bits.

```sh
for technique in parity dmr tmr ecc; do
    sh examples/yosys_cocotb/commands_hardening.sh fsm "$technique" &&
        sh examples/eqy/commands_eqy.sh examples/eqy/job_fsm.eqy || break
done
```

## RTL-to-hardened equivalence

To compare the original RTL directly with a hardened netlist, copy the generated EQY config. In the copy, replace the `read_verilog` line under `[gold]` with a line that reads the original RTL. For the FSM, that line is:

```ini
read_verilog -sv examples/yosys_cocotb/rtl/job_fsm.sv
```

Pass the copied config to `commands_eqy.sh`. Use a distinct filename, such as `job_fsm_rtl.eqy`, to write the RTL proof to its own directory.
