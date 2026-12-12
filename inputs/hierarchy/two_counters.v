`include "../counter/enabled_counter.v"

module two_counters (
    input clk,
    input reset,
    input enable_a,
    input enable_b,
    output [3:0] count_a,
    output [3:0] count_b
);
    enabled_counter u_counter_a (.clk(clk), .reset(reset), .enable(enable_a), .count(count_a));
    enabled_counter u_counter_b (.clk(clk), .reset(reset), .enable(enable_b), .count(count_b));
endmodule
