// Yosys pass: tmr_inst [-voter <module>] <instance> [<instance> ...]
// Triplicates the named submodule instance(s). Inputs stay shared; every output
// bit gets its own majority-voter instance driving the original net.
// Run BEFORE synth (needs the voter module still in the design).
// Build: yosys-config --build tmr_inst.so tmr_inst.cc
#include "kernel/yosys.h"

USING_YOSYS_NAMESPACE
PRIVATE_NAMESPACE_BEGIN

struct TmrInstPass : public Pass {
  TmrInstPass() : Pass("tmr_inst", "triplicate submodule instances and vote their outputs") {}

  void help() override {
    log("\n    tmr_inst [-voter <module>] <instance> [<instance> ...]\n\n");
    log("Replaces each named instance X with X_tmr0, X_tmr1, X_tmr2 (shared inputs)\n");
    log("and one voter instance per output bit. Default voter module: maj3 (ports a,b,c,y).\n\n");
  }

  void execute(std::vector<std::string> args, RTLIL::Design *design) override {
    std::string voter = "maj3";
    size_t argidx;
    for (argidx = 1; argidx < args.size(); argidx++) {
      if (args[argidx] == "-voter" && argidx + 1 < args.size()) { voter = args[++argidx]; continue; }
      break;
    }
    std::vector<std::string> targets(args.begin() + argidx, args.end());
    if (targets.empty())
      log_cmd_error("No instance names given.\n");

    RTLIL::Module *vmod = design->module(RTLIL::escape_id(voter));
    if (!vmod)
      log_cmd_error("Voter module '%s' not found (read voter.v first).\n", voter.c_str());

    for (auto &tname : targets) {
      bool found = false;
      for (auto mod : design->modules()) {
        RTLIL::Cell *cell = mod->cell(RTLIL::escape_id(tname));
        if (!cell) continue;
        found = true;

        RTLIL::Module *sub = design->module(cell->type);
        if (!sub)
          log_cmd_error("Instance '%s' has type %s with no module definition.\n",
                        tname.c_str(), log_id(cell->type));
        log("tmr_inst: %s.%s (%s)\n", log_id(mod), tname.c_str(), log_id(cell->type));

        RTLIL::Cell *copy[3];
        mod->rename(cell, RTLIL::escape_id(tname + "_tmr0"));
        copy[0] = cell;
        copy[1] = mod->addCell(RTLIL::escape_id(tname + "_tmr1"), cell);
        copy[2] = mod->addCell(RTLIL::escape_id(tname + "_tmr2"), cell);

        dict<RTLIL::IdString, RTLIL::SigSpec> conns = cell->connections();
        for (auto &conn : conns) {
          RTLIL::Wire *port = sub->wire(conn.first);
          if (!port || !port->port_output) continue;   // inputs stay shared
          std::string pname = conn.first.str().substr(1);
          int width = GetSize(conn.second);

          RTLIL::Wire *o[3];
          for (int k = 0; k < 3; k++) {
            o[k] = mod->addWire(RTLIL::escape_id(tname + "_tmr" + std::to_string(k) + "_" + pname), width);
            copy[k]->setPort(conn.first, o[k]);
          }
          for (int i = 0; i < width; i++) {
            RTLIL::Cell *v = mod->addCell(
              RTLIL::escape_id(tname + "_vote_" + pname + "_" + std::to_string(i)), vmod->name);
            v->setPort(ID(a), RTLIL::SigBit(o[0], i));
            v->setPort(ID(b), RTLIL::SigBit(o[1], i));
            v->setPort(ID(c), RTLIL::SigBit(o[2], i));
            v->setPort(ID(y), conn.second[i]);
          }
          log("  output %s: %d voter(s)\n", pname.c_str(), width);
        }
      }
      if (!found)
        log_cmd_error("Instance '%s' not found.\n", tname.c_str());
    }
  }
} TmrInstPass;

PRIVATE_NAMESPACE_END
