// Yosys pass: tmr_ff <output-wire> <bit>
// Triplicates ONLY the flip-flop that drives one output bit (e.g. "tmr_ff sum 3")
// and adds a majority voter. Everything else in the circuit is left alone.
// Run after the circuit is mapped to cells (after abc), then run abc again to map the voter.
#include "kernel/yosys.h"
#include "kernel/sigtools.h"

USING_YOSYS_NAMESPACE
PRIVATE_NAMESPACE_BEGIN

struct TmrFfPass : public Pass {
  TmrFfPass() : Pass("tmr_ff", "triplicate the flip-flop driving one output bit") {}

  void help() override {
    log("\n    tmr_ff <output-wire> <bit>\n\n");
    log("Finds the DFF cell that drives <output-wire>[<bit>] in the top module,\n");
    log("makes two more copies of it (same inputs), and votes the three outputs.\n\n");
  }

  void execute(std::vector<std::string> args, RTLIL::Design *design) override {
    if (args.size() != 3)
      log_cmd_error("Usage: tmr_ff <output-wire> <bit>\n");

    RTLIL::Module *mod = design->top_module();
    if (!mod)
      log_cmd_error("No top module. Run synth -top first.\n");
    RTLIL::Wire *w = mod->wire(RTLIL::escape_id(args[1]));
    if (!w)
      log_cmd_error("Wire %s not found in %s.\n", args[1].c_str(), log_id(mod));
    int bit = std::stoi(args[2]);
    if (bit < 0 || bit >= w->width)
      log_cmd_error("Bit %d is out of range for %s (width %d).\n", bit, args[1].c_str(), w->width);

    SigMap sigmap(mod);
    RTLIL::SigBit target = sigmap(RTLIL::SigBit(w, bit));

    // Find the flip-flop whose output is this bit.
    RTLIL::Cell *ff = nullptr;
    RTLIL::IdString qport;
    for (auto cell : mod->cells()) {
      if (cell->type != ID(DFF)) continue;
      RTLIL::Module *def = design->module(cell->type);
      if (!def) continue;
      for (auto &conn : cell->connections()) {
        RTLIL::Wire *p = def->wire(conn.first);
        if (!p || !p->port_output) continue;
        for (auto b : sigmap(conn.second))
          if (b == target) { ff = cell; qport = conn.first; }
      }
      if (ff) break;
    }
    if (!ff)
      log_cmd_error("No DFF drives %s[%d].\n", args[1].c_str(), bit);

    std::string base = "tmr_ff_" + args[1] + "_" + args[2];
    RTLIL::SigSpec orig = ff->getPort(qport);

    // Three copies, each with its own output wire. Inputs stay shared.
    RTLIL::Cell *copy[3] = {
      ff,
      mod->addCell(RTLIL::escape_id(base + "_copy1"), ff),
      mod->addCell(RTLIL::escape_id(base + "_copy2"), ff),
    };
    RTLIL::Wire *q[3];
    for (int k = 0; k < 3; k++) {
      q[k] = mod->addWire(RTLIL::escape_id(base + "_q" + std::to_string(k)));
      copy[k]->setPort(qport, q[k]);
      copy[k]->set_bool_attribute(ID::keep);   // stop Yosys merging the copies
    }

    // Voter: out = (q0 & q1) | (q1 & q2) | (q0 & q2), driving the original net.
    RTLIL::Wire *ab = mod->addWire(NEW_ID), *bc = mod->addWire(NEW_ID),
                *ac = mod->addWire(NEW_ID), *t = mod->addWire(NEW_ID);
    mod->addAndGate(NEW_ID, q[0], q[1], ab);
    mod->addAndGate(NEW_ID, q[1], q[2], bc);
    mod->addAndGate(NEW_ID, q[0], q[2], ac);
    mod->addOrGate(NEW_ID, ab, bc, t);
    mod->addOrGate(NEW_ID, t, ac, orig[0]);

    log("tmr_ff: triplicated %s (drives %s[%d]) and added a voter.\n",
        log_id(ff), args[1].c_str(), bit);
  }
} TmrFfPass;

PRIVATE_NAMESPACE_END
