from examples.yosys_cocotb.tests import test_fsm as fsm_tests
from examples.yosys_cocotb.tests.benchmark_adapter import benchmark_test


test_fsm = benchmark_test(fsm_tests.checks_transitions_and_single_bit_upsets, env_prefix="FSM")
