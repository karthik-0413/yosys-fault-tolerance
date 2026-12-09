# Harden designer-supplied mapped netlists

## Decision

The flow reads a mapped Verilog netlist, a JSON target selection, and the matching Liberty library from `inputs/`. The JSON identifies the Liberty file. Simulation and simulation-based fault injection also need matching Verilog cell models unless the simulator already provides them.

The input netlist must expose a usable reset input on its top module. The JSON must specify its name and polarity, for example `"reset": { "port": "rst_n", "active_level": 0 }`. `active_level` is `0` for active-low reset and `1` for active-high reset. The flow uses that reset to clear the sticky error flags and rejects netlists without a usable top-level reset.

The hardening flow checks the imported hierarchy, resolves targets, adds mitigation logic, and writes a new netlist. It preserves the existing cell mappings and skips full-design `synth`. Benchmark setup can use `synth` to produce a mapped input from RTL.

## Output

The hardened output preserves the existing mapped cell instances. For XOR operations added by the pass, it uses a matching two-input XOR cell from the supplied Liberty library, with the cell's declared pin names. If the library has no supported XOR cell, the pass emits synthesizable Verilog using the `^` operator. Added storage is emitted as Verilog registers.
