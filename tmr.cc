#include "kernel/yosys.h"

#include <array>

USING_YOSYS_NAMESPACE
PRIVATE_NAMESPACE_BEGIN

// For each bit, the voted output is 1 when at least two lanes are 1.
void add_majority_voter(RTLIL::Module *module, RTLIL::Wire *output,
                        const std::array<RTLIL::Wire *, 3> &lanes)
{
    const auto &[a, b, c] = lanes;
    auto *ab = module->addWire(NEW_ID, output->width);
    auto *ac = module->addWire(NEW_ID, output->width);
    auto *bc = module->addWire(NEW_ID, output->width);
    auto *ab_or_ac = module->addWire(NEW_ID, output->width);

    module->addAnd(NEW_ID, a, b, ab);
    module->addAnd(NEW_ID, a, c, ac);
    module->addAnd(NEW_ID, b, c, bc);
    module->addOr(NEW_ID, ab, ac, ab_or_ac);
    module->addOr(NEW_ID, ab_or_ac, bc, output);
}

// In yosys, every command is called a pass (inherited from the Pass class)
struct TmrPass : Pass {
    TmrPass() : Pass("tmr", "triplicate the top module and vote its outputs") {}

    void help() override
    {
        log("\n");
        log("tmr <top-module>\n");
        log("\n");
        log("Wrap that top module with\n");
        log("three replicas that share inputs and vote each output bit.\n");
        log("The wrapper keeps the original top name and ports.\n");
        log("The top must have fixed parameters and no bidirectional ports.\n");
        log("\n");
    }

    void execute(std::vector<std::string> args, RTLIL::Design *design) override
    {
        if (args.size() != 2)
            log_cmd_error("Usage: tmr <top-module>\n");
        if (!design->full_selection())
            log_cmd_error("Run tmr with the whole design selected.\n");

        const auto top_name = RTLIL::escape_id(args[1]);
        auto *lane_module = design->module(top_name);
        if (!lane_module || lane_module->get_blackbox_attribute() || design->top_module() != lane_module)
            log_cmd_error("Run hierarchy -check -top %s before tmr.\n", args[1].c_str());
        if (!lane_module->avail_parameters.empty())
            log_cmd_error("TMR requires a top module without exposed parameters.\n");
        
        // Does design have output to vote
        bool has_output = false;
        for (const auto &name : lane_module->ports) {
            const auto *port = lane_module->wire(name);
            if (port->port_input && port->port_output)
                log_cmd_error("TMR does not support bidirectional ports.\n");
            has_output |= port->port_output;
        }
        if (!has_output)
            log_cmd_error("The top module has no output ports to vote.\n");

        const auto lane_name = top_name + "_tmr_lane";
        if (design->has(lane_name))
            log_cmd_error("Module %s already exists.\n", lane_name.c_str());
        for (auto *module : design->modules())
            for (const auto *cell : module->cells())
                if (cell->type == lane_module->name)
                    log_cmd_error("TMR requires a top module that is not instantiated elsewhere.\n");

        // OG module renamed with *_tmr_lane and new wrapper is made with old top name
            // Wrapper holds three copies and the voter
        design->rename(lane_module, lane_name);
        lane_module->attributes.erase(ID::top);
        auto *wrapper = design->addModule(top_name);
        wrapper->set_bool_attribute(ID::top);

        const std::array<const char *, 3> lane_names = {"\\lane_a", "\\lane_b", "\\lane_c"};
        std::array<RTLIL::Cell *, 3> replicas;
        for (size_t i = 0; i < replicas.size(); ++i) {
            auto *replica = wrapper->addCell(design->twines().add(lane_names[i]), lane_module->name);   // enabled_counter_tmr_lane lane_a ()
            // Preserve all three instances through synthesis and logic mapping. The keep settings tell Yosys to preserve the instances and their module boundaries.
            replica->set_bool_attribute(ID::keep);
            replica->set_bool_attribute(ID::keep_hierarchy);
            replicas[i] = replica;
        }

        for (const auto &name : lane_module->ports) {
            const auto *original = lane_module->wire(name);
            auto *port = wrapper->addWire(name, original->width);
            port->port_id = original->port_id;
            port->port_input = original->port_input;
            port->port_output = original->port_output;
            port->start_offset = original->start_offset;
            port->upto = original->upto;
            port->is_signed = original->is_signed;

            if (port->port_input) {
                for (auto *replica : replicas)
                    replica->setPort(name, port);
            } else {
                std::array<RTLIL::Wire *, 3> lane_outputs;
                for (size_t i = 0; i < replicas.size(); ++i) {
                    lane_outputs[i] = wrapper->addWire(NEW_ID, port->width);
                    replicas[i]->setPort(name, lane_outputs[i]);
                }
                add_majority_voter(wrapper, port, lane_outputs);
            }
        }
        wrapper->fixup_ports();
        log("Triplicated %s into lane_a, lane_b and lane_c.\n", args[1].c_str());
    }
} TmrPass;

PRIVATE_NAMESPACE_END
