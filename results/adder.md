# TMR results for the 4-bit registered adder

The adder takes two 4-bit unsigned inputs and stores the 5-bit sum.

| Configuration | Flip-flops | Total cells | Area | Bit flips that caused a wrong output |
|---|---:|---:|---:|---:|
| Without TMR | 5 | 65 | 318 | 155 / 155 |
| TMR before `synth` | 15 | 220 | 1049 | 0 / 465 |
| TMR after `coarse` | 15 | 220 | 1049 | 0 / 465 |
| TMR after `fine` | 15 | 220 | 1049 | 0 / 465 |
