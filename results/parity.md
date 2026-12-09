# Parity benchmark results

## Area

| Benchmark | Configuration | Flip-flops | Total cells | Cell area | Area increase |
|---|---|---:|---:|---:|---:|
| 4-bit enabled counter | Mapped input | 4 | 23 | 145 | |
| 4-bit enabled counter | Parity with sticky error | 6 | 60 | 312 | 115.2% |
| 4-bit registered adder | Mapped input | 5 | 63 | 309 | |
| 4-bit registered adder | Parity with sticky error | 7 | 113 | 525 | 69.9% |

Both designs use one parity group. Hardening adds one flip-flop to store parity and one to hold the sticky error flag.

Area is reported in the units of `inputs/cells/cmos_cells.lib`. The baseline is the mapped input netlist for each benchmark. To measure the hardened netlist, Yosys ran `proc`, `techmap`, `dfflibmap -liberty inputs/cells/cmos_cells.lib`, `abc -liberty inputs/cells/cmos_cells.lib`, and `clean`. Both versions passed `check -assert -mapped` before measurement with `stat -json -liberty inputs/cells/cmos_cells.lib`.

## Single-bit fault sweep

| Benchmark | Configuration | Trials | Wrong outputs | Errors detected |
|---|---|---:|---:|---:|
| 4-bit enabled counter | Mapped input | 64 | 64 | — |
| 4-bit enabled counter | Parity with sticky error | 64 | 64 | 64 |
| 4-bit registered adder | Mapped input | 155 | 155 | — |
| 4-bit registered adder | Parity with sticky error | 155 | 155 | 155 |

cocotb flipped each original data flip-flop once at each reachable stored value in both versions. It sampled the output and, for hardened designs, the sticky `error` flag after the next clock edge with the design held. Later writes left `error` set, and reset cleared it. The parity commands in [the command list](../docs/commands.md) run these sweeps.
