from examples.yosys_cocotb.tests import test_adder_hardening
from examples.yosys_cocotb.tests.benchmark_adapter import benchmark_test


test_adder = benchmark_test(test_adder_hardening.checks_addition_and_sticky_error, env_prefix="ADDER")
