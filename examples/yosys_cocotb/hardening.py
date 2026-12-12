import argparse
import json
import os
from pathlib import Path
import subprocess
import sys
from urllib.parse import quote


INPUTS = Path("inputs")
TECHNIQUES = ("parity", "dmr", "tmr", "ecc", "mixed")

# These adapters supply test stimuli and expectations for the bundled designs.
BENCHMARK_TESTS = {
    "counter": ("test_enabled_counter", "--test-module", "examples.yosys_cocotb.tests.test_counter_hardening"),
    "adder": ("test_adder_hardening",),
    "mac": ("test_mac",),
    "fsm": ("test_fsm",),
    "hierarchy": ("test_hierarchy",),
    "flattened": ("test_hierarchy", "--flattened"),
}

SCHEMATIC_PROCEDURES = r"""

set target_cells {}
set target_colors {}
foreach name [split $::env(SCHEMATIC_TARGETS) "\n"] {
    lappend target_cells "$::env(TOP)/c:$name"
    lappend target_colors -color darkorange "$::env(TOP)/c:$name"
}

proc schematic {name args} {
    if {$::env(SCHEMATICS_DIR) eq ""} { return }
    yosys show -format dot -viewer none -stretch -width \
        {*}$::target_colors -color royalblue w:dmr_replica_* -color royalblue w:tmr_replica* \
        -color seagreen w:ecc_check_* -color firebrick w:error \
        -prefix [file join $::env(SCHEMATICS_DIR) $name] {*}$args
}
"""

HARDEN_SCRIPT = SCHEMATIC_PROCEDURES + """
yosys harden inputs $::env(MANIFEST) $::env(REPORT)
yosys hierarchy -check
yosys check -assert
yosys write_verilog -noattr $::env(HARDENED)
schematic 03-hardened-logic $::env(TOP)
if {[llength $target_cells]} {
    schematic 04-protection-detail {*}$target_cells \
        [format {%s/c:$*} $::env(TOP)] "$::env(TOP)/w:error" %% %x
}
"""

AREA_SCRIPT = SCHEMATIC_PROCEDURES + """
yosys read_liberty -lib $::env(LIBERTY)
yosys read_verilog $::env(NETLIST)
yosys hierarchy -check -top $::env(TOP)
yosys check -assert -mapped
schematic 01-original-mapped $::env(TOP)
if {[llength $target_cells]} {
    schematic 02-original-targets {*}$target_cells %% %x
}
yosys tee -o $::env(AREA_BASELINE) stat -json -liberty $::env(LIBERTY)
yosys design -reset
yosys read_liberty -lib $::env(LIBERTY)
yosys read_verilog $::env(HARDENED)
yosys hierarchy -check -top $::env(TOP)
yosys proc
foreach module [split $::env(SCHEMATIC_MODULES) "\\n"] {
    schematic "04-protection-$module" $module
}
yosys techmap
yosys dfflibmap -liberty $::env(LIBERTY)
yosys abc -liberty $::env(LIBERTY)
yosys clean
yosys check -assert -mapped
schematic 05-hardened-mapped $::env(TOP)
yosys tee -o $::env(AREA_HARDENED) stat -json -liberty $::env(LIBERTY)
"""


def read_manifest(path):
    try:
        manifest = json.loads(path.read_text())
    except (OSError, ValueError) as error:
        raise ValueError(f"{path}: {error}") from error
    if not isinstance(manifest, dict):
        raise ValueError(f"{path}: expected a JSON object")
    return manifest


def manifest_technique(manifest):
    targets = manifest.get("targets")
    if not isinstance(targets, list) or not targets or any(not isinstance(target, dict) for target in targets):
        raise ValueError("targets must contain at least one target object")
    methods = [target.get("mitigation", "parity") for target in targets]
    if any(method not in TECHNIQUES[:-1] for method in methods):
        raise ValueError("Each target's mitigation must be parity, dmr, tmr, or ecc")
    return methods[0] if all(method == methods[0] for method in methods) else "mixed"


def select_manifest(design, technique):
    roots = (Path(os.environ.get("HARDENING_INVOKE_DIR", Path.cwd())), Path.cwd(), INPUTS)
    path = next((root / design for root in roots if (root / design).exists()), Path(design))
    try:
        path = path.resolve().relative_to(INPUTS.resolve())
    except ValueError as error:
        raise ValueError(f"Choose a manifest or design folder under inputs/: {design}") from error

    if (INPUTS / path).is_dir():
        # A short design name can select its unambiguous default or a variant.
        candidates = sorted((INPUTS / path).glob("*.targets.json"))
        if technique is None and len(candidates) != 1:
            technique = "parity"
        matches = []
        for candidate in candidates:
            manifest = read_manifest(candidate)
            if technique is None or manifest_technique(manifest) == technique:
                matches.append((candidate, manifest))
        if len(matches) != 1:
            raise ValueError(f"Expected one matching manifest in inputs/{path}. Pass its JSON path directly.")
        candidate, manifest = matches[0]
        return candidate, manifest, design if design in BENCHMARK_TESTS else None
    if not (INPUTS / path).is_file():
        raise ValueError(f"Manifest does not exist: inputs/{path}")
    return INPUTS / path, read_manifest(INPUTS / path), None


def input_file(value, label):
    if not isinstance(value, str) or not value:
        raise ValueError(f"{label} must name a file in inputs/")
    path = (INPUTS / value).resolve()
    if not path.is_relative_to(INPUTS.resolve()) or not path.is_file():
        raise ValueError(f"{label} does not refer to a file in inputs/: {value}")
    return path


def run(command, env, log=None):
    if log is None:
        subprocess.run(command, env=env, check=True)
        return
    with log.open("w") as stream:
        result = subprocess.run(command, env=env, stdout=stream, stderr=subprocess.STDOUT)
    print(log.read_text(), end="", flush=True)
    result.check_returncode()


def run_yosys(script, name, directory, env, *options):
    path = directory / f"{name}.tcl"
    path.write_text(script)
    run(["yosys", "-Q", *options, "-c", str(path)], env, directory.parent / f"{name}.log")


def render_schematic(schematic, env):
    output = ["-Tsvg", str(schematic), "-o", str(schematic.with_suffix(".svg"))]
    # Dense mapped designs can take a long time to route with curved edges.
    try:
        subprocess.run(["dot", "-Gsplines=line", *output], env=env, check=True, timeout=20)
    except subprocess.TimeoutExpired:
        subprocess.run(["dot", "-Ktwopi", "-Gsplines=line", *output], env=env, check=True)


def write_eqy_config(top, netlist, hardened, liberty, models, *, match_internal=False):
    config = Path("examples/eqy") / f"{quote(top, safe='')}.eqy"
    config.parent.mkdir(parents=True, exist_ok=True)

    def read_verilog(files):
        paths = " ".join(json.dumps(str(path.resolve()), ensure_ascii=False) for path in files)
        return f"read_verilog -sv {paths}"

    library = ""
    if not models:
        liberty_path = json.dumps(str(liberty.resolve()), ensure_ascii=False)
        library = (
            "read_liberty -ignore_miss_func -ignore_miss_dir -ignore_miss_data_latch "
            f"-ignore_buses {liberty_path}\n"
        )

    hide_names = "rename -hide w:_*" if match_internal else "rename -hide"
    collect = "" if match_internal else f"[collect {top}]\ngroup *\n\n"
    prepare = f"""hierarchy -simcheck -purge_lib -top {top}
prep -top {top} -flatten
{hide_names}"""

    config.write_text(f"""[gold]
{library}{read_verilog([*models, netlist])}
{prepare}

[gate]
{library}{read_verilog([*models, hardened])}
delete -output {top}/w:error
{prepare}

{collect}[strategy simple]
use sat
depth 5
""")
    return config


def run_benchmark_test(benchmark, technique, source, models, top, reports, env, *, baseline):
    module, *options = BENCHMARK_TESTS[benchmark]
    if not baseline and technique == "ecc":
        module, options = "test_ecc", []
    elif benchmark in ("adder", "mac", "fsm"):
        options = ["--sweep" if baseline else "--expect-error"]

    test_name = "baseline" if baseline else technique
    run([
        sys.executable, "-m", f"examples.yosys_cocotb.tests.{module}", str(source),
        "--build-dir", str(reports / test_name), "--top", top, *options,
        *(argument for model in models for argument in ("--cell-library", str(model))),
    ], env | {"PARITY_BASELINE": str(int(baseline)), "HARDENING_REPORT": env["REPORT"] if not baseline else ""},
        reports / f"{test_name}.log")


def elaborate(source, models, top, name, reports, env):
    include_dirs = dict.fromkeys(path.parent for path in [source, *models])
    run([
        "iverilog", "-g2012", "-s", top, "-o", str(reports / f"{name}.vvp"),
        *(argument for path in include_dirs for argument in ("-I", str(path))),
        str(source), *map(str, models),
    ], env, reports / f"{name}.log")


def run_user_tests(test_files, source, models, top, reports, env, *, baseline):
    phase = "baseline" if baseline else "hardened"
    test_env = env | {
        "HARDENING_REPORT": "" if baseline else env["REPORT"],
        "PARITY_BASELINE": str(int(baseline)),
    }
    failures = []
    for index, test_file in enumerate(test_files, start=1):
        name = f"{phase}_cocotb_{index}"
        print(f"Run {phase} cocotb tests from {test_file}", flush=True)
        try:
            run([
                sys.executable, "-m", "examples.yosys_cocotb.support.user_simulation",
                str(source), str(test_file), "--build-dir", str(reports / name), "--top", top,
                *(argument for model in models for argument in ("--cell-library", str(model))),
            ], test_env, reports / f"{name}.log")
        except subprocess.CalledProcessError:
            failures.append(str(test_file.relative_to(INPUTS.resolve())))
    if failures:
        raise ValueError(f"{phase} cocotb checks failed for {', '.join(failures)}")


def main():
    parser = argparse.ArgumentParser(description="Harden a mapped netlist using a JSON manifest under inputs/.")
    parser.add_argument("design", help="manifest path, or an inputs/ design folder such as counter")
    parser.add_argument("technique", nargs="?", choices=TECHNIQUES, help="select a variant in a design folder")
    parser.add_argument("--visuals", action="store_true", help="export Yosys schematics as DOT and SVG files")
    args = parser.parse_args()
    try:
        manifest_path, manifest, benchmark = select_manifest(args.design, args.technique)
        technique = manifest_technique(manifest)
        if args.technique and args.technique != technique:
            raise ValueError(f"{manifest_path} specifies {technique}, not {args.technique}")
        netlist = input_file(manifest.get("netlist"), "netlist")
        liberty = input_file(manifest.get("liberty"), "liberty")
        top = manifest.get("top")
        if not isinstance(top, str) or not top or top.startswith("-"):
            raise ValueError("The manifest must specify a top module")
        model_names = manifest.get("simulation_models", [])
        if not isinstance(model_names, list):
            raise ValueError("simulation_models must be an array of file paths")
        models = [input_file(model, "simulation_models") for model in model_names]
        test_names = manifest.get("cocotb_test", [])
        if isinstance(test_names, str):
            test_names = [test_names]
        if not isinstance(test_names, list):
            raise ValueError("cocotb_test must be a file path or an array of file paths")
        test_files = [input_file(name, "cocotb_test") for name in test_names]
        if any(path.suffix != ".py" for path in test_files):
            raise ValueError("cocotb_test must point to Python files")
        match_internal = manifest.get("eqy_match_internal", False)
        if not isinstance(match_internal, bool):
            raise ValueError("eqy_match_internal must be a boolean")

        if benchmark:
            reports = Path(f"build/{benchmark}_benchmark")
            if benchmark not in ("hierarchy", "flattened") and (benchmark, technique) != ("adder", "parity"):
                reports /= f"{technique}_cpp"
        else:
            reports = Path("build/mitigation_runs") / manifest_path.relative_to(INPUTS).with_suffix("")

        temp = reports.resolve() / "tmp"
        temp.mkdir(parents=True, exist_ok=True)
        hardened = reports / "hardened.v"
        schematics = reports / "visuals"
        target_cells = []
        if args.visuals:
            schematics.mkdir(exist_ok=True)
            for target in manifest["targets"]:
                paths = target.get("flip_flops")
                if isinstance(paths, list):
                    target_cells.extend(path[0] for path in paths
                                        if isinstance(path, list) and len(path) == 1 and isinstance(path[0], str))
        env = os.environ | {
            "TMPDIR": str(temp),
            "MANIFEST": str(manifest_path.resolve()),
            "NETLIST": str(netlist),
            "LIBERTY": str(liberty),
            "TOP": top,
            "REPORT": str((reports / f"{technique}_groups.json").resolve()),
            "HARDENED": str(hardened.resolve()),
            "AREA_BASELINE": str((reports / "area_baseline.json").resolve()),
            "AREA_HARDENED": str((reports / "area_hardened.json").resolve()),
            "HARDENING_MANIFEST": str(manifest_path.resolve()),
            "HARDENING_TECHNIQUE": technique,
            "SCHEMATICS_DIR": str(schematics.resolve()) if args.visuals else "",
            "SCHEMATIC_TARGETS": "\n".join(target_cells),
            "SCHEMATIC_MODULES": "",
        }
        suite_bin = Path("build/tools/oss-cad-suite/bin").resolve()
        if suite_bin.is_dir():
            env["PATH"] = f"{suite_bin}{os.pathsep}{env.get('PATH', '')}"

        print(f"Harden {top} using {technique} from {manifest_path}", flush=True)
        if test_files:
            run_user_tests(test_files, netlist, models, top, reports, env, baseline=True)
        elif benchmark:
            run_benchmark_test(benchmark, technique, netlist, models, top, reports, env, baseline=True)
        elif models:
            elaborate(netlist, models, top, "baseline_elaboration", reports, env)

        plugin = subprocess.check_output(
            ["sh", "yosys-passes/mitigation_plugin.sh"], env=env, text=True
        ).strip()
        run_yosys(HARDEN_SCRIPT, "hardening", temp, env, "-m", plugin)
        if args.visuals:
            report = json.loads(Path(env["REPORT"]).read_text())
            env["SCHEMATIC_MODULES"] = "\n".join(instance["module"] for instance in report.get("instances", []))
        eqy_config = write_eqy_config(top, netlist, hardened, liberty, models, match_internal=match_internal)
        print(f"EQY config saved in {eqy_config}", flush=True)

        if test_files:
            run_user_tests(test_files, hardened.resolve(), models, top, reports, env, baseline=False)
        elif benchmark:
            run_benchmark_test(benchmark, technique, hardened.resolve(), models, top, reports, env, baseline=False)
        elif models:
            elaborate(hardened.resolve(), models, top, "hardened_elaboration", reports, env)
            print("Both netlists elaborate with the provided simulation models.", flush=True)

        # ABC uses these paths in its own command parser.
        abc_temp = Path("build/abc_tmp")
        abc_temp.mkdir(parents=True, exist_ok=True)
        run_yosys(AREA_SCRIPT, "area", temp, env | {"TMPDIR": str(abc_temp)})
        if args.visuals:
            for schematic in sorted(schematics.glob("*.dot")):
                render_schematic(schematic, env)
            print(f"Yosys schematics saved in {schematics}")
        print(f"Outputs saved in {reports}")
    except (OSError, ValueError, subprocess.CalledProcessError) as error:
        parser.exit(1, f"Hardening failed: {error}\n")


if __name__ == "__main__":
    main()
