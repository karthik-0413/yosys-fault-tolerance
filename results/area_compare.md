## Area Overhead for Protecting One Flip-Flop

We ran each mitigation technique separately on four designs, for 16 runs total. Each run protected only bit 0 of the design’s state or output register. The table shows the hardened cell area and the percentage increase over the original design.

| Design | Protected bit | Baseline area | Parity | DMR | TMR | SEC-DED ECC |
|---|---|---:|---:|---:|---:|---:|
| FSM | `state[0]` | 114 | 176 (+54.4%) | 176 (+54.4%) | 210 (+84.2%) | 253 (+121.9%) |
| Counter | `count[0]` | 145 | 207 (+42.8%) | 207 (+42.8%) | 241 (+66.2%) | 284 (+95.9%) |
| Adder | `sum[0]` | 309 | 371 (+20.1%) | 371 (+20.1%) | 405 (+31.1%) | 448 (+45.0%) |
| MAC | `acc[0]` | 1,138 | 1,200 (+5.4%) | 1,200 (+5.4%) | 1,234 (+8.4%) | 1,277 (+12.2%) |

For the flip-flops tested, each technique added the same area across all four designs. Parity and DMR each added 62 cell area units, TMR added 96, and SEC-DED ECC added 139. Since each technique added the same area, its percentage overhead fell as the baseline area increased.

All 16 runs passed netlist elaboration.