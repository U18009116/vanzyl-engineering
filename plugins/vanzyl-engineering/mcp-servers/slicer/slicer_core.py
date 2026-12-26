r"""Core helpers for the slicer MCP: find OrcaSlicer, find and flatten printer/process/filament profiles from any
installed OrcaSlicer-family slicer, STL bounds, run a CLI slice, read time / filament / support from the G-code.

Why OrcaSlicer's CLI: it is documented (https://www.orcaslicer.com/wiki/cli/cli_mode) and works headless. Several
slicers share its profile format (OrcaSlicer, Bambu Studio, Creality Print 6/7, Elegoo Slicer, Snapmaker Orca), so
their vendor profiles can be flattened (inherits resolved) and passed to OrcaSlicer. Creality Print 7.3 itself has no
working headless command line (tested 2026-11-29: --slice opens its GUI and writes nothing).

Settings (environment variables, all optional):
  ORCA_EXE          full path of orca-slicer.exe
  SLICER_PROFILES   extra profile folders, separated by ';' (a folder holding machine/process/filament subfolders,
                    or a vendor tree such as ...\resources\profiles)
  SLICER_MACHINE, SLICER_PROCESS, SLICER_FILAMENT   default profile names (else they must be given per call)
"""
from __future__ import annotations

import glob
import json
import os
import re
import struct
import subprocess
import tempfile
import time
import zipfile

PF = os.environ.get("ProgramFiles", r"C:\Program Files")
APPDATA = os.environ.get("APPDATA", "")
ORCA_CANDIDATES = [
    os.environ.get("ORCA_EXE", ""),
    os.path.join(PF, "OrcaSlicer", "orca-slicer.exe"),
    os.path.expandvars(r"%LOCALAPPDATA%\Programs\OrcaSlicer\orca-slicer.exe"),
    r"C:\Tools\OrcaSlicer\orca-slicer.exe",
]
KINDS = ("machine", "process", "filament")


def find_orca() -> str | None:
    for p in ORCA_CANDIDATES:
        if p and os.path.isfile(p):
            return p
    for pat in (r"C:\Tools\**\orca-slicer.exe", os.path.join(PF, "**", "orca-slicer.exe")):
        hits = glob.glob(pat, recursive=True)
        if hits:
            return hits[0]
    return None


def profile_roots() -> list[str]:
    """Profile folders found on this PC, user-given first, then user profiles, then vendor profiles of known slicers."""
    roots = [r for r in os.environ.get("SLICER_PROFILES", "").split(";") if r.strip()]
    for app in ("OrcaSlicer", "BambuStudio", "Creality Print", "CrealityPrint", "ElegooSlicer", "Snapmaker_Orca"):
        roots += glob.glob(os.path.join(APPDATA, app, "user", "*"))           # the user's own saved profiles
        roots += glob.glob(os.path.join(APPDATA, app, "*", "user", "*"))
    exe = find_orca()
    if exe:
        roots.append(os.path.join(os.path.dirname(exe), "resources", "profiles"))
    for pat in (r"OrcaSlicer\resources\profiles", r"Bambu Studio\resources\profiles",
                r"Creality\Creality Print *\resources\profiles", r"Elegoo*\resources\profiles",
                r"Snapmaker*\resources\profiles"):
        roots += sorted(glob.glob(os.path.join(PF, pat)), reverse=True)  # newest version first
    seen, out = set(), []
    for r in roots:
        r = os.path.normpath(r)
        if os.path.isdir(r) and r.lower() not in seen:
            seen.add(r.lower()); out.append(r)
    return out


# ---------------- profiles ----------------
_CACHE: dict[str, dict[str, str]] = {}


def _index(kind: str) -> dict[str, str]:
    """name -> file for one profile kind, over all profile folders (first found wins)."""
    if kind in _CACHE:
        return _CACHE[kind]
    out: dict[str, str] = {}
    for root in profile_roots():
        files = glob.glob(os.path.join(root, kind, "**", "*.json"), recursive=True) + \
            glob.glob(os.path.join(root, "*", kind, "**", "*.json"), recursive=True)
        for f in files:
            try:
                with open(f, encoding="utf-8") as fh:
                    d = json.load(fh)
                out.setdefault(d.get("name", os.path.splitext(os.path.basename(f))[0]), f)
            except Exception:
                pass
    _CACHE[kind] = out
    return out


def list_profiles(kind: str, contains: str = "") -> list[str]:
    if kind not in KINDS:
        raise ValueError(f"kind must be one of {KINDS}")
    return sorted(n for n in _index(kind) if contains.lower() in n.lower())


def defaults() -> dict:
    return {k: os.environ.get("SLICER_" + k.upper(), "") or None for k in KINDS}


def flatten(kind: str, name: str) -> dict:
    """Resolve the 'inherits' chain of a profile into one complete dict."""
    idx = _index(kind)
    if name not in idx:
        raise ValueError(f"{kind} profile not found: {name!r}. Use list_profiles('{kind}', '<part of the name>').")
    chain, seen, cur = [], set(), name
    while cur and cur not in seen:
        seen.add(cur)
        with open(idx[cur], encoding="utf-8") as fh:
            d = json.load(fh)
        chain.append(d)
        cur = d.get("inherits", "")
        if cur and cur not in idx:
            break
    merged: dict = {}
    for d in reversed(chain):
        merged.update(d)
    merged.pop("inherits", None)
    merged["name"] = name
    merged["from"] = "User"
    merged.setdefault("type", kind)
    return merged


def bed_of(machine: str) -> tuple[float, float, float] | None:
    """Build volume (x, y, z) in mm from a machine profile's printable_area and printable_height."""
    try:
        m = flatten("machine", machine)
        pts = [tuple(float(v) for v in s.split("x")) for s in m.get("printable_area", [])]
        h = float(m.get("printable_height", 0))
        if pts and h:
            return (max(p[0] for p in pts) - min(p[0] for p in pts), max(p[1] for p in pts) - min(p[1] for p in pts), h)
    except Exception:
        pass
    return None


# ---------------- STL ----------------
def stl_bounds(path: str) -> dict:
    with open(path, "rb") as fh:
        data = fh.read()
    lo, hi = [1e18] * 3, [-1e18] * 3
    n = struct.unpack_from("<I", data, 80)[0] if len(data) >= 84 else 0
    if len(data) == 84 + 50 * n:  # binary
        for i in range(n):
            v = struct.unpack_from("<9f", data, 84 + 50 * i + 12)
            for k in range(9):
                a = k % 3
                lo[a] = min(lo[a], v[k]); hi[a] = max(hi[a], v[k])
    else:  # ascii
        for m in re.finditer(rb"vertex\s+(\S+)\s+(\S+)\s+(\S+)", data):
            for a in range(3):
                x = float(m.group(a + 1)); lo[a] = min(lo[a], x); hi[a] = max(hi[a], x)
    size = [hi[a] - lo[a] for a in range(3)]
    return {"min": lo, "max": hi, "size_mm": [round(s, 2) for s in size], "triangles": n}


def check_fit(path: str, bed) -> dict:
    b = stl_bounds(path)
    sx, sy, sz = b["size_mm"]
    fits = sx <= bed[0] and sy <= bed[1] and sz <= bed[2]
    return {"file": path, "size_mm": b["size_mm"], "bed_mm": list(bed), "fits_as_oriented": fits,
            "margin_mm": round(min(bed[0] - sx, bed[1] - sy, bed[2] - sz), 2),
            "note": "Size of the model as it lies in the file (Z up). Orient it in the file first."}


# ---------------- G-code ----------------
def _gcode_texts(out_dir: str) -> list[tuple[str, str]]:
    res = []
    for g in glob.glob(os.path.join(out_dir, "**", "*.gcode"), recursive=True):
        with open(g, encoding="utf-8", errors="ignore") as fh:
            res.append((g, fh.read()))
    if res:  # the .3mf holds the same G-code again
        return res
    for z in glob.glob(os.path.join(out_dir, "**", "*.3mf"), recursive=True):
        try:
            with zipfile.ZipFile(z) as zf:
                for nm in zf.namelist():
                    if nm.endswith(".gcode"):
                        res.append((z + "!" + nm, zf.read(nm).decode("utf-8", "ignore")))
        except zipfile.BadZipFile:
            pass
    return res


def parse_gcode(text: str) -> dict:
    out: dict = {}
    for key, pat in [("time_normal", r";\s*estimated printing time \(normal mode\)\s*=\s*(.+)"),
                     ("time_total", r";\s*total estimated time\s*[:=]\s*(.+)"),
                     ("filament_g", r";\s*(?:total )?filament used \[g\]\s*=\s*([\d.,]+)"),
                     ("filament_mm", r";\s*(?:total )?filament used \[mm\]\s*=\s*([\d.,]+)"),
                     ("filament_cm3", r";\s*(?:total )?filament used \[cm3\]\s*=\s*([\d.,]+)"),
                     ("layers", r";\s*total layer number:\s*(\d+)"),
                     ("max_z", r";\s*max_z_height:\s*([\d.]+)")]:
        m = re.search(pat, text)
        if m:
            out[key] = m.group(1).strip()
    # extruded length per feature type (Orca and Creality write ;TYPE:xxx before each block, Bambu "; FEATURE: xxx")
    per: dict[str, float] = {}
    cur, e_last, rel = "unknown", 0.0, False
    for line in text.splitlines():
        if line.startswith((";TYPE:", "; FEATURE:")):
            cur = line.split(":", 1)[1].strip(); continue
        if line.startswith("M83"):
            rel = True
        elif line.startswith("M82"):
            rel = False
        if line.startswith(("G1 ", "G2 ", "G3 ", "G0 ")) and " E" in line:
            m = re.search(r"\sE(-?[\d.]+)", line)
            if not m:
                continue
            e = float(m.group(1))
            d = e if rel else e - e_last
            e_last = e if not rel else e_last
            if d > 0:
                per[cur] = per.get(cur, 0.0) + d
        elif line.startswith("G92") and " E" in line:
            e_last = 0.0
    tot = sum(per.values()) or 1.0
    out["extrusion_by_type_mm"] = {k: round(v, 1) for k, v in sorted(per.items(), key=lambda kv: -kv[1])}
    sup = sum(v for k, v in per.items() if "upport" in k)
    # no feature names in the file: the share is unknown, not zero
    out["support_share_pct"] = round(100 * sup / tot, 2) if set(per) - {"unknown"} else None
    return out


# ---------------- slicing ----------------
def slice_models(stls: list[str], machine: str, process: str, filament: str, overrides: dict | None,
                 out_dir: str, arrange: bool = False, timeout_s: int = 900) -> dict:
    exe = find_orca()
    if not exe:
        return {"ok": False, "error": "OrcaSlicer not found. Install it (free, github.com/SoftFever/OrcaSlicer) or set ORCA_EXE."}
    stls = [os.path.abspath(s) for s in stls]
    out_dir = os.path.abspath(out_dir)
    os.makedirs(out_dir, exist_ok=True)
    work = tempfile.mkdtemp(prefix="slicer_mcp_", dir=out_dir)
    m, p, f = flatten("machine", machine), flatten("process", process), flatten("filament", filament)
    # Vendor start/end G-code can use slicer-specific variables (Creality: {if multicolor_method} ...) that OrcaSlicer rejects.
    # Replace it with a plain heat-home-purge start and a simple end; slicing, time and filament are unaffected
    # apart from the start routine itself (about a minute).
    replaced = []
    for d in (m, f, p):
        for k in list(d):
            if k.endswith("_gcode") and isinstance(d[k], str) and d[k].strip():
                replaced.append(k); d[k] = ""
            elif k.endswith("_gcode") and isinstance(d[k], list):
                replaced.append(k); d[k] = [""] * len(d[k])
    m["machine_start_gcode"] = ("G28\nM140 S[bed_temperature_initial_layer_single]\n"
                                "M104 S[nozzle_temperature_initial_layer]\nM190 S[bed_temperature_initial_layer_single]\n"
                                "M109 S[nozzle_temperature_initial_layer]\nG92 E0\n")
    m["machine_end_gcode"] = "M104 S0\nM140 S0\nM107\nG28 X Y\nM84\n"
    for k, v in (overrides or {}).items():
        (m if k in m else f if k in f else p)[k] = v
    paths = {}
    for nm, d in (("machine", m), ("process", p), ("filament", f)):
        paths[nm] = os.path.join(work, nm + ".json")
        with open(paths[nm], "w", encoding="utf-8") as fh:
            json.dump(d, fh, indent=1)
    cmd = [exe, "--slice", "0", "--load-settings", paths["machine"] + ";" + paths["process"],
           "--load-filaments", paths["filament"], "--outputdir", work, "--export-3mf", "result.3mf"]  # a name only: OrcaSlicer puts it in outputdir, a full path fails with code -13
    if arrange:
        cmd += ["--arrange", "1"]
    cmd += list(stls)
    t0 = time.time()
    try:
        r = subprocess.run(cmd, capture_output=True, text=True, timeout=timeout_s, cwd=work)
        rc, so, se = r.returncode, r.stdout, r.stderr
    except subprocess.TimeoutExpired as ex:
        return {"ok": False, "error": f"timeout after {timeout_s} s", "cmd": cmd, "stdout": str(ex.stdout)[-2000:]}
    g = _gcode_texts(work)
    res = {"ok": bool(g) and rc == 0, "returncode": rc, "seconds": round(time.time() - t0, 1), "work_dir": work,
           "profiles": {"machine": machine, "process": process, "filament": filament, "overrides": overrides or {},
                        "custom_gcode_replaced": sorted(set(replaced))},
           "plates": [dict(file=fn, **parse_gcode(tx)) for fn, tx in g]}
    log = (so or "") + "\n" + (se or "")
    res["warnings"] = [ln.strip() for ln in log.splitlines()
                       if re.search(r"warn|error|floating|overhang|outside|exceed|collision|empty", ln, re.I)][:40]
    if not res["ok"]:
        res["error"] = f"OrcaSlicer ended with code {rc}" + (", its result may be incomplete" if g else ", nothing was sliced")
        res["log_tail"] = log[-3000:]
    return res
