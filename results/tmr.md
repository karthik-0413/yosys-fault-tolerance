# Selective TMR benchmark results

## Area

| Benchmark | Configuration | Flip-flops | Total cells | Cell area | Area increase |
|---|---|---:|---:|---:|---:|
| 4-bit enabled counter | Mapped input | 4 | 23 | 145 | |
| 4-bit enabled counter | TMR with sticky error | 13 | 81 | 493 | 240.0% |
| 4-bit registered adder | Mapped input | 5 | 63 | 309 | |
| 4-bit registered adder | TMR with sticky error | 16 | 134 | 734 | 137.5% |

Yosys mapped the added logic to `inputs/cells/cmos_cells.lib` and reported area using the same method as the [parity](parity.md) and [DMR](dmr.md) benchmarks. TMR adds two replicas per selected flip-flop and one sticky error flip-flop for the shared clock in each benchmark.

## Single-bit fault sweep

| Benchmark | Configuration | Fault location | Trials | Wrong outputs | Errors detected |
|---|---|---|---:|---:|---:|
| 4-bit enabled counter | Mapped input | Original | 64 | 64 | — |
| 4-bit enabled counter | TMR | Original | 64 | 0 | 64 |
| 4-bit enabled counter | TMR | Replica 1 | 64 | 0 | 64 |
| 4-bit enabled counter | TMR | Replica 2 | 64 | 0 | 64 |
| 4-bit registered adder | Mapped input | Original | 155 | 155 | — |
| 4-bit registered adder | TMR | Original | 155 | 0 | 155 |
| 4-bit registered adder | TMR | Replica 1 | 155 | 0 | 155 |
| 4-bit registered adder | TMR | Replica 2 | 155 | 0 | 155 |

cocotb flipped each data bit at each reachable stored value. The vote kept the output correct, including during the next counter update. Every sampled disagreement set `error`, which stayed high through later writes and cleared on reset.

EQY proved that the TMR netlists preserve `count` and `sum` in fault-free operation. See the [command list](../docs/commands.md) to reproduce the benchmarks.
