#!/usr/bin/env python3
"""Repair the sky130ram OpenRAM macro LEFs before they are packaged.

The LEFs in OpenROAD-flow-scripts flow/platforms/sky130ram carry pairs of
overlapping vdd/gnd met3 pads (132 in the 44x64 macro) and pads that
straddle the macro outline. OpenROAD's power-grid check reports them as
VDD-VSS shorts, and pdngen extends an edge pad across the halo into the
other supply's via stacks. This drops those RECTs so the released
openroad-pdk-sky130.tar.gz is usable as is.

    clean_sky130ram_lef.py <sky130ram-dir>      # rewrites <name>/<name>.lef in place
    clean_sky130ram_lef.py --check <lef>...     # exit 1 if any LEF still needs it

dv-flow-liborfs-sky130hd carries the same logic (lef_clean.py) as a fallback
for releases that predate this script; keep the two in step.
"""
import argparse
import re
import sys
from pathlib import Path

# Supply pads this close to a macro edge are dropped (64x256: 3 straddle it;
# 80x64: pads 2 um in).
EDGE_UM = 2.5


def _supply_rects(lef: str, pin: str) -> list:
    m = re.search(r"^\s*PIN %s\b.*?^\s*END %s\b" % (pin, pin), lef, re.S | re.M)
    if m is None:
        return []
    return [(m.start() + l.start(), m.start() + l.end(),
             tuple(float(v) for v in l.group(1).split()))
            for l in re.finditer(r"^\s*RECT\s+([-\d.\s]+?)\s*;[^\n]*\n", m.group(0), re.M)]


def shorted_supply_pads(lef: str) -> set:
    """(start, end) spans of the RECT lines to remove."""
    vdd, gnd = _supply_rects(lef, "vdd"), _supply_rects(lef, "gnd")

    def hit(a, b):
        return a[0] < b[2] and b[0] < a[2] and a[1] < b[3] and b[1] < a[3]

    drop = set()
    size = re.search(r"^\s*SIZE\s+([\d.]+)\s+BY\s+([\d.]+)", lef, re.M)
    if size is not None:
        w, h = float(size.group(1)), float(size.group(2))
        for r in vdd + gnd:
            x0, y0, x1, y1 = r[2]
            if (min(x0, x1) < EDGE_UM or min(y0, y1) < EDGE_UM
                    or max(x0, x1) > w - EDGE_UM or max(y0, y1) > h - EDGE_UM):
                drop.add(r[:2])
    for v in vdd:
        for g in gnd:
            if hit(v[2], g[2]):
                drop.add(v[:2])
                drop.add(g[:2])
    return drop


def drop_shorted_supply_pads(lef: str) -> str:
    for start, end in sorted(shorted_supply_pads(lef), reverse=True):
        lef = lef[:start] + lef[end:]
    return lef


def main(argv=None) -> int:
    ap = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    ap.add_argument("paths", nargs="+", type=Path,
                    help="sky130ram directory (default mode) or LEF files (--check)")
    ap.add_argument("--check", action="store_true",
                    help="report LEFs that still have shorted pads; change nothing")
    args = ap.parse_args(argv)

    if args.check:
        dirty = [p for p in args.paths if shorted_supply_pads(p.read_text())]
        for p in dirty:
            print(f"DIRTY: {p}")
        return 1 if dirty else 0

    rc = 0
    for root in args.paths:
        lefs = sorted(root.glob("*/*.lef"))
        if not lefs:
            print(f"ERROR: no <name>/<name>.lef under {root}", file=sys.stderr)
            rc = 1
            continue
        for lef in lefs:
            text = lef.read_text()
            n = len(shorted_supply_pads(text))
            if n:
                lef.write_text(drop_shorted_supply_pads(text))
            print(f"{lef}: removed {n} supply pad rect(s)")
    return rc


if __name__ == "__main__":
    sys.exit(main())
