# PicoRV32 mixed hardening example

This example uses the native-memory RV32I core with counters disabled and a single-read-port register file. The manifest protects five flip-flops in the supplied mapped netlist.

| Mitigation | Signal | Mapped DFF |
| --- | --- | --- |
| Parity | `trap` | `_23436_` |
| DMR | `reg_next_pc[2]` | `_23375_` |
| ECC | `mem_state[1:0]` | `_23316_`, `_23317_` |
| TMR | `mem_valid` | `_23349_` |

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
rg -B 3 '\.Q\((trap|reg_next_pc\[2\]|mem_state\[[01]\]|mem_valid)\)' build/picorv32-synthesis/picorv32.v
```
