# DMR benchmark results

## Area

| Benchmark | Configuration | Flip-flops | Total cells | Cell area | Area increase |
|---|---|---:|---:|---:|---:|
| 4-bit enabled counter | Mapped input | 4 | 23 | 145 | |
| 4-bit enabled counter | DMR with sticky error | 9 | 50 | 318 | 119.3% |
| 4-bit registered adder | Mapped input | 5 | 63 | 309 | |
| 4-bit registered adder | DMR with sticky error | 11 | 98 | 525 | 69.9% |

Yosys mapped the added logic to `inputs/cells/cmos_cells.lib` and reported area using the same method as the [parity benchmark](parity.md). Each DMR netlist adds one replica per selected flip-flop and one sticky error flip-flop for the shared clock.

## Single-bit fault sweep

| Benchmark | Configuration | Fault location | Trials | Wrong outputs | Errors detected |
|---|---|---|---:|---:|---:|
| 4-bit enabled counter | Mapped input | Original | 64 | 64 | — |
| 4-bit enabled counter | DMR | Original | 64 | 64 | 64 |
| 4-bit enabled counter | DMR | Replica | 64 | 0 | 64 |
| 4-bit registered adder | Mapped input | Original | 155 | 155 | — |
| 4-bit registered adder | DMR | Original | 155 | 155 | 155 |
| 4-bit registered adder | DMR | Replica | 155 | 0 | 155 |

cocotb flipped each data bit once at each reachable stored value. The original flip-flops drive the design outputs. The test sampled faults at the next clock edge while holding the design, then checked that later writes left `error` set and reset cleared it.

EQY proved that the DMR netlists preserve the mapped inputs' `count` and `sum` outputs in fault-free operation. See the [command list](../docs/commands.md) to reproduce the benchmarks.
