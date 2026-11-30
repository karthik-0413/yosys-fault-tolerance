// Majority voter used by the tmr_inst pass. Synthesized to library cells like everything else.
module maj3(input a, b, c, output y);
  assign y = (a & b) | (b & c) | (a & c);
endmodule
