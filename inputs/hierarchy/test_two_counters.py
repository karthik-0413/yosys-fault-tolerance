import os

from examples.yosys_cocotb.tests.test_hierarchy import selects_one_counter_instance


os.environ["FLATTENED_COUNTERS"] = "0"
