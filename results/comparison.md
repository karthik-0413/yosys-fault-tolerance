# Fault mitigation benchmark comparison

Parity, dual modular redundancy (DMR), triple modular redundancy (TMR), and single-error correction, double-error detection (SEC-DED ECC) were evaluated on a mapped 4-bit counter, a registered 4-bit adder, a MAC with two 4-bit operands and an 8-bit accumulator, and a four-state job controller. EQY proved that each hardened netlist preserves the original outputs of its RTL and mapped input in fault-free operation.

## Single-bit faults in the original data flip-flops

Each technique used the same trials for this comparison. cocotb flipped each original data flip-flop once at every reachable stored value, then checked the output and the sticky `error` flag at the next clock edge. The counter has 16 reachable values across four bits, the adder has 31 sums across five bits, the MAC has 256 accumulator values across eight bits, and the FSM has four states across two bits. Area is the mapped cell area reported by Yosys using the shared CMOS Liberty file.

| Benchmark | Mitigation | Cell area | Area increase | Wrong outputs | Errors detected |
|---|---|---:|---:|---:|---:|
| Counter | Baseline | 145 | — | 64/64 | — |
| Counter | Parity | 312 | 115.2% | 64/64 | 64/64 |
| Counter | DMR | 318 | 119.3% | 64/64 | 64/64 |
| Counter | TMR | 493 | 240.0% | 0/64 | 64/64 |
| Counter | SEC-DED ECC | 712 | 391.0% | 0/64 | 64/64 |
| Adder | Baseline | 309 | — | 155/155 | — |
| Adder | Parity | 525 | 69.9% | 155/155 | 155/155 |
| Adder | DMR | 525 | 69.9% | 155/155 | 155/155 |
| Adder | TMR | 734 | 137.5% | 0/155 | 155/155 |
| Adder | SEC-DED ECC | 1034 | 234.6% | 0/155 | 155/155 |
| MAC | Baseline | 1138 | — | 2048/2048 | — |
| MAC | Parity | 1487 | 30.7% | 2048/2048 | 2048/2048 |
| MAC | DMR | 1468 | 29.0% | 2048/2048 | 2048/2048 |
| MAC | TMR | 1837 | 61.4% | 0/2048 | 2048/2048 |
| MAC | SEC-DED ECC | 2313 | 103.3% | 0/2048 | 2048/2048 |
| FSM | Baseline | 114 | — | 8/8 | — |
| FSM | Parity | 203 | 78.1% | 8/8 | 8/8 |
| FSM | DMR | 213 | 86.8% | 8/8 | 8/8 |
| FSM | TMR | 281 | 146.5% | 0/8 | 8/8 |
| FSM | SEC-DED ECC | 451 | 295.6% | 0/8 | 8/8 |

Parity had the lowest measured area on the counter and FSM and tied with DMR on the adder. DMR had the lowest measured area on the MAC. TMR and SEC-DED ECC kept the outputs correct in every single-bit trial. TMR used less cell area than ECC on all four benchmarks.

## Single-bit faults in added storage

The sweeps also covered replica flip-flops and ECC check bits where listed. In DMR, an upset in the original flip-flop changed the output, and an upset confined to its replica left the output correct. Both locations raised `error`.

| Benchmark | DMR replica faults | TMR replica faults | ECC check-bit faults |
|---|---:|---:|---:|
| Counter | 64 | 128 | 64 |
| Adder | 155 | 310 | 155 |
| MAC | 2048 | 4096 | 1280 |
| FSM | 8 | 16 | 16 |

Every trial in this table raised `error` and kept the original outputs correct.

## SEC-DED double-bit faults

cocotb flipped every pair of data or check bits at every reachable stored value. ECC detected every pair. The wrong-output counts show how often the observed data was corrupted despite the flag being raised.

| Benchmark | Wrong outputs | Errors detected |
|---|---:|---:|
| Counter | 352/448 | 448/448 |
| Adder | 1085/1395 | 1395/1395 |
| MAC | 17408/19968 | 19968/19968 |
| FSM | 36/60 | 60/60 |

## MAC setup

The [MAC RTL](../examples/yosys_cocotb/rtl/mac.sv) adds the product of two unsigned 4-bit operands to an 8-bit accumulator, wrapping at 256. The [mapped input](../inputs/mac/mac.v) was generated using Yosys `synth -top mac -noabc`, `dfflibmap`, and `abc` with the shared CMOS library. The selected eight flip-flops drive `acc[7:0]`. Parity uses two groups of five and three bits. ECC uses a single word with five check bits. The hardened variants have 344, 320, 387, and 551 mapped cells respectively for parity, DMR, TMR, and ECC. The input has 266 mapped cells.

## FSM setup

The [FSM RTL](../examples/yosys_cocotb/rtl/job_fsm.sv) models a controller with idle, issue, wait, and done states. Its [mapped input](../inputs/fsm/job_fsm.v) has two state flip-flops and 23 mapped cells. The hardened variants have 39, 38, 48, and 93 mapped cells for parity, DMR, TMR, and ECC respectively. Cocotb checked all 32 state and input combinations. EQY proved `state`, `busy`, and `done` together so shared next-state and status logic stayed in one proof partition.

Individual reports and reproduction steps are available in [parity](parity.md), [DMR](dmr.md), [TMR](tmr.md), [SEC-DED ECC](ecc.md), and the [command list](../docs/commands.md).

See also the [mixed-mitigation results](mixed.md) and the [hierarchical and flattened netlist results](hierarchy.md).
