module shift_register (
    input  logic       clk,
    input  logic       reset,
    input  logic       enable,
    input  logic       serial_in,
    output logic [5:0] data
);
    always_ff @(posedge clk) begin
        if (reset)
            data <= 6'b0;
        else if (enable)
            data <= {data[4:0], serial_in};
    end
endmodule
