"""blank flange with stiffeners on the outside (z <= 0) face: CalculiX run built on plate_pressure_fea.py.

Usage:
    py stiffened_fea.py ibeam|ribs --out DIR [plate_pressure_fea options...]
      ibeam : one 305x165x40 UB across the diameter on the 0 deg line (mid-gap), ends at r = 885 mm (inside the nuts)
      ribs  : 20 radial flat bars 20 x 200 at 0, 18, ... deg (every second bolt gap), r 290..960 with a 50 mm 45 deg
              snipe at the outer free corner, hub ring OD 600 x 25 wall x 200 high
Stiffeners are fused to the plate (welds idealised as a full bond over the contact area). Same pins and pressure as
the unstiffened study. Extra outputs: linearised stress in line with EVERY hole (r = 908.2) and the peak von Mises in
the stiffeners. The plate's own faces are found with the plate thickness 0..45.
"""
import json
import math
import os
import sys

import gmsh
import numpy as np

import plate_pressure_fea as F

if __name__ == "__main__" and (len(sys.argv) < 2 or sys.argv[1] not in ("ibeam", "ribs")):  # bolted_plate_support_fea.py imports the other shapes
    sys.exit("usage: py stiffened_fea.py ibeam|ribs --out DIR [plate_pressure_fea options...]  (the other shapes in this file are parts only)")
MODE = sys.argv.pop(1)
STIFF_SIZE = 8.0  # mm, local mesh size on the stiffener surfaces (level 0), refined with the grading
T_PLATE = 45.0
_last = {}


# ---------------------------------------------------------------- geometry
def ibeam():
    """Real rolled profile with 8.9 mm root radii (until 2026-11-24 this was three sharp-cornered rectangles)."""
    import steel_sections
    return steel_sections.ub_beam(gmsh.model.occ, "305x165x40", 885.0)


def icross():
    """Two 305x165x40 UB across the diameter on the 0 and 90 deg lines (bolt gaps), crossing at the centre (one beam
    continuous, the other in two halves welded to it - modelled fused), ends at r = 885 inside the nuts (the 165 flange
    cannot pass between the nuts)."""
    import steel_sections as ss
    occ = gmsh.model.occ
    a = ss.ub_beam_smooth(occ, "305x165x40", ss.END_F)  # final design: real profile, smooth ends, rounded crossing
    b = ss.ub_beam_smooth(occ, "305x165x40", ss.END_F)
    occ.rotate(b, 0, 0, 0, 0, 0, 1, math.pi / 2)
    vols, _ = occ.fuse(a, b + ss.flange_corner_plates(occ, "305x165x40"))
    return vols


def ribs(n=20, t=20.0, h=200.0, r0=290.0, r1=960.0, snipe=50.0, hub_od=600.0, hub_w=25.0):
    occ = gmsh.model.occ
    vols = []
    pts = [(r0, 0), (r1, 0), (r1, -(h - snipe)), (r1 - snipe, -h), (r0, -h)]
    for k in range(n):
        p = [occ.addPoint(x, -t / 2, z) for x, z in pts]
        lines = [occ.addLine(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
        s = occ.addPlaneSurface([occ.addCurveLoop(lines)])
        ex = occ.extrude([(2, s)], 0, t, 0)
        v = [e for e in ex if e[0] == 3]
        occ.rotate(v, 0, 0, 0, 0, 0, 1, math.radians(360.0 / n * k))
        vols += v
    outer = occ.addCylinder(0, 0, -h, 0, 0, h, hub_od / 2)
    inner = occ.addCylinder(0, 0, -h - 1, 0, 0, h + 2, hub_od / 2 - hub_w)
    hub, _ = occ.cut([(3, outer)], [(3, inner)])
    return vols + hub


def _bar(occ, along, offset, t, h, r_end=960.0, snipe=50.0):
    """Straight flat bar t x h under the dry face, along x ('x') or y ('y'), centre line at offset from the axis,
    ends where its centre line meets r = r_end, 45 deg snipe of the outer (free) corners."""
    L = math.sqrt(r_end ** 2 - offset ** 2)
    pts = [(-L, 0), (L, 0), (L, -(h - snipe)), (L - snipe, -h), (-L + snipe, -h), (-L, -(h - snipe))]
    p = [occ.addPoint(x, -t / 2, zz) for x, zz in pts]
    lines = [occ.addLine(p[i], p[(i + 1) % len(p)]) for i in range(len(p))]
    s = occ.addPlaneSurface([occ.addCurveLoop(lines)])
    v = [e for e in occ.extrude([(2, s)], 0, t, 0) if e[0] == 3]
    occ.translate(v, 0, offset, 0)
    if along == "y":
        occ.rotate(v, 0, 0, 0, 0, 0, 1, math.pi / 2)
    return v


def cross(t=30.0, h=250.0):
    """Two flat bars t x h across the full diameter on the 0 and 90 deg lines (both bolt gaps), crossing at the centre
    (half-lap / slotted crossing, modelled fused). Easy to make: 4 cuts, 2 slots, straight fillet welds."""
    occ = gmsh.model.occ
    vols, _ = occ.fuse(_bar(occ, "x", 0.0, t, h), _bar(occ, "y", 0.0, t, h))
    return vols


def grid(t=25.0, h=200.0, a=930.275 * math.sin(math.radians(18.0))):
    """'#' grid: 4 flat bars t x h at x = +/-a and y = +/-a (a = 287.4: each bar crosses the bolt circle in the 18 deg /
    72 deg bolt gaps), 4 slotted crossings, ends at r = 960."""
    occ = gmsh.model.occ
    bars = _bar(occ, "x", a, t, h) + _bar(occ, "x", -a, t, h) + _bar(occ, "y", a, t, h) + _bar(occ, "y", -a, t, h)
    vols, _ = occ.fuse(bars[:1], bars[1:])
    return vols


OFF = [930.275 * math.sin(math.radians(9.0 * k)) for k in range(8)]  # bolt-gap offsets 0, 145.5, 287.5, 422.3 ...


def ipar():
    """Parallel UBs through bolt gaps (no crossings). Env: IB_SECTION, IB_GAPS (e.g. 1,3), IB_DOUBLER, IB_DEPTH_END."""
    import steel_sections as ss
    occ, ev = gmsh.model.occ, os.environ
    gaps = [int(k) for k in ev.get("IB_GAPS", "1,3").split(",")]
    offs = [o for k in gaps for o in ([OFF[k], -OFF[k]] if k else [0.0])]
    return ss.ub_parallel(occ, ev.get("IB_SECTION", "254x146x31"), offs, float(ev.get("IB_DOUBLER", "10")),
                          float(ev.get("IB_DEPTH_END", "120")))


def isq():
    """CHEAP: parallel UBs with plain square-cut ends (no shaping), end corners at r = 889 (inside the Ø66 washers).
    Env IB_SECTION, IB_GAPS."""
    import steel_sections as ss
    occ, ev = gmsh.model.occ, os.environ
    sec = ev.get("IB_SECTION", "203x133x25")
    b, out = ss.UB[sec]["b"], []
    for k in [int(q) for q in ev.get("IB_GAPS", "2").split(",")]:
        for off in ([OFF[k], -OFF[k]] if k else [0.0]):
            half = math.floor(math.sqrt(889.0 ** 2 - (abs(off) + b / 2) ** 2))
            v = ss.ub_beam(occ, sec, half)
            occ.translate(v, 0, off, 0)
            out += v
    return out


def fpar():
    """CHEAP: parallel flat bars on edge, no crossings. Env FB_T, FB_H, IB_GAPS."""
    occ, ev = gmsh.model.occ, os.environ
    out = []
    for k in [int(q) for q in ev.get("IB_GAPS", "0,2").split(",")]:
        for off in ([OFF[k], -OFF[k]] if k else [0.0]):
            out += _bar(occ, "x", off, float(ev.get("FB_T", "25")), float(ev.get("FB_H", "200")))
    return out


def igrid():
    """# grid of 4 UBs at +/-287.5 in both directions. Env as ipar."""
    import steel_sections as ss
    ev = os.environ
    return ss.ub_grid(gmsh.model.occ, ev.get("IB_SECTION", "254x146x31"), OFF[2], float(ev.get("IB_DOUBLER", "10")),
                      float(ev.get("IB_DEPTH_END", "120")))


def load_geometry(step, split_dia, hole_dia):
    occ = gmsh.model.occ
    occ.importShapes(step)
    occ.synchronize()
    plate = max(gmsh.model.getEntities(3), key=lambda v: occ.getMass(*v))
    stiff = ibeam() if MODE == "ibeam" else ribs()
    out, omap = occ.fragment([plate], stiff)
    occ.synchronize()
    main = omap[0][0]  # the plate (fragment keeps every face, incl. the Ø1600 split, and shares interface nodes)
    others = [v for v in out if v != main]
    _last["vols"] = [t for _, t in out]
    holes, split, stiff_faces = [], None, []
    for dim, tag in gmsh.model.getBoundary(others, oriented=False, combined=False):
        stiff_faces.append(abs(tag))
    for dim, tag in gmsh.model.getBoundary([main], oriented=False):
        x0, y0, z0, x1, y1, z1 = gmsh.model.getBoundingBox(dim, tag)
        kind = gmsh.model.getType(dim, tag)
        if kind == "Cylinder" and abs((x1 - x0) - hole_dia) < 0.1 and abs((y1 - y0) - hole_dia) < 0.1 \
                and abs((z1 - z0) - T_PLATE) < 0.1:
            holes.append((tag, ((x0 + x1) / 2, (y0 + y1) / 2)))
        elif kind == "Plane" and abs(z1 - z0) < 0.1 and abs(0.5 * (z0 + z1) - T_PLATE) < 0.1 \
                and abs((x1 - x0) - split_dia) < 2.0:
            split = tag
    if len(holes) != 40 or split is None:
        raise SystemExit(f"holes {len(holes)}, split {split}")
    _last["stiff_faces"] = sorted(set(stiff_faces))
    _last["vol"] = sum(occ.getMass(*v) for v in out)
    print(f"  volumes {len(out)}, stiffener faces {len(_last['stiff_faces'])}, total volume {_last['vol']/1e6:.1f} dm3")
    return main, holes, split, None, (0.0, T_PLATE), True


def mesh_model(main, holes, h, a):
    gmsh.model.mesh.clear()
    for fid in list(gmsh.model.mesh.field.list()):
        gmsh.model.mesh.field.remove(fid)
    f = gmsh.model.mesh.field
    slope = a.grading - 1.0
    f.add("Distance", 1)
    f.setNumbers(1, "SurfacesList", [t for t, _ in holes])
    f.setNumber(1, "Sampling", 60)
    f.add("MathEval", 2)
    f.setString(2, "F", f"min({h}, {a.hole_size} + {slope}*F1)")
    f.add("Distance", 3)
    f.setNumbers(3, "SurfacesList", _last["stiff_faces"])
    f.setNumber(3, "Sampling", 30)
    f.add("MathEval", 4)
    f.setString(4, "F", f"min({h}, {_last['stiff_size']} + {slope}*F3)")
    f.add("Min", 5)
    f.setNumbers(5, "FieldsList", [2, 4])
    f.setAsBackgroundMesh(5)
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", min(a.hole_size, _last["stiff_size"], a.min_size * h))
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", round(360.0 / a.turn_angle))
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("Mesh.ElementOrder", 2)
    gmsh.option.setNumber("Mesh.SecondOrderLinear", 0)
    gmsh.option.setNumber("Mesh.HighOrderOptimize", 1)
    gmsh.option.setNumber("General.NumThreads", a.threads)
    gmsh.model.mesh.generate(3)


def tet10(main):
    """All volumes (plate + stiffeners), conformal mesh."""
    et, cn = [], []
    for v in _last["vols"]:
        types, tags, nodes = gmsh.model.mesh.getElements(3, v)
        i = list(types).index(11)
        et.append(np.asarray(tags[i], dtype=np.int64))
        cn.append(np.asarray(nodes[i], dtype=np.int64).reshape(-1, 10)[:, F.GMSH_TO_CCX_TET10])
    return np.concatenate(et), np.vstack(cn)


_read_frd = F.read_frd


def read_frd(path, max_tag):
    d, s, fo = _read_frd(path, max_tag)
    _last["stress"] = s
    return d, s, fo


_solve_level = F.solve_level


def solve_level(level, h, geo, a, workdir):
    sizes = {"ibeam": [8.0, 8.0 / 1.5, 8.0 / 2.25], "ribs": [14.0, 11.0, 8.5]}[MODE]
    _last["stiff_size"] = sizes[min(level, 2)]
    res, post = _solve_level(level, h, geo, a, workdir)
    coords, conn, vm, stress = post["coords"], post["conn"], post["vm"], _last["stress"]
    rr = res["edge_probe_radius_mm"]
    per = []
    for _, (xc, yc) in geo[1]:
        th = math.atan2(yc, xc)
        L = F.linearise(coords, conn, stress, (rr * math.cos(th), rr * math.sin(th)), 0.0, T_PLATE, n=21)
        per.append({"angle_deg": round(math.degrees(th) % 360, 2), "surface_vm_z0":
                    post["unl"].at(vm, rr * math.cos(th), rr * math.sin(th)),
                    "lin_vm_max": max(L["vm_linearised_z0_MPa"], L["vm_linearised_z1_MPa"]),
                    "radial_bending": L["radial_bending_MPa"]})
    res["per_hole"] = per
    res["in_line_lin_max_MPa"] = max(p["lin_vm_max"] for p in per)
    res["in_line_lin_min_MPa"] = min(p["lin_vm_max"] for p in per)
    res["in_line_surface_max_MPa"] = max(p["surface_vm_z0"] for p in per)
    tags = post["node_tags"]
    z = coords[tags, 2]
    sel = tags[z < -1.0]
    i = sel[int(np.nanargmax(vm[sel]))]
    res["stiffener_max_vm_MPa"] = float(vm[i])
    res["stiffener_max_vm_at_mm"] = [round(float(v), 1) for v in coords[i]]
    plate = tags[(z > -1e-6)]
    r = np.hypot(coords[plate, 0], coords[plate, 1])
    sel2 = plate[r < 880.0]
    j = sel2[int(np.nanargmax(vm[sel2]))]
    res["plate_max_vm_inside_r880_MPa"] = float(vm[j])
    res["plate_max_vm_inside_r880_at_mm"] = [round(float(v), 1) for v in coords[j]]
    res["model_volume_mm3"] = _last["vol"]
    print(f"   in-line linearised {res['in_line_lin_min_MPa']:.0f}..{res['in_line_lin_max_MPa']:.0f}, "
          f"stiffener max {res['stiffener_max_vm_MPa']:.0f} at {res['stiffener_max_vm_at_mm']}, "
          f"plate max r<880 {res['plate_max_vm_inside_r880_MPa']:.0f} at {res['plate_max_vm_inside_r880_at_mm']}",
          flush=True)
    return res, post


F.load_geometry = load_geometry
F.mesh_model = mesh_model
F.read_frd = read_frd
F.tet10 = tet10
F.solve_level = solve_level

if __name__ == "__main__":
    F.main()
