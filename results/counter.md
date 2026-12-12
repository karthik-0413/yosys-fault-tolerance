# TMR results for the 4-bit counter

## Synthesis and fault injection

| Configuration | Flip-flops | Total cells | Total Area | Bit flips that caused a wrong output |
|---|---:|---:|---:|---:|
| Without TMR | 4 | 23 | 145 | 64 / 64 |
| TMR before `synth` | 12 | 89 | 511 | 0 / 192 |
| TMR after `coarse` | 12 | 89 | 511 | 0 / 192 |
| TMR after `fine` | 12 | 89 | 511 | 0 / 192 |
