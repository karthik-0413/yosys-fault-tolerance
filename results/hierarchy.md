# Hierarchical parity benchmark results

The [two-counter manifest](../inputs/hierarchy/two_counters.targets.json) selects `["u_counter_a", "_38_"]`. The C++ pass creates a specialized module for that instance, and `u_counter_b` continues to use the original counter definition.

| Injected fault | Top-level `error` after sampling |
|---|---:|
| `u_counter_a/_38_` | 1 |
| `u_counter_b/_38_` | 0 |
| `u_counter_a/_39_` | 0 |

The baseline and hardened designs passed the cocotb count, hold, wrap, and reset checks. The flagged fault kept `error` high through a later write, and reset cleared it. EQY proved that all eight original output bits across `count_a` and `count_b` are preserved in fault-free operation.

Cell area in the shared CMOS library was 290 for the input and 352 after hardening. See the [command list](../docs/commands.md) to reproduce the benchmark.

## Flattened input

Yosys generated the [flattened benchmark](../inputs/flattened/two_counters.v) from the same two-counter design with `flatten -noscopeinfo`. The [flattened manifest](../inputs/flattened/two_counters.targets.json) selects `["u_counter_a._38_"]` as one cell name. The native pass hardened that cell and the same three cocotb trials produced the same error flags as in the table above. All eight output bits passed EQY. Cell area was 290 before hardening and 352 after hardening.
