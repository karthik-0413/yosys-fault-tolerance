# PicoRV32 mixed hardening example

This example uses the native-memory RV32I core with counters disabled and a single-read-port register file. The manifest protects the first five flip-flops in the AVF ranking for this workload. Several next-PC bits tied, so the manifest uses bits 5 through 7 from that tie.

| Mitigation | Signal | Mapped DFF |
| --- | --- | --- |
| TMR | `cpu_state[0]` | `_23236_` |
| DMR | `reg_pc[0]` | `_23200_` |
| ECC | `reg_next_pc[6:5]` | `_23378_`, `_23379_` |
| Parity | `reg_next_pc[7]` | `_23380_` |

Run both commands from the repository root with the usual tools and cocotb environment active.

```sh
sh examples/yosys_cocotb/commands_hardening.sh inputs/picorv32 &&
sh examples/eqy/commands_eqy.sh examples/eqy/picorv32.eqy
```

The cocotb test supplies a small program and memory model. The program writes 42 to address `0x40`, reads it back, and writes 43 to address `0x44`. The test injects single-bit faults into the selected flip-flops, their replicas, and the ECC check bits. It requires the CPU to complete both stores after a fault that the mitigation masks. It also tests every pair of bit flips in the ECC word for detection.

The manifest sets `eqy_match_internal` so EQY can use named internal signals shared by the two netlists to split the CPU proof into smaller jobs.

The mapped input `picorv32.v` was generated from the ISC-licensed `picorv32.rtl.v` bundled with OSS CAD Suite 2026-12-07 under `examples/eqy/picorv32/`. The original license is at the top of that source file. The benchmark shares the library and simulation models in `inputs/cells/`.

The commands below reproduce the mapping from the repository root. If you change the Yosys version or CPU parameters, check which DFFs drive the selected signals before using the new netlist with the manifest.

```sh
mkdir -p build/picorv32-synthesis
TMPDIR=build/picorv32-synthesis yosys -Q -p '
  read_verilog inputs/picorv32/picorv32.rtl.v
  hierarchy -check -top picorv32 -chparam ENABLE_COUNTERS 0 -chparam ENABLE_REGS_DUALPORT 0
  synth -top picorv32 -noabc
  dfflibmap -liberty inputs/cells/cmos_cells.lib
  abc -liberty inputs/cells/cmos_cells.lib
  clean
  write_verilog -noattr build/picorv32-synthesis/picorv32.v
'
rg -B 3 '\.Q\((cpu_state\[0\]|reg_pc\[0\]|reg_next_pc\[[567]\])\)' build/picorv32-synthesis/picorv32.v
```

## Rank flip-flops before hardening

Run the AVF sweep from the repository root with the same cocotb environment active.

```sh
sh inputs/picorv32/commands_avf.sh
```

The sweep runs on the original mapped CPU. It takes a clean checkpoint at the start of each program cycle, beginning with cycle 0 when the first instruction request is pending. For each checkpoint it flips one candidate DFF, resumes the program, and records whether the expected stores complete without a trap. A run ends after the second expected store, on an error, or when the CPU repeats the same state with the same memory contents. The candidates are the bits of `x1`, `x2`, and `x3` and all DFFs outside the register file.

- `build/picorv32-avf/avf.csv` ranks DFFs by the fraction of completed injections that caused a failure. The fraction is specific to this program and its cycle range.
- `build/picorv32-avf/trials.csv` records each DFF, cycle, and outcome. A trial is skipped if the bit was still unknown at that cycle. An AVF field is blank when all trials for that DFF were skipped.

For a quick check, run a subset by supplying comma-separated mapped DFF names. Each run replaces the reports in `build/picorv32-avf/`.

```sh
PICORV32_AVF_DFFS=_23349_,_23436_ sh inputs/picorv32/commands_avf.sh
```
