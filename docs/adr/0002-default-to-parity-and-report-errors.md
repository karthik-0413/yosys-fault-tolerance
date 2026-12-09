# Default to parity and report detected errors

## Decision

The designer can specify the mitigation technique for each target entry in the JSON. Supported values are `parity`, `dmr`, `tmr`, and `ecc`. An omitted technique defaults to parity. A single manifest can assign different techniques to different flip-flops. All detectors feed the same sticky top-level `error` output. See the [mixed benchmark examples](../../results/mixed.md).

Within each module instance, the pass groups parity targets by clock and edge, orders them by flip-flop name, and splits them into groups of up to `parity_group_size` bits. The default is five. The run report lists each group so fault-injection results can be traced back to the protected flip-flops.

Each parity group captures a mismatch on its clock edge and holds its error flag high until it samples the active top-level reset on that edge. The top-level `error` output is high whenever any group flag is high. A later write that restores matching parity leaves the captured flag set. Reset the circuit between fault-injection trials to clear the flags.

DMR adds one replica per selected flip-flop, using the same data input and clock edge. The original flip-flop continues to drive its consumers. Disagreements between original and replica are combined by clock and captured by sticky error flags. The group report maps each DMR target to its named replica for fault injection.

TMR adds two replicas per selected flip-flop. The majority vote drives the original net so that outputs and feedback consume the voted bit. A disagreement among the three copies sets the sticky error flag. The group report maps each TMR target to its two replicas for fault injection.

Each entry using ECC defines one explicit SEC-DED word. All data flip-flops in the word share a clock and edge. The pass stores extended Hamming check bits alongside the data, drives the original nets with the corrected data, and sets sticky `error` on a sampled single- or double-bit fault. A detected double-bit fault leaves the data uncorrected. The report lists the data targets and check-bit registers for each word.

## Open decisions

- Which fault and cost criteria would govern automatic technique selection.
