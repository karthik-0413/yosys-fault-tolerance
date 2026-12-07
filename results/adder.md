# TMR results for the 4-bit registered adder

The adder takes two 4-bit unsigned inputs and stores the 5-bit sum. The
RTL and all four mapped netlists passed the normal test for all 256 input pairs.

| Configuration | Flip-flops | Total cells | Area | Bit flips that caused a wrong output |
|---|---:|---:|---:|---:|
| Without TMR | 5 | 65 | 318 | 155 / 155 |
| TMR before `synth` | 15 | 220 | 1049 | 0 / 465 |
| TMR after `coarse` | 15 | 220 | 1049 | 0 / 465 |
| TMR after `fine` | 15 | 220 | 1049 | 0 / 465 |

Both baseline and TMR fault injection ran on the synthesized netlists.
The test flipped each of the five stored sum bits at each reachable sum
from 0 through 30. In the TMR runs, it repeated the trial on each of the
three copies and checked that the bad copy changed while the final output
stayed correct.

All three TMR insertion points had the same measured results. In each
TMR netlist, 195 cells were inside the three adder copies and 25
were in the voter.
