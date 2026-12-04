"""Build the blank-flange variants as single-solid STEP files for Inventor Nastran (support model A).

    py inn_models.py [case ...]     cases: plain grid cross ibeam_r icross_r (default all)
    ibeam_r / icross_r = real 305x165x40 UB with 8.9 mm root radii (steel_sections.py). ibeam / icross = the old
    three-rectangle beams with sharp corners, kept only to compare

Plate = results_example/example_plate.stp (OD 1943.1, t 45, 40 x 38.1 on PCD 1860.55, Ø1600 split on the wet
face z = 45). Stiffeners on the dry face (z <= 0), fused to the plate (welds idealised as a full bond).
Split faces added for the Inventor Nastran boundary conditions (support model A of bolted_plate_support_fea.py):
  - dry face z = 0: washer annulus Ø66 round every hole  -> total bolt load W as pressure
  - wet face z = 45: gasket reaction circle G = Ø1711 (an edge) -> uz = 0 on that line
  - wet face z = 45: Ø10 disk at the centre -> ux = uy = 0 ; Ø10 disk at (830, 0) -> uy = 0 (rigid-body modes only)
Output: results_example/inventor_nastran/<case>/<case>.stp and geometry.json (holes, stiffener mass).
"""
import json
import math
import os
import sys

import gmsh

import steel_sections

ROOT = os.path.dirname(os.path.abspath(__file__))
STEP = os.path.join(ROOT, "results_example", "example_plate.stp")
OUT = os.path.join(ROOT, "results_example", "inventor_nastran")
T, HOLE, PCD, OD = 45.0, 38.1, 1860.55, 1943.1
WASHER, G = 66.0, 1711.0

# stiffener sizes (mm)
GRID = dict(t=25.0, h=200.0)       # '#' grid: 4 flat bars
CROSS = dict(t=30.0, h=250.0)      # '+' cross: 2 flat bars (longer span per bar than the grid -> bigger section)
UB = dict(h=303.4, b=165.0, tw=6.0, tf=10.2, half=885.0)  # 305x165x40 UB, ends inside the nuts


def _bar(occ, along, offset, t, h, r_end=960.0, snipe=50.0):
    L = math.sqrt(r_end ** 2 - offset ** 2)
    pts = [(-L, 0), (L, 0), (L, -(h - snipe)), (L - snipe, -h), (-L + snipe, -h), (-L, -(h - snipe))]
    p = [occ.addPoint(x, -t / 2, z) for x, z in pts]
    lines = [occ.addLine(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
    s = occ.addPlaneSurface([occ.addCurveLoop(lines)])
    v = [e for e in occ.extrude([(2, s)], 0, t, 0) if e[0] == 3]
    occ.translate(v, 0, offset, 0)
    if along == "y":
        occ.rotate(v, 0, 0, 0, 0, 0, 1, math.pi / 2)
    return v


def ibeam(occ):
    h, b, tw, tf, half = UB["h"], UB["b"], UB["tw"], UB["tf"], UB["half"]
    return [(3, occ.addBox(-half, -b / 2, -tf, 2 * half, b, tf)),
            (3, occ.addBox(-half, -tw / 2, -(h - tf), 2 * half, tw, h - 2 * tf)),
            (3, occ.addBox(-half, -b / 2, -h, 2 * half, b, tf))]


def stiffeners(case, occ):
    if case == "plain":
        return []
    if case == "grid":
        a = PCD / 2 * math.sin(math.radians(18.0))  # 287.5: bars cross the bolt circle in bolt gaps
        return (_bar(occ, "x", a, **GRID) + _bar(occ, "x", -a, **GRID) + _bar(occ, "y", a, **GRID)
                + _bar(occ, "y", -a, **GRID))
    if case == "cross":
        return _bar(occ, "x", 0.0, **CROSS) + _bar(occ, "y", 0.0, **CROSS)
    if case == "ibeam":
        return ibeam(occ)
    if case == "ibeam_r":
        return steel_sections.ub_beam(occ, "305x165x40", UB["half"])
    if case == "icross_r":
        a = steel_sections.ub_beam(occ, "305x165x40", UB["half"])
        b = steel_sections.ub_beam(occ, "305x165x40", UB["half"])
        occ.rotate(b, 0, 0, 0, 0, 0, 1, math.pi / 2)
        return a + b
    if case == "ibeam_s":
        return steel_sections.ub_beam_smooth(occ, "305x165x40")
    if case == "icross_s":
        a = steel_sections.ub_beam_smooth(occ, "305x165x40")
        b = steel_sections.ub_beam_smooth(occ, "305x165x40")
        occ.rotate(b, 0, 0, 0, 0, 0, 1, math.pi / 2)
        return a + b
    if case == "icross_f":
        a = steel_sections.ub_beam_smooth(occ, "305x165x40", steel_sections.END_F)
        b = steel_sections.ub_beam_smooth(occ, "305x165x40", steel_sections.END_F)
        occ.rotate(b, 0, 0, 0, 0, 0, 1, math.pi / 2)
        return a + b + steel_sections.flange_corner_plates(occ, "305x165x40")
    if case == "f3":  # three parallel flat bars, no crossings
        a = PCD / 2 * math.sin(math.radians(18.0))
        return _bar(occ, "x", 0.0, 25.0, 200.0) + _bar(occ, "x", a, 25.0, 200.0) + _bar(occ, "x", -a, 25.0, 200.0)
    if case in ("i2", "i3"):  # parallel UBs, plain square-cut ends, end corners at r 889
        a = PCD / 2 * math.sin(math.radians(18.0))
        sec = {"i2": "305x165x54", "i3": "203x133x25"}[case]
        out = []
        for off in {"i2": (a, -a), "i3": (0.0, a, -a)}[case]:
            half = math.floor(math.sqrt(889.0 ** 2 - (abs(off) + steel_sections.UB[sec]["b"] / 2) ** 2))
            v = steel_sections.ub_beam(occ, sec, half)
            occ.translate(v, 0, off, 0)
            out += v
        return out
    if case == "icross":
        a, b = ibeam(occ), ibeam(occ)
        occ.rotate(b, 0, 0, 0, 0, 0, 1, math.pi / 2)
        return a + b
    raise SystemExit(case)


def build(case):
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add(case)
    occ = gmsh.model.occ
    occ.importShapes(STEP)
    occ.synchronize()
    plate = max(gmsh.model.getEntities(3), key=lambda v: occ.getMass(*v))
    plate_mass = occ.getMass(*plate) * 7.85e-6
    holes = []
    for dim, tag in gmsh.model.getBoundary([plate], oriented=False):
        x0, y0, z0, x1, y1, z1 = gmsh.model.getBoundingBox(dim, tag)
        if gmsh.model.getType(dim, tag) == "Cylinder" and abs((x1 - x0) - HOLE) < 0.1:
            holes.append(((x0 + x1) / 2, (y0 + y1) / 2))
    st = stiffeners(case, occ)
    stiff_mass = 0.0
    if st:
        if len(st) > 1:
            st, _ = occ.fuse(st[:1], st[1:])
        occ.synchronize()
        stiff_mass = sum(occ.getMass(*v) for v in st) * 7.85e-6
        body, _ = occ.fuse([plate], st)
    else:
        body = [plate]
    occ.synchronize()
    curves = [(1, occ.addCircle(x, y, 0.0, WASHER / 2)) for x, y in holes]
    curves += [(1, occ.addCircle(0, 0, T, G / 2))]  # line support (an SPC band would clamp the plate)
    # the fuse with the stiffeners merges the coplanar wet-face faces and LOSES the user's Ø1600 split -> re-split
    curves += [(1, occ.addCircle(0, 0, T, 800.0))]
    curves += [(1, occ.addCircle(0, 0, T, 5.0)), (1, occ.addCircle(830.0, 0, T, 5.0))]
    out, _ = occ.fragment(body, curves)
    occ.synchronize()
    vols = [e for e in out if e[0] == 3]
    assert len(vols) == 1, vols
    keep = set()
    for d, t in gmsh.model.getBoundary(vols, combined=False, oriented=False, recursive=True):
        keep.add((d, t))
    faces = gmsh.model.getBoundary(vols, combined=False, oriented=False)
    edges = set()
    for f in faces:
        for e in gmsh.model.getBoundary([f], combined=False, oriented=False):
            edges.add((e[0], abs(e[1])))
    free = [e for e in gmsh.model.getEntities(1) if e not in edges]
    if free:
        occ.remove(free, recursive=True)
        occ.synchronize()
    for dim in (2, 1, 0):  # e.g. arc-centre points: a leftover entity makes Inventor import the STEP as an assembly
        used = {2: {abs(t) for _, t in faces}, 1: {t for _, t in edges}, 0: {t for d_, t in keep if d_ == 0}}[dim]
        stray = [e for e in gmsh.model.getEntities(dim) if e[1] not in used]
        if stray:
            print("  removing stray entities, dim", dim, len(stray))
            occ.remove(stray)
            occ.synchronize()
    assert len(gmsh.model.getEntities(3)) == 1
    d = os.path.join(OUT, case)
    os.makedirs(d, exist_ok=True)
    path = os.path.join(d, case + ".stp")
    gmsh.write(path)
    info = {"case": case, "step": path, "holes_xy": holes, "plate_kg": round(plate_mass, 1),
            "stiffener_kg": round(stiff_mass, 1), "faces": len(faces),
            "sizes": {"grid": GRID, "cross": CROSS, "ub": UB}.get(
                "ub" if case.startswith("i") else case, {}),
            "end": steel_sections.END_F if case.endswith("_f") else steel_sections.END if case.endswith("_s") else "square cut at r 885" if case[0] == "i" else None,
            "section": steel_sections.UB["305x165x40"] if case.endswith(("_r", "_s", "_f")) else None}
    json.dump(info, open(os.path.join(d, "geometry.json"), "w"), indent=1)
    gmsh.finalize()
    print(case, "faces", len(faces), "plate kg", info["plate_kg"], "stiff kg", info["stiffener_kg"], path)


if __name__ == "__main__":
    for c in sys.argv[1:] or ["plain", "grid", "cross", "ibeam_r", "icross_r"]:
        build(c)
