"""MCP server: slice STL files for any printer without opening a slicer window.

Run:  py server.py        (the vanzyl-engineering plugin starts it as "slicer")
Uses OrcaSlicer's command line with the printer/process/filament profiles of any OrcaSlicer-family slicer installed on
the PC (OrcaSlicer, Bambu Studio, Creality Print, ...), see slicer_core.py. Units: mm, grams, minutes as the slicer reports them.
"""
from __future__ import annotations

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from mcp.server.mcpserver import MCPServer  # noqa: E402

import slicer_core as sc  # noqa: E402

mcp = MCPServer(
    "slicer",
    instructions=(
        "Slices STL files headless with OrcaSlicer's CLI, for any printer whose profiles are installed (OrcaSlicer, "
        "Bambu Studio, Creality Print and other OrcaSlicer-family slicers). Ask the user once for printer, process "
        "and filament, find the exact names with list_profiles, and keep them in the user's preferences. Orient "
        "models in the STL first (Z up = print direction); the slicer keeps the given orientation. Flow: "
        "slicer_status -> list_profiles -> check_fit -> slice (returns print time, grams, layers, extrusion per "
        "feature type incl. support share, warnings). One slice at a time."),
)


def _j(o) -> str:
    return json.dumps(o, indent=1, default=str)


def _pick(kind: str, given: str | None) -> str:
    name = given or sc.defaults()[kind]
    if not name:
        raise ValueError(f"No {kind} profile given and SLICER_{kind.upper()} is not set. "
                         f"Find the name with list_profiles('{kind}', '<printer or material>').")
    return name


@mcp.tool()
def slicer_status() -> str:
    """Where OrcaSlicer is, which profile folders were found, and the default profiles (if set)."""
    roots = sc.profile_roots()
    return _j({"orca_exe": sc.find_orca(), "profile_folders": roots, "defaults": sc.defaults(),
               "profiles_found": {k: len(sc._index(k)) for k in sc.KINDS},
               "hint": None if roots else "No profiles found: install OrcaSlicer or set SLICER_PROFILES."})


@mcp.tool()
def list_profiles(kind: str = "machine", contains: str = "") -> str:
    """List profile names. kind: machine | process | filament. contains: filter text, e.g. the printer name."""
    return _j(sc.list_profiles(kind, contains))


@mcp.tool()
def check_fit(stl_path: str, machine: str | None = None, bed_x: float | None = None, bed_y: float | None = None,
              bed_z: float | None = None) -> str:
    """Size of an STL as it lies in the file against the build volume. The volume comes from bed_x/y/z if given,
    else from the machine profile (or SLICER_MACHINE). Keep about 10 mm margin: wipes and supports reach further."""
    bed = (bed_x, bed_y, bed_z) if None not in (bed_x, bed_y, bed_z) else sc.bed_of(_pick("machine", machine))
    if bed is None:
        return _j({"ok": False, "error": "build volume unknown: give bed_x, bed_y, bed_z"})
    return _j(sc.check_fit(stl_path, bed))


@mcp.tool()
def slice(stl_paths: list[str], out_dir: str, machine: str | None = None, process: str | None = None,
          filament: str | None = None, overrides: dict | None = None, arrange: bool = False,
          timeout_s: int = 900) -> str:
    """Slice one or more STLs onto one plate. Profiles default to SLICER_MACHINE / _PROCESS / _FILAMENT. Returns print
    time, filament (g, mm, cm3), layer count, extruded length per feature type (support share in %), and slicer
    warnings. overrides: any Orca setting key, e.g. {"enable_support": "1", "support_type": "tree(auto)",
    "support_threshold_angle": "45", "brim_width": "2", "wall_loops": "4", "sparse_infill_density": "15%"}.
    Keeps the model position unless arrange=True."""
    return _j(sc.slice_models(stl_paths, _pick("machine", machine), _pick("process", process),
                              _pick("filament", filament), overrides, out_dir, arrange, timeout_s))


if __name__ == "__main__":
    mcp.run()
