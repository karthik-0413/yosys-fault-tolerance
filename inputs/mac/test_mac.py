from examples.yosys_cocotb.tests import test_mac as mac_tests
from examples.yosys_cocotb.tests.benchmark_adapter import benchmark_test


test_mac = benchmark_test(mac_tests.checks_accumulation_and_single_bit_upsets, env_prefix="MAC")
