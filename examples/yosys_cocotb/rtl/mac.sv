module mac (
    input  logic       clk,
    input  logic       reset,
    input  logic       enable,
    input  logic [3:0] a,
    input  logic [3:0] b,
    output logic [7:0] acc
);
    logic [7:0] product;
    assign product = a * b;

    always_ff @(posedge clk) begin
        if (reset)
            acc <= 8'd0;
        else if (enable)
            acc <= acc + product;
    end
endmodule
