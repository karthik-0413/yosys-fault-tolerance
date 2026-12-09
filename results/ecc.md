# SEC-DED ECC benchmark results

## Area

| Benchmark | Configuration | Flip-flops | Total cells | Cell area | Area increase |
|---|---|---:|---:|---:|---:|
| 4-bit enabled counter | Mapped input | 4 | 23 | 145 | |
| 4-bit enabled counter | ECC with sticky error | 9 | 154 | 712 | 391.0% |
| 4-bit registered adder | Mapped input | 5 | 63 | 309 | |
| 4-bit registered adder | ECC with sticky error | 11 | 232 | 1034 | 234.6% |

The counter uses four check bits and the adder uses five. Both add one sticky error flip-flop. Area was measured using the same CMOS library and mapping steps as the [parity benchmark](parity.md).

## Single- and double-bit fault sweeps

| Benchmark | Configuration | Bits flipped | Trials | Wrong outputs | Errors detected |
|---|---|---:|---:|---:|---:|
| 4-bit enabled counter | Mapped input | 1 | 64 | 64 | — |
| 4-bit enabled counter | ECC | 1 | 128 | 0 | 128 |
| 4-bit enabled counter | ECC | 2 | 448 | 352 | 448 |
| 4-bit registered adder | Mapped input | 1 | 155 | 155 | — |
| 4-bit registered adder | ECC | 1 | 310 | 0 | 310 |
| 4-bit registered adder | ECC | 2 | 1395 | 1085 | 1395 |

At each reachable data value, cocotb flipped every single bit and every pair of bits in the protected word, including the check bits. It verified single-bit correction, double-bit detection, and that the sampled `error` flag stayed set through a later write and cleared on reset. The mapped inputs supplied the single-bit baseline.

EQY proved that the hardened netlists preserve `count` and `sum` in fault-free operation. See the [command list](../docs/commands.md) to reproduce the benchmarks.
