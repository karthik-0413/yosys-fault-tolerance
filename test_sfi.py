"""Statistical fault injection on a gate-level netlist.

Each trial: random input vector -> pick a random net in the design -> flip one bit
(force it to the wrong value for 1 ns, i.e. a SET) -> check sum/cout -> release.
Counts how many injections cause a wrong output. Measures; does not assert.
"""
import json
import os
import random

import cocotb
from cocotb.handle import Force, HierarchyObject, Release
from cocotb.triggers import Timer

PRIMARY_INPUTS = {"a", "b", "cin"}


def collect_nets(handle, top=True):
    """Every signal in the hierarchy except the primary inputs."""
    nets = []
    for child in handle:
        if isinstance(child, HierarchyObject):
            nets += collect_nets(child, top=False)
        elif top and child._name in PRIMARY_INPUTS:
            continue
        else:
            nets.append(child)
    return nets


def width_of(net):
    try:
        return len(net)
    except TypeError:
        return 1


@cocotb.test()
async def sfi(dut):
    trials = int(os.environ.get("SFI_TRIALS", "5000"))
    seed = int(os.environ.get("SFI_SEED", "1"))
    out_file = os.environ.get("SFI_OUT", "sfi.json")
    rng = random.Random(seed)

    nets = collect_nets(dut)
    dut._log.info(f"{len(nets)} injectable nets")
    per_net = {n._path: [0, 0] for n in nets}  # [injections, wrong outputs]
    fails = 0

    for _ in range(trials):
        a, b, cin = rng.randrange(16), rng.randrange(16), rng.randrange(2)
        dut.a.value = a
        dut.b.value = b
        dut.cin.value = cin
        await Timer(1, unit="ns")

        net = rng.choice(nets)
        bit = rng.randrange(width_of(net))
        net.value = Force(int(net.value) ^ (1 << bit))
        await Timer(1, unit="ns")
        got = (int(dut.cout.value) << 4) | int(dut.sum.value)
        net.value = Release()
        await Timer(1, unit="ns")

        per_net[net._path][0] += 1
        if got != a + b + cin:
            fails += 1
            per_net[net._path][1] += 1

    rate = fails / trials
    dut._log.info(f"SFI: {fails}/{trials} injections caused a wrong output ({100 * rate:.2f}%)")
    with open(out_file, "w") as f:
        json.dump({"trials": trials, "seed": seed, "nets": len(nets),
                   "fails": fails, "rate": rate, "per_net": per_net}, f, indent=1)
