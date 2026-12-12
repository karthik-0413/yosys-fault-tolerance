module adder (
    input  logic       clk,
    input  logic       reset,
    input  logic       enable,
    input  logic [3:0] a,
    input  logic [3:0] b,
    output logic [4:0] sum
);
    always_ff @(posedge clk) begin
        if (reset)
            sum <= 5'd0;
        else if (enable)
            sum <= {1'b0, a} + {1'b0, b};
    end
endmodule
