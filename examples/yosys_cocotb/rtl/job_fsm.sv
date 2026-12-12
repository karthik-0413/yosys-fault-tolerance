module job_fsm (
    input  logic       clk,
    input  logic       reset,
    input  logic       enable,
    input  logic       start,
    input  logic       ready,
    output logic [1:0] state,
    output logic       busy,
    output logic       done
);
    localparam logic [1:0] IDLE = 2'd0, ISSUE = 2'd1, WAIT_READY = 2'd2, DONE = 2'd3;

    always_ff @(posedge clk) begin
        if (reset)
            state <= IDLE;
        else if (enable) begin
            case (state)
                IDLE:       if (start) state <= ISSUE;
                ISSUE:      if (ready) state <= WAIT_READY;
                WAIT_READY: if (ready) state <= DONE;
                DONE:       if (start) state <= IDLE;
                default:    state <= IDLE;
            endcase
        end
    end

    assign busy = (state == ISSUE) || (state == WAIT_READY);
    assign done = state == DONE;
endmodule
