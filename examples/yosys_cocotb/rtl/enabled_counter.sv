module enabled_counter (
    input  logic       clk,
    input  logic       reset,
    input  logic       enable,
    output logic [3:0] count
);
    always_ff @(posedge clk) begin
        if (reset)
            count <= 4'd0;
        else if (enable)
            count <= count + 4'd1;
    end
endmodule
