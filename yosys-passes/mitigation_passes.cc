#include "kernel/yosys.h"
#include "kernel/consteval.h"
#include "kernel/sigtools.h"
#include "libs/json11/json11.hpp"

#include <array>
#include <filesystem>
#include <fstream>
#include <iterator>
#include <limits>
#include <memory>
#include <optional>
#include <tuple>

USING_YOSYS_NAMESPACE
PRIVATE_NAMESPACE_BEGIN

using json11::Json;
namespace fs = std::filesystem;

std::string input_path(const fs::path &root, const Json &name, const char *field)
{
    if (!name.is_string() || name.string_value().empty())
        log_cmd_error("The manifest must specify %s.\n", field);

    std::error_code error;
    auto file = fs::canonical(root / name.string_value(), error);
    auto relative = file.lexically_relative(root);
    if (error || relative.empty() || *relative.begin() == ".." || !fs::is_regular_file(file, error))
        log_cmd_error("%s must refer to a file under %s: %s\n",
                      field, root.string().c_str(), name.string_value().c_str());
    return file.string();
}

struct FlipFlopPins {
    std::string clock, data, state;
    bool positive_edge;
};

struct Target {
    std::string name;
    SigBit data, state;
    Cell *original;
    IdString output_pin;
};

struct XorCell {
    std::string type, a, b, y;
};

std::optional<FlipFlopPins> flop_pins(Module *definition)
{
    SigMap canonical(definition);
    dict<SigBit, std::string> inputs, outputs;
    for (auto *wire : definition->wires()) {
        if (wire->width != 1 || wire->port_input == wire->port_output)
            continue;
        auto bit = canonical(SigBit(wire));
        (wire->port_input ? inputs : outputs)[bit] = wire->name.escaped();
    }

    for (auto *cell : definition->cells()) {
        bool positive = cell->type == ID($_DFF_P_);
        if (!positive && cell->type != ID($_DFF_N_))
            continue;
        auto clock = canonical(cell->getPort(ID::C).as_bit());
        auto data = canonical(cell->getPort(ID::D).as_bit());
        auto state = canonical(cell->getPort(ID::Q).as_bit());
        if (inputs.count(clock) && inputs.count(data) && outputs.count(state))
            return FlipFlopPins{inputs.at(clock), inputs.at(data), outputs.at(state), positive};
    }
    return std::nullopt;
}

std::optional<XorCell> find_xor(Design *library)
{
    std::map<std::string, Module *> ordered;
    for (auto *module : library->modules())
        ordered.emplace(module->name.escaped(), module);

    for (const auto &[name, module] : ordered) {
        if (GetSize(module->ports) != 3)
            continue;
        std::vector<Wire *> inputs, outputs;
        for (auto port : module->ports) {
            auto *wire = module->wire(port);
            if (wire->width == 1 && wire->port_input != wire->port_output)
                (wire->port_input ? inputs : outputs).push_back(wire);
        }
        if (inputs.size() != 2 || outputs.size() != 1)
            continue;

        ConstEval evaluator(module);
        bool matches = true;
        for (int values = 0; values < 4; ++values) {
            evaluator.clear();
            evaluator.set(inputs[0], Const(values >> 1, 1));
            evaluator.set(inputs[1], Const(values & 1, 1));
            SigSpec result(outputs[0]);
            if (!evaluator.eval(result) || !result.is_fully_def() ||
                result.as_bool() != ((values == 1) || (values == 2))) {
                matches = false;
                break;
            }
        }
        if (matches)
            return XorCell{name, inputs[0]->name.escaped(), inputs[1]->name.escaped(), outputs[0]->name.escaped()};
    }
    return std::nullopt;
}

SigBit add_xor(Module *module, const std::optional<XorCell> &mapped, SigBit a, SigBit b)
{
    auto *output = module->addWire(NEW_ID);
    if (mapped) {
        auto *cell = module->addCell(NEW_ID, mapped->type);
        cell->setPort(mapped->a, a);
        cell->setPort(mapped->b, b);
        cell->setPort(mapped->y, output);
    } else {
        module->addXor(NEW_ID, a, b, output);
    }
    return SigBit(output);
}

using Clock = std::pair<SigBit, bool>;
enum class Mitigation { Parity, Dmr, Tmr, Ecc };
using Partitions = std::map<std::tuple<Clock, Mitigation, std::size_t>, std::vector<Target>>;

SigBit latch_error(Module *module, const Clock &clock, Wire *reset, bool active_high, SigBit mismatch)
{
    auto *sticky = module->addWire(NEW_ID);
    auto *next = module->addWire(NEW_ID);
    module->addOr(NEW_ID, sticky, mismatch, next);
    module->addSdff(NEW_ID, clock.first, reset, next, sticky, Const(0, 1), clock.second, active_high);
    return SigBit(sticky);
}

SigBit xor_reduce(Module *module, const std::optional<XorCell> &xor_cell, const SigSpec &bits)
{
    if (bits.empty())
        return SigBit(State::S0);
    auto result = bits[0];
    for (int i = 1; i < GetSize(bits); ++i)
        result = add_xor(module, xor_cell, result, bits[i]);
    return result;
}

SigBit add_secded(Module *module, const Clock &clock, const std::vector<Target> &targets,
                  const std::optional<XorCell> &xor_cell, Json::array &report)
{
    // Number codeword positions from one. Powers of two hold Hamming check bits.
    std::size_t checks = 0;
    while ((std::size_t{1} << checks) < targets.size() + checks + 1)
        ++checks;

    std::vector<std::size_t> positions;
    for (std::size_t position = 1; positions.size() < targets.size(); ++position)
        if ((position & (position - 1)) != 0)
            positions.push_back(position);

    Json::array names, check_names;
    SigSpec stored, next;
    for (const auto &target : targets) {
        auto *raw_bit = module->addWire(NEW_ID);
        target.original->setPort(target.output_pin, raw_bit);
        stored.append(raw_bit);
        next.append(target.data);
        names.push_back(target.name);
    }

    auto add_check = [&](SigBit data) {
        auto name = "ecc_check_" + std::to_string(report.size()) + "_" + std::to_string(check_names.size());
        auto *bit = module->addWire(module->uniquify(RTLIL::escape_id(name)));
        module->addDff(NEW_ID, clock.first, data, bit, clock.second);
        check_names.push_back(bit->name.unescape());
        return SigBit(bit);
    };

    SigSpec syndrome;
    SigSpec encoded_word = next, stored_word = stored;
    for (std::size_t i = 0; i < checks; ++i) {
        const auto mask = std::size_t{1} << i;
        SigSpec next_bits, stored_bits;
        for (std::size_t bit = 0; bit < positions.size(); ++bit) {
            if (!(positions[bit] & mask))
                continue;
            next_bits.append(next[bit]);
            stored_bits.append(stored[bit]);
        }
        auto expected_check = xor_reduce(module, xor_cell, next_bits);
        auto stored_check = add_check(expected_check);
        encoded_word.append(expected_check);
        stored_word.append(stored_check);
        stored_bits.append(stored_check);
        syndrome.append(xor_reduce(module, xor_cell, stored_bits));
    }

    auto overall = add_check(xor_reduce(module, xor_cell, encoded_word));
    stored_word.append(overall);
    auto odd_error = xor_reduce(module, xor_cell, stored_word);

    // An odd error with a data-bit syndrome is correctable. An even error is forwarded.
    for (std::size_t bit = 0; bit < positions.size(); ++bit) {
        auto *position_matches = module->addWire(NEW_ID);
        auto *correct_bit = module->addWire(NEW_ID);
        module->addEq(NEW_ID, syndrome, Const(static_cast<int>(positions[bit]), GetSize(syndrome)), position_matches);
        module->addAnd(NEW_ID, odd_error, position_matches, correct_bit);
        auto corrected = add_xor(module, xor_cell, stored[bit], SigBit(correct_bit));
        module->connect(targets[bit].state, corrected);
    }

    auto *has_syndrome = module->addWire(NEW_ID);
    auto *error = module->addWire(NEW_ID);
    module->addReduceOr(NEW_ID, syndrome, has_syndrome);
    module->addOr(NEW_ID, odd_error, has_syndrome, error);
    report.push_back(Json::object{{"targets", std::move(names)}, {"check_bits", std::move(check_names)}});
    return SigBit(error);
}

using TargetChoices = std::map<std::string, std::pair<Mitigation, std::size_t>>;

struct InstanceTargets {
    TargetChoices local;
    std::map<std::string, std::unique_ptr<InstanceTargets>> children;
};

InstanceTargets read_targets(const Json &manifest)
{
    InstanceTargets root;
    if (!manifest["targets"].is_array())
        log_cmd_error("targets must be an array.\n");
    std::size_t ecc_group = 0;
    for (const auto &target : manifest["targets"].array_items()) {
        auto mitigation = Mitigation::Parity;
        if (target.object_items().count("mitigation")) {
            const auto &method = target["mitigation"].string_value();
            if (method == "dmr")
                mitigation = Mitigation::Dmr;
            else if (method == "tmr")
                mitigation = Mitigation::Tmr;
            else if (method == "ecc")
                mitigation = Mitigation::Ecc;
            else if (method != "parity")
                log_cmd_error("Unsupported mitigation %s. Choose parity, dmr, tmr, or ecc.\n",
                              target["mitigation"].dump().c_str());
        }
        if (!target["flip_flops"].is_array())
            log_cmd_error("Each target must include a flip_flops array.\n");
        const auto group = mitigation == Mitigation::Ecc ? ++ecc_group : 0;
        if (group && target["flip_flops"].array_items().empty())
            log_cmd_error("An ECC group must include at least one flip-flop.\n");
        const InstanceTargets *ecc_instance = nullptr;
        for (const auto &path : target["flip_flops"].array_items()) {
            const auto &components = path.array_items();
            if (components.empty())
                log_cmd_error("Expected a flip-flop instance path, got %s.\n", path.dump().c_str());
            for (const auto &component : components)
                if (!component.is_string() || component.string_value().empty())
                    log_cmd_error("Expected nonempty instance names in %s.\n", path.dump().c_str());

            auto *scope = &root;
            for (std::size_t i = 0; i + 1 < components.size(); ++i) {
                auto &child = scope->children[components[i].string_value()];
                if (!child)
                    child = std::make_unique<InstanceTargets>();
                scope = child.get();
            }
            if (group) {
                if (ecc_instance && ecc_instance != scope)
                    log_cmd_error("An ECC group must stay within one instance: %s.\n", path.dump().c_str());
                ecc_instance = scope;
            }
            if (!scope->local.emplace(components.back().string_value(), std::pair{mitigation, group}).second)
                log_cmd_error("Duplicate target %s.\n", path.dump().c_str());
        }
    }
    if (root.local.empty() && root.children.empty())
        log_cmd_error("Select at least one flip-flop.\n");
    return root;
}

Partitions select_targets(const TargetChoices &names, Module *top, Design *library)
{
    SigMap canonical(top);
    Partitions partitions;
    std::map<std::size_t, Clock> ecc_clocks;
    for (const auto &[name, selection] : names) {
        const auto &[mitigation, group] = selection;
        auto *cell = top->cell(RTLIL::escape_id(name));
        if (!cell)
            log_cmd_error("Unknown target %s.\n", name.c_str());
        // The Liberty models and the input netlist have separate Yosys name pools.
        const auto type = cell->type.escaped();
        auto *definition = library->module(type);
        auto pins = definition ? flop_pins(definition) : std::nullopt;
        if (!pins)
            log_cmd_error("Target %s (%s) is not a supported mapped D flip-flop.\n",
                          name.c_str(), cell->type.unescape().c_str());

        auto resolve_pin = [&](const std::string &pin) {
            auto id = top->twines().find(pin);
            if (id.empty() || !cell->hasPort(id) || GetSize(cell->getPort(id)) != 1)
                log_cmd_error("Target %s must have a single-bit connection at pin %s.\n", name.c_str(), pin.c_str());
            return canonical(cell->getPort(id).as_bit());
        };
        auto clock = resolve_pin(pins->clock);
        auto state = resolve_pin(pins->state);
        if (!clock.wire || !state.wire)
            log_cmd_error("Target %s must have a connected clock and output.\n", name.c_str());
        auto data = resolve_pin(pins->data);
        auto output_pin = top->twines().find(pins->state);
        Clock edge{clock, pins->positive_edge};
        if (group && ecc_clocks.emplace(group, edge).first->second != edge)
            log_cmd_error("All flip-flops in ECC group %zu must share one clock and edge (target %s).\n",
                          group, name.c_str());
        partitions[{edge, mitigation, group}].push_back({name, data, state, cell, output_pin});
    }
    return partitions;
}

Wire *add_port(Module *module, const std::string &name, bool input)
{
    auto *port = module->addWire(module->uniquify(RTLIL::escape_id(name)));
    port->port_input = input;
    port->port_output = !input;
    port->port_id = GetSize(module->ports) + 1;
    module->fixup_ports();
    return port;
}

struct HierarchicalHardening {
    Design *design;
    Design *library;
    const std::optional<XorCell> &xor_cell;
    int parity_group_size;
    bool active_high;
    Json::array instances;
    std::size_t next_clone = 0;

    Json::object apply(Module *module, const InstanceTargets &targets, Wire *reset, Wire *error,
                       const Json::array &path)
    {
        auto partitions = select_targets(targets.local, module, library);
        SigSpec flags;
        Json::array reported_groups, ecc_groups;
        Json::object dmr_replicas, tmr_replicas;
        for (const auto &[partition, targets] : partitions) {
            const auto &clock = std::get<0>(partition);
            const auto mitigation = std::get<1>(partition);
            if (mitigation == Mitigation::Ecc) {
                auto mismatch = add_secded(module, clock, targets, xor_cell, ecc_groups);   // Adds SECDED logic and returns a mismatch signal, which is high if a single-bit error is detected or a double-bit error is detected
                flags.append(latch_error(module, clock, reset, active_high, mismatch));     // Saves the signal until reset and appends it to the list of error flags
                continue;
            }
            if (mitigation != Mitigation::Parity) {
                SigSpec disagreements;
                for (const auto &target : targets) {
                    auto make_replica = [&](const std::string &name) {
                        auto *wire = module->addWire(module->uniquify(RTLIL::escape_id(name)));
                        module->addDff(NEW_ID, clock.first, target.data, wire, clock.second);
                        return wire;
                    };

                    if (mitigation == Mitigation::Dmr) {
                        auto *replica = make_replica("dmr_replica_" + std::to_string(dmr_replicas.size())); // Adds copy of FF
                        disagreements.append(add_xor(module, xor_cell, target.state, SigBit(replica))); // Compares original and copy
                        dmr_replicas.emplace(target.name, replica->name.unescape());    // Adds to report
                        continue;
                    }

                    auto index = std::to_string(tmr_replicas.size());
                    auto *first = make_replica("tmr_replica1_" + index);
                    auto *second = make_replica("tmr_replica2_" + index);
                    auto *original = module->addWire(NEW_ID);
                    target.original->setPort(target.output_pin, original);

                    auto first_disagrees = add_xor(module, xor_cell, SigBit(original), SigBit(first));
                    disagreements.append(first_disagrees);
                    disagreements.append(add_xor(module, xor_cell, SigBit(original), SigBit(second)));

                    // If the first two copies agree, they already hold the majority value.
                    // Drive the original net with the vote, including any feedback into the D inputs.
                    module->addMux(NEW_ID, original, second, first_disagrees, target.state);
                    tmr_replicas.emplace(target.name, Json::array{first->name.unescape(), second->name.unescape()});
                }
                auto *any_disagreement = module->addWire(NEW_ID);
                module->addReduceOr(NEW_ID, disagreements, any_disagreement);
                flags.append(latch_error(module, clock, reset, active_high, SigBit(any_disagreement)));
                continue;
            }

            for (std::size_t start = 0; start < targets.size(); start += parity_group_size) {
                auto next = targets[start].data;
                auto current = targets[start].state;
                Json::array paths{Json::array{targets[start].name}};
                auto end = std::min(start + parity_group_size, targets.size());
                for (std::size_t i = start + 1; i < end; ++i) {
                    next = add_xor(module, xor_cell, next, targets[i].data);
                    current = add_xor(module, xor_cell, current, targets[i].state);
                    paths.push_back(Json::array{targets[i].name});
                }

                auto *saved = module->addWire(NEW_ID);
                // next - parity of the bits about to be stored, current - parity of the bits currently stored
                module->addDff(NEW_ID, clock.first, next, saved, clock.second);     // Saves the parity of the bits about to be stored
                auto mismatch = add_xor(module, xor_cell, current, SigBit(saved));  // Compares the parity of the bits currently stored with the parity of the bits about to be stored
                flags.append(latch_error(module, clock, reset, active_high, mismatch));
                reported_groups.push_back(std::move(paths));
            }
        }
        for (const auto &[name, child_targets] : targets.children) {
            auto child_path = path;
            child_path.push_back(name);
            auto *cell = module->cell(RTLIL::escape_id(name));
            auto *definition = cell ? design->module(cell->type) : nullptr;
            if (!definition || definition->get_blackbox_attribute())
                log_cmd_error("Expected a submodule instance at %s.\n", Json(child_path).dump().c_str());

            IdString clone_name;
            do {
                clone_name = design->twines().add(
                    RTLIL::escape_id("hardening_instance_" + std::to_string(next_clone++)));
            } while (design->has(clone_name));

            auto *clone = definition->clone(design, clone_name);
            clone->attributes.erase(ID::top);
            auto *child_reset = add_port(clone, "hardening_reset", true);
            auto *child_error = add_port(clone, "hardening_error", false);
            auto *error_wire = module->addWire(NEW_ID);
            cell->type = clone_name;
            cell->setPort(child_reset->name.ref(), reset);
            cell->setPort(child_error->name.ref(), error_wire);
            flags.append(error_wire);

            auto child_report = apply(clone, *child_targets, child_reset, child_error, child_path);
            child_report.emplace("path", std::move(child_path));
            child_report.emplace("module", clone->name.unescape());
            instances.push_back(std::move(child_report));
        }

        module->addReduceOr(NEW_ID, flags, error);
        Json::object output{{"groups", std::move(reported_groups)}};
        if (!dmr_replicas.empty())
            output.emplace("dmr_replicas", std::move(dmr_replicas));
        if (!tmr_replicas.empty())
            output.emplace("tmr_replicas", std::move(tmr_replicas));
        if (!ecc_groups.empty())
            output.emplace("ecc_groups", std::move(ecc_groups));
        return output;
    }
};

struct HardenPass : Pass {
    explicit HardenPass(const char *name) : Pass(name, "add parity, DMR, TMR, or SEC-DED to mapped flip-flops") {}

    void help() override
    {
        log("\n    harden <inputs-dir> <target-manifest.json> <group-report.json>\n\n");
        log("Read the mapped netlist and Liberty file named in the manifest, then add\n");
        log("parity, DMR, TMR, or SEC-DED and a sticky error output. Start with an empty design.\n\n");
    }

    void execute(std::vector<std::string> args, Design *design) override
    {
        if (args.size() != 4)
            log_cmd_error("Usage: harden <inputs-dir> <target-manifest.json> <group-report.json>\n");
        if (design->modules().begin() != design->modules().end())
            log_cmd_error("Start with an empty design before running harden.\n");

        std::ifstream file(args[2]);
        if (!file)
            log_cmd_error("Could not read %s.\n", args[2].c_str());
        std::string parse_error;
        std::string contents(std::istreambuf_iterator<char>(file), std::istreambuf_iterator<char>{});
        auto manifest = Json::parse(contents, parse_error);
        if (!parse_error.empty())
            log_cmd_error("Invalid hardening manifest: %s\n", parse_error.c_str());

        std::error_code directory_error;
        auto inputs = fs::canonical(args[1], directory_error);
        if (directory_error || !fs::is_directory(inputs, directory_error))
            log_cmd_error("Could not read input directory %s.\n", args[1].c_str());
        auto liberty = input_path(inputs, manifest["liberty"], "liberty");
        auto netlist = input_path(inputs, manifest["netlist"], "netlist");
        auto top_name = manifest["top"].string_value();
        if (top_name.empty() || top_name.front() == '-')
            log_cmd_error("The manifest must specify a top module.\n");

        Design library;
        Pass::call(&library, std::vector<std::string>{"read_liberty", "-ignore_miss_func", "-ignore_miss_dir",
                                                      "-ignore_miss_data_latch", "-ignore_buses", liberty});
        Pass::call(design, std::vector<std::string>{"read_liberty", "-lib", liberty});
        Pass::call(design, std::vector<std::string>{"read_verilog", netlist});
        Pass::call(design, std::vector<std::string>{"hierarchy", "-check", "-top", top_name});
        Pass::call(design, std::vector<std::string>{"check", "-assert", "-mapped"});
        auto *top = design->top_module();
        if (!top)
            log_cmd_error("Could not select top module %s.\n", top_name.c_str());

        const auto &group_size = manifest["parity_group_size"];
        int size = 5;
        if (manifest.object_items().count("parity_group_size")) {
            double value = group_size.number_value();
            if (!group_size.is_number() || value < 1 || value > std::numeric_limits<int>::max() ||
                value != group_size.int_value())
                log_cmd_error("parity_group_size must be a positive integer.\n");
            size = group_size.int_value();
        }
        const auto &reset_spec = manifest["reset"];
        const auto &active_level = reset_spec["active_level"];
        if (!active_level.is_number() || (active_level.number_value() != 0 && active_level.number_value() != 1))
            log_cmd_error("reset.active_level must be 0 or 1.\n");
        auto *reset = top->wire(RTLIL::escape_id(reset_spec["port"].string_value()));
        if (!reset || reset->width != 1 || !reset->port_input || reset->port_output)
            log_cmd_error("The reset port must be a single-bit top-level input.\n");
        auto error_name = RTLIL::escape_id("error");
        if (top->wire(error_name) || top->cell(error_name))
            log_cmd_error("The top already has an object named error.\n");

        const auto targets = read_targets(manifest);
        auto xor_cell = find_xor(&library);
        HierarchicalHardening hardening{design, &library, xor_cell, size, active_level.int_value() == 1};
        auto *error = add_port(top, "error", false);
        auto output = hardening.apply(top, targets, reset, error, {});
        output.emplace("xor_cell", xor_cell ? Json(RTLIL::unescape_id(xor_cell->type)) : Json());
        if (!hardening.instances.empty())
            output.emplace("instances", std::move(hardening.instances));

        std::ofstream report(args[3]);
        if (!report)
            log_cmd_error("Could not write %s.\n", args[3].c_str());
        report << Json(std::move(output)).dump() << '\n';
        report.close();
        if (!report)
            log_cmd_error("Could not finish writing %s.\n", args[3].c_str());
    }
} harden_pass("harden"), harden_parity_pass("harden_parity");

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

        // Keep the original top name on the wrapper that contains the three replicas.
        design->rename(lane_module, lane_name);
        lane_module->attributes.erase(ID::top);
        auto *wrapper = design->addModule(top_name);
        wrapper->set_bool_attribute(ID::top);

        const std::array<const char *, 3> lane_names = {"\\lane_a", "\\lane_b", "\\lane_c"};
        std::array<RTLIL::Cell *, 3> replicas;
        for (size_t i = 0; i < replicas.size(); ++i) {
            auto *replica = wrapper->addCell(design->twines().add(lane_names[i]), lane_module->name);
            // Preserve the replicas and their module boundaries through synthesis and mapping.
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

// Select a mapped flip-flop by the output bit it drives. Remap the voter after this pass.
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
      log_cmd_error("Wire %s not found in %s.\n", args[1].c_str(), mod->name.unescape().c_str());
    int bit = std::stoi(args[2]);
    if (bit < 0 || bit >= w->width)
      log_cmd_error("Bit %d is out of range for %s (width %d).\n", bit, args[1].c_str(), w->width);

    SigMap sigmap(mod);
    RTLIL::SigBit target = sigmap(RTLIL::SigBit(w, bit));

    // Find the flip-flop whose output is this bit.
    RTLIL::Cell *ff = nullptr;
    RTLIL::IdString qport;
    for (auto cell : mod->cells()) {
      if (cell->type != "\\DFF") continue;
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
        ff->name.unescape().c_str(), args[1].c_str(), bit);
  }
} TmrFfPass;

PRIVATE_NAMESPACE_END
