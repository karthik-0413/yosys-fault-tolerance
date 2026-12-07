# TMR results for the 4-bit counter

## Synthesis and fault injection

| Configuration | Flip-flops | Total cells | Total Area | Bit flips that caused a wrong output |
|---|---:|---:|---:|---:|
| Without TMR | 4 | 23 | 145 | 64 / 64 |
| TMR before `synth` | 12 | 89 | 511 | 0 / 192 |
| TMR after `coarse` | 12 | 89 | 511 | 0 / 192 |
| TMR after `fine` | 12 | 89 | 511 | 0 / 192 |

All configurations passed the normal counting test.

The baseline fault test flipped each of the four stored bits at each of the
16 possible starting counts in the RTL counter. The TMR test repeated those
trials on each of the three copies in the synthesized netlist, with one bit
flipped at a time.

In every TMR trial, the affected copy counted from the corrupted value.
The other two copies agreed, so the voted output stayed correct.

## Where the 89 cells come from

| Part | Cells |
|---|---:|
| Three counter copies at 23 cells each | 69 |
| Majority voter with 12 NAND, 4 NOR, and 4 NOT gates | 20 |
| **Total** | **89** |

## Takeaway

For this counter, all three TMR insertion points produced the same cell
counts and masked every single-bit fault we tested.