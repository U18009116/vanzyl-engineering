"""Numeric results from an Inventor Nastran analysis.

Inventor Nastran writes results only as PLOT (binary .FNO), and its iLogic API gives no result values
(GetResultMaxTotalDisplacement_ throws inside the add-in on 2027). So: copy the .nas that Inventor Nastran wrote,
switch the output requests to PRINT (all nodes, or only nodes/elements near given points), re-solve it with the
same Autodesk Nastran solver (Nastran.exe, ~seconds-minutes) and parse the .OUT.
The model, mesh, loads and BCs are exactly Inventor Nastran's; only the output requests change.

Units: the deck's PARAM,UNITS (CM = cgs: cm, dyn/cm2 (Ba); MM; M; IN) is converted to mm and MPa.
"""
from __future__ import annotations

import math
import os
import re
import shutil
import subprocess
import time

NASTRAN = (sorted(__import__("glob").glob(os.path.join(os.environ.get("ProgramFiles", r"C:\Program Files"), "Autodesk", "Inventor Nastran " + os.environ.get("FEA_AUTODESK_YEAR", "*"), "Nastran", "Nastran.exe")))
           or [r"C:\Program Files\Autodesk\Inventor Nastran 2027\Nastran\Nastran.exe"])[-1]
# length unit -> mm, stress unit -> MPa
UNITS = {"CM": (10.0, 1e-7), "MM": (1.0, 1.0), "M": (1000.0, 1e-6), "IN": (25.4, 6.894757e-3)}


def nfloat(s: str) -> float:
    """Nastran real: '9.966593804530+0', '-1.2-3', '1.0E+6', '0.0'."""
    s = s.strip().replace("D", "E")
    if not s:
        return 0.0
    m = re.match(r"^([+-]?[\d.]+)([+-]\d+)$", s)
    if m and "E" not in s.upper():
        return float(f"{m.group(1)}E{m.group(2)}")
    return float(s)


def read_deck(nas: str):
    """Returns units, grids {id: (x,y,z) deck units}, tets {eid: [nodes]} (corner nodes first)."""
    units = "MM"
    grids, tets = {}, {}
    with open(nas, errors="replace") as fh:
        lines = fh.readlines()
    i = 0
    while i < len(lines):
        ln = lines[i]
        if ln.startswith("PARAM,UNITS") or ln.startswith("PARAM, UNITS"):
            units = ln.split(",")[2].strip().upper()
        elif ln.startswith("GRID*"):
            gid = int(ln[8:24])
            x, y = nfloat(ln[40:56]), nfloat(ln[56:72])
            z = nfloat(lines[i + 1][8:24])
            grids[gid] = (x, y, z)
            i += 1
        elif ln.startswith("GRID") and not ln.startswith("GRID*"):
            if "," in ln:
                p = ln.split(",")
                grids[int(p[1])] = (nfloat(p[3]), nfloat(p[4]), nfloat(p[5]))
            else:
                grids[int(ln[8:16])] = (nfloat(ln[24:32]), nfloat(ln[32:40]), nfloat(ln[40:48]))
        elif ln.startswith("CTETRA") and not ln.startswith("CTETRA*"):
            f = [ln[k:k + 8] for k in range(8, 72, 8)]
            nodes = [int(v) for v in f[2:] if v.strip()]
            if i + 1 < len(lines) and lines[i + 1][:8].strip() in ("", "+") and not lines[i + 1].startswith("$"):
                nodes += [int(lines[i + 1][k:k + 8]) for k in range(8, 72, 8) if lines[i + 1][k:k + 8].strip()]
                i += 1
            tets[int(f[0])] = nodes
        i += 1
    return units, grids, tets


def _set_lines(sid: int, ids) -> str:
    ids = sorted(ids)
    chunks = [",".join(map(str, ids[k:k + 12])) for k in range(0, len(ids), 12)]
    return f"SET {sid} = " + ",\n  ".join(chunks) + "\n"


def make_print_deck(nas: str, out_nas: str, points_mm=None, radius_mm: float = 0.0, stress: bool = True):
    """Write a copy of `nas` with PRINT requests. points_mm None -> all nodes/elements (big .OUT on big models)."""
    units, grids, tets = read_deck(nas)
    L, _ = UNITS.get(units, (1.0, 1.0))
    node_sel = elem_sel = None
    picked = []
    if points_mm:
        node_sel = set()
        for p in points_mm:
            pd = [c / L for c in p]
            dist = sorted(((math.dist(pd, xyz), g) for g, xyz in grids.items()))
            near = [g for d, g in dist if d * L <= radius_mm] if radius_mm else []
            near = near or [dist[0][1]]
            node_sel.update(near)
            picked.append({"point_mm": p, "nearest_node": dist[0][1], "distance_mm": round(dist[0][0] * L, 4),
                           "nodes_in_radius": len(near)})
        elem_sel = {e for e, ns in tets.items() if node_sel.intersection(ns[:4])}
    with open(nas, errors="replace") as fh:
        txt = fh.read()
    head, sep, bulk = txt.partition("BEGIN BULK")
    out = []
    sets = ""
    if node_sel is not None:
        sets += _set_lines(901, node_sel)
        sets += _set_lines(902, elem_sel or {1})
    for ln in head.splitlines():
        u = ln.strip().upper()
        if u.startswith("DISPLACEMENT"):
            out.append(f"DISPLACEMENT(PRINT) = {'901' if node_sel is not None else 'ALL'}")
        elif u.startswith("STRESS"):
            if stress:
                out.append(f"STRESS(PRINT,CORNER) = {'902' if node_sel is not None else 'ALL'}")
        elif u.startswith("SPCFORCES"):
            out.append("SPCFORCES(PRINT) = ALL")
        elif u == "CEND":
            out.append(ln)
            if sets:
                out.append(sets.rstrip("\n"))
        else:
            out.append(ln)
    with open(out_nas, "w") as fh:
        fh.write("\n".join(out) + "\n" + sep + bulk)
    return units, picked, node_sel


def full_env() -> dict:
    """The user's complete environment. MCP clients may start the server with a stripped environment, and then
    Nastran.exe fails with 'FATAL ERROR S1121: INVALID LICENSE FOR ANALYSIS OR FEATURE TYPE'."""
    env = {}
    try:
        import win32api
        import win32con
        import win32profile
        import win32security
        tok = win32security.OpenProcessToken(win32api.GetCurrentProcess(),
                                             win32con.TOKEN_QUERY | win32con.TOKEN_DUPLICATE)
        env.update(win32profile.CreateEnvironmentBlock(tok, False))
    except Exception:  # noqa: BLE001
        pass
    env.update(os.environ)
    # The block can hold unexpanded values like '%SystemDrive%\ProgramData' and lack SYSTEMDRIVE; Nastran's
    # scratch folder is under ProgramData, so expand them.
    up = {k.upper(): k for k in env}
    if "SYSTEMDRIVE" not in up:
        env["SYSTEMDRIVE"] = env.get(up.get("SYSTEMROOT", ""), r"C:\WINDOWS")[:2]
    look = {k.upper(): v for k, v in env.items()}
    for _ in range(3):
        for k, v in list(env.items()):
            if isinstance(v, str) and "%" in v:
                env[k] = re.sub(r"%([^%]+)%", lambda m: look.get(m.group(1).upper(), m.group(0)), v)
        look = {k.upper(): v for k, v in env.items()}
    return env


def run(nas: str, timeout: float = 3600) -> dict:
    wd, name = os.path.split(os.path.abspath(nas))
    base = os.path.splitext(name)[0]
    for f in os.listdir(wd):
        if f.lower().startswith(base.lower() + ".") and not f.lower().endswith(".nas"):
            try:
                os.remove(os.path.join(wd, f))
            except OSError:
                pass
    t0 = time.time()
    with open(os.path.join(wd, base + "_console.txt"), "w") as log:
        p = subprocess.Popen([NASTRAN, name], cwd=wd, stdout=log, stderr=subprocess.STDOUT,
                             creationflags=0x08000000, env=full_env())
    status = "timeout"
    out = None
    while time.time() - t0 < timeout:
        cands = [f for f in os.listdir(wd) if f.lower() == base.lower() + ".out"]
        out = os.path.join(wd, cands[0]) if cands else None
        if p.poll() is not None:
            status = f"exit {p.returncode}"
            break
        if out:
            tail = open(out, errors="ignore").read()[-3000:]
            if "TOTAL FATAL ERRORS" in tail:
                time.sleep(5)
                if p.poll() is None:
                    p.kill()
                status = "done"
                break
        time.sleep(2)
    else:
        p.kill()
    txt = open(out, errors="ignore").read() if out and os.path.exists(out) else ""
    ok = "TERMINATED NORMALLY" in txt
    fatal = re.findall(r"FATAL ERROR.*", txt)[:5]
    return {"out": out, "seconds": round(time.time() - t0, 1), "status": status, "normal": ok, "fatal": fatal}


RX_DISP = re.compile(r"^\s*(\d+)\s+\d+\s+(\S+)\s+(\S+)\s+(\S+)\s+\S+\s+\S+\s+\S+\s*$")
RX_STRESS = re.compile(r"^\s*(?:(\d+)\s+)?(CENTER|\d+)\s+X\s*(\S+)\s+XY\s*(\S+)\s+A\s*(\S+)\s+LX.*?"
                       r"(-?\d\.\d+E[+-]\d+)\s+(-?\d\.\d+E[+-]\d+)\s*$")


def parse_out(out: str, units: str):
    """{grid: (ux,uy,uz) mm}, {grid: max corner von Mises MPa}, {grid: mean corner VM MPa}, max centre VM."""
    L, S = UNITS.get(units, (1.0, 1.0))
    disp, vm_max, vm_sum, vm_n = {}, {}, {}, {}
    blk = None
    centre_max = (0.0, None)
    eid = None
    with open(out, errors="ignore") as fh:
        for ln in fh:
            if "D I S P L A C E M E N T" in ln:
                blk = "d"
                continue
            if "S T R E S S" in ln and "T E T" in ln:
                blk = "s"
                continue
            if "S P C" in ln or "F O R C E S" in ln:
                blk = None
            if blk == "d":
                m = RX_DISP.match(ln)
                if m:
                    try:
                        disp[int(m.group(1))] = tuple(float(v) * L for v in m.groups()[1:4])
                    except ValueError:
                        pass
            elif blk == "s":
                m = RX_STRESS.match(ln)
                if m:
                    if m.group(1):
                        eid = int(m.group(1))
                    vm = float(m.group(7)) * S
                    if m.group(2) == "CENTER":
                        if vm > centre_max[0]:
                            centre_max = (vm, eid)
                    else:
                        g = int(m.group(2))
                        vm_max[g] = max(vm_max.get(g, 0.0), vm)
                        vm_sum[g] = vm_sum.get(g, 0.0) + vm
                        vm_n[g] = vm_n.get(g, 0) + 1
    vm_avg = {g: vm_sum[g] / vm_n[g] for g in vm_sum}
    return disp, vm_max, vm_avg, centre_max


def point_results(nas: str, work_dir: str, points_mm=None, radius_mm: float = 0.0, timeout: float = 3600) -> dict:
    os.makedirs(work_dir, exist_ok=True)
    name = "print_" + os.path.splitext(os.path.basename(nas))[0] + ".nas"
    pn = os.path.join(work_dir, name)
    units, picked, node_sel = make_print_deck(nas, pn, points_mm, radius_mm)
    r = run(pn, timeout)
    res = {"deck_units": units, "print_deck": pn, "run": r}
    if not r["out"] or not r["normal"]:
        return res
    disp, vm_max, vm_avg, cmax = parse_out(r["out"], units)
    _, grids, _ = read_deck(nas)
    L, _ = UNITS.get(units, (1.0, 1.0))
    umag = {g: math.sqrt(sum(c * c for c in d)) for g, d in disp.items()}
    if disp:
        gmax = max(umag, key=umag.get)
        res["max_total_displacement_mm"] = {"value": round(umag[gmax], 5), "node": gmax,
                                            "xyz_mm": [round(c * L, 3) for c in grids[gmax]],
                                            "u_mm": [round(c, 5) for c in disp[gmax]]}
    if vm_max:
        gs = max(vm_max, key=vm_max.get)
        res["max_corner_von_mises_MPa"] = {"value": round(vm_max[gs], 3), "node": gs,
                                           "nodal_average_MPa": round(vm_avg[gs], 3),
                                           "xyz_mm": [round(c * L, 3) for c in grids[gs]]}
        res["max_element_centre_von_mises_MPa"] = {"value": round(cmax[0], 3), "element": cmax[1]}
    if points_mm:
        pts = []
        for p in picked:
            g = p["nearest_node"]
            q = dict(p)
            q["xyz_mm"] = [round(c * L, 3) for c in grids[g]]
            if g in disp:
                q["u_mm"] = [round(c, 5) for c in disp[g]]
                q["u_total_mm"] = round(umag[g], 5)
            if g in vm_max:
                q["von_mises_max_corner_MPa"] = round(vm_max[g], 3)
                q["von_mises_nodal_avg_MPa"] = round(vm_avg[g], 3)
            if radius_mm and node_sel:
                near = [n for n in node_sel if math.dist([c * L for c in grids[n]], p["point_mm"]) <= radius_mm]
                if near and any(n in vm_avg for n in near):
                    q["von_mises_nodal_avg_max_in_radius_MPa"] = round(max(vm_avg.get(n, 0) for n in near), 3)
            pts.append(q)
        res["points"] = pts
    return res
