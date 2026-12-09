# Mixed-mitigation benchmark results

Each single-bit trial flips one original data bit, DMR or TMR replica, or ECC check bit. The mixed designs report every detected fault through one sticky `error` output. The last table covers pairs of flips within each SEC-DED word.

## Counter

The counter uses parity on bit 0, SEC-DED on bit 1, DMR on bit 2, and TMR on bit 3. [Counter manifest](../inputs/counter/enabled_counter.mixed.targets.json)

| Fault location | Trials | Wrong outputs | Errors detected |
|---|---:|---:|---:|
| Parity bit 0 | 16 | 16 | 16 |
| ECC bit 1, original | 16 | 0 | 16 |
| ECC check bits | 48 | 0 | 48 |
| DMR bit 2, original | 16 | 16 | 16 |
| DMR bit 2, replica | 16 | 0 | 16 |
| TMR bit 3, original | 16 | 0 | 16 |
| TMR bit 3, replica 1 | 16 | 0 | 16 |
| TMR bit 3, replica 2 | 16 | 0 | 16 |
| **Total** | **160** | **32** | **160** |

cocotb ran the sweep at all 16 starting counts and checked that `error` stayed high through a later write and cleared on reset. EQY proved equivalence for all four count bits. CMOS cell area increased from 145 to 546, and the number of mapped flip-flops increased from 4 to 15.

## Registered adder

The registered adder uses parity on sum bits 0 and 1, DMR on bit 2, TMR on bit 3, and SEC-DED on bit 4. [Adder manifest](../inputs/adder/adder.mixed.targets.json)

| Fault location | Trials | Wrong outputs | Errors detected |
|---|---:|---:|---:|
| Parity bits 0 and 1 | 62 | 62 | 62 |
| DMR bit 2, original | 31 | 31 | 31 |
| DMR bit 2, replica | 31 | 0 | 31 |
| TMR bit 3, original | 31 | 0 | 31 |
| TMR bit 3, replica 1 | 31 | 0 | 31 |
| TMR bit 3, replica 2 | 31 | 0 | 31 |
| ECC bit 4, original | 31 | 0 | 31 |
| ECC check bits | 93 | 0 | 93 |
| **Total** | **341** | **93** | **341** |

The baseline and hardened adder passed all 256 operand pairs, and EQY proved equivalence for all five sum bits. CMOS cell area increased from 309 to 733, and the number of mapped flip-flops increased from 5 to 16.

## MAC and FSM

The MAC uses parity on accumulator bits 0–1, SEC-DED on bits 2–3, DMR on bits 4–5, and TMR on bits 6–7. The two-bit FSM uses SEC-DED on state bit 0 and TMR on state bit 1. [MAC manifest](../inputs/mac/mac.mixed.targets.json) · [FSM manifest](../inputs/fsm/job_fsm.mixed.targets.json)

| Benchmark | Trials | Wrong outputs | Errors detected | Baseline cell area | Hardened cell area |
|---|---:|---:|---:|---:|---:|
| MAC | 4608 | 1024 | 4608 | 1138 | 1839 |
| FSM | 28 | 0 | 28 | 114 | 386 |

Every single-bit fault in an ECC data bit or check bit preserved the expected outputs. The wrong outputs in the single-bit sweeps came from parity-protected originals and original DMR bits. EQY proved equivalence for all eight accumulator bits and for the FSM's `state`, `busy`, and `done` outputs.

## Double-bit faults within ECC words

At every starting value, cocotb flipped every pair of data or check bits within the ECC word. All pairs raised `error`. The output stayed correct when both flips hit check bits. Pairs that included a data bit left a wrong output.

| Benchmark | ECC data bits | ECC check bits | Trials | Wrong outputs | Errors detected |
|---|---:|---:|---:|---:|---:|
| Counter | 1 | 3 | 96 | 48 | 96 |
| Adder | 1 | 3 | 186 | 93 | 186 |
| MAC | 2 | 4 | 3840 | 2304 | 3840 |
| FSM | 1 | 3 | 24 | 12 | 24 |

See the [command list](../docs/commands.md) to reproduce the benchmark.
