#!/usr/bin/env python3
"""Collect build/*/sfi.json + area from build/*/yosys.log into one table."""
import json
import re
from pathlib import Path

rows = []
for d in sorted(Path("build").iterdir()):
    sfi = d / "sfi.json"
    if not sfi.exists():
        continue
    r = json.loads(sfi.read_text())
    area = None
    log = d / "yosys.log"
    if log.exists():
        txt = log.read_text()
        m = re.findall(r"Chip area for top module.*?:\s*([\d.]+)", txt) or \
            re.findall(r"Chip area.*?:\s*([\d.]+)", txt)
        area = float(m[-1]) if m else None
    rows.append((d.name, r["nets"], r["trials"], r["fails"], 100 * r["rate"], area))

print(f"{'build':<12}{'nets':>6}{'trials':>8}{'fails':>7}{'err %':>8}{'area':>9}{'err%*area':>11}")
for name, nets, t, f, pct, area in rows:
    a = f"{area:.1f}" if area is not None else "?"
    ra = f"{pct * area:.0f}" if area is not None else "?"
    print(f"{name:<12}{nets:>6}{t:>8}{f:>7}{pct:>8.2f}{a:>9}{ra:>11}")
