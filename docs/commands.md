# Commands

```sh
# Add the local OSS CAD Suite tools to your PATH.
export PATH="$PWD/build/tools/oss-cad-suite/bin:$PATH"

# Create the Python virtual environment.
python3.11 -m venv build/yosys_cocotb/venv

# Activate the virtual environment.
. build/yosys_cocotb/venv/bin/activate

# Install cocotb in the virtual environment.
python -m pip install cocotb==2.0.1

# Add counter parity and sweep 64 faults per netlist.
sh examples/yosys_cocotb/commands_hardening.sh counter parity

# Add adder parity and sweep 155 faults per netlist.
sh examples/yosys_cocotb/commands_hardening.sh adder parity

# Prove that hardening preserves the original outputs of both netlists.
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy

# Add DMR to the counter and sweep faults in both copies.
sh examples/yosys_cocotb/commands_hardening.sh counter dmr

# Add DMR to the adder and sweep faults in both copies.
sh examples/yosys_cocotb/commands_hardening.sh adder dmr

# Prove that DMR preserves the original outputs of both netlists.
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy

# Add TMR to the counter and sweep faults in all three copies.
sh examples/yosys_cocotb/commands_hardening.sh counter tmr

# Add TMR to the adder and sweep faults in all three copies.
sh examples/yosys_cocotb/commands_hardening.sh adder tmr

# Prove that TMR preserves the original outputs of both netlists.
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy

# Add ECC to the counter and check single- and double-bit faults.
sh examples/yosys_cocotb/commands_hardening.sh counter ecc

# Add ECC to the adder and check single- and double-bit faults.
sh examples/yosys_cocotb/commands_hardening.sh adder ecc

# Prove that ECC preserves the original outputs of both netlists.
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy

# Harden one flip-flop inside counter A and verify instance selection.
sh examples/yosys_cocotb/commands_hardening.sh hierarchy parity

# Prove equivalence for both outputs of the two-counter design.
sh examples/eqy/commands_eqy.sh examples/eqy/two_counters.eqy

# Harden the same flip-flop in the flattened two-counter design.
sh examples/yosys_cocotb/commands_hardening.sh flattened parity

# Prove equivalence for both outputs of the flattened design.
sh examples/eqy/commands_eqy.sh examples/eqy/two_counters.eqy

# Sweep the counter with parity, DMR, TMR, and ECC in one netlist.
sh examples/yosys_cocotb/commands_hardening.sh counter mixed

# Prove that mixed hardening preserves the counter output.
sh examples/eqy/commands_eqy.sh examples/eqy/enabled_counter.eqy

# Sweep the adder with parity, DMR, TMR, and ECC in one netlist.
sh examples/yosys_cocotb/commands_hardening.sh adder mixed

# Prove that mixed hardening preserves the adder output.
sh examples/eqy/commands_eqy.sh examples/eqy/adder.eqy

# Sweep the MAC with parity, DMR, TMR, and ECC in one netlist.
sh examples/yosys_cocotb/commands_hardening.sh mac mixed

# Prove that mixed hardening preserves the MAC accumulator.
sh examples/eqy/commands_eqy.sh examples/eqy/mac.eqy

# Sweep the FSM with ECC and TMR in one netlist.
sh examples/yosys_cocotb/commands_hardening.sh fsm mixed

# Prove that mixed hardening preserves the FSM outputs.
sh examples/eqy/commands_eqy.sh examples/eqy/job_fsm.eqy

# Run fault sweeps, area measurement, and equivalence for each MAC technique.
for technique in parity dmr tmr ecc; do
    sh examples/yosys_cocotb/commands_hardening.sh mac "$technique" &&
        sh examples/eqy/commands_eqy.sh examples/eqy/mac.eqy || break
done

# Run fault sweeps, area measurement, and equivalence for each FSM technique.
for technique in parity dmr tmr ecc; do
    sh examples/yosys_cocotb/commands_hardening.sh fsm "$technique" &&
        sh examples/eqy/commands_eqy.sh examples/eqy/job_fsm.eqy || break
done

# Run the fault-injection test on the original counter RTL.
python -m examples.yosys_cocotb.experiments.test_sfi

# Run the separate whole-counter TMR experiment.
sh examples/yosys_cocotb/experiments/commands_tmr.sh

# Run the separate whole-adder TMR experiments.
sh examples/yosys_cocotb/experiments/commands_adder.sh

# Run the separate one-flip-flop-at-a-time adder TMR sweep.
sh examples/yosys_cocotb/experiments/sweep_adder.sh

# Leave the virtual environment.
deactivate
```
