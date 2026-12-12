#!/bin/sh
set -eu
cd "$(dirname "$0")/.."
export PATH="$PWD/build/tools/oss-cad-suite/bin:$PATH"

source=yosys-passes/mitigation_passes.cc
plugin_dir=build/mitigation
plugin="$plugin_dir/mitigation_passes.so"

if [ -n "${CXX:-}" ] || [ ! -f "$plugin" ] || [ "$source" -nt "$plugin" ] ||
    ! yosys -Q -q -m "$plugin" -p '' >/dev/null 2>&1; then
    staging_dir="$plugin_dir/.building"
    candidate="$staging_dir/mitigation_passes.so"
    mkdir -p "$plugin_dir"
    mkdir "$staging_dir"
    trap 'rm -f "$candidate"; rmdir "$staging_dir"' 0
    trap 'exit 1' HUP INT TERM
    if [ -z "${CXX:-}" ] && command -v "$(yosys-config --cxx)" >/dev/null 2>&1; then
        yosys-config --build "$candidate" "$source" >&2
    else
        yosys-config --exec "${CXX:-c++}" --cxxflags --ldflags -o "$candidate" -shared "$source" --ldlibs >&2
    fi
    mv -f "$candidate" "$plugin"
fi

printf '%s\n' "$plugin"
