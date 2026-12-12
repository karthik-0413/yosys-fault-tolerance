from examples.yosys_cocotb.tests import test_counter_hardening
from examples.yosys_cocotb.tests.benchmark_adapter import benchmark_test


test_counter = benchmark_test(test_counter_hardening.detects_single_bit_upsets)
