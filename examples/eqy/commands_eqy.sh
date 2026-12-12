#!/bin/sh
set -eu
cd "$(dirname "$0")/../.."
export PATH="$PWD/build/tools/oss-cad-suite/bin:$PATH"

config=$1
top=$(basename "$config" .eqy)
exec eqy -f -d "build/eqy/$top" "$config"
