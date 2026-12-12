# Select hardening targets in the input netlist

## Context

A designer supplies a Verilog netlist and identifies the flip-flops to harden. The original RTL may be unavailable.

## Decision

The flow reads the designer's Verilog netlist, JSON target selection, and matching Liberty library from the top-level `inputs/` directory. Each selector must resolve to a flip-flop in that netlist. The flow rejects selections of combinational logic or other objects and does not trace upstream to infer a target. See the [mapped-netlist requirements](0003-harden-mapped-netlists.md).

Each selector is an array of names starting at the top module. All names except the last identify submodule instances. The last name identifies a flip-flop in the module reached by following those instances. For example, `["u_counter_a", "_38_"]` selects `_38_` inside `u_counter_a`. A one-name selector such as `["_38_"]` selects a flip-flop directly under the top.

If multiple instances share a module definition, hardening creates a specialized copy for each instance on a selected path. The top-level reset is passed down to clear each affected instance's sticky flag. Those flags feed the top-level `error` output. An ECC word must stay within one instance, and parity groups are formed within each instance.

For a flattened input, use the exact flip-flop name as one array element. For example, Yosys names the flattened counter flip-flop `u_counter_a._38_`, so its selector is `["u_counter_a._38_"]`. The dot is part of the name.

## Consequences

- When the flow flattens or transforms the netlist, it must retain the identity of the selected objects or resolve the selection before their names or hierarchy change.
- EQY compares the mapped input against the hardened netlist. The benchmarks also provide an optional RTL-to-hardened check when source RTL is available. See the [verification commands](../commands.md).
- The pass currently accepts single-bit mapped D flip-flops with unconditional clocked updates.
