"""Example study: static FEA of a pin in a hook, CalculiX only.

Usage: py pin_fea.py --ccx tools\\calculix\\calculix_2.23_4win\\ccx_static.exe --work <dir>
Geometry from results_geometry/geometry.txt: Ø29, z = 0..100, 2 mm chamfer at z = 0. Pin axis z, y up, load -y.
The retaining plate (z = 100..110) lies outboard of the supports and carries no bending, so it is left out.
Plates 90 c/c: centres z = 5, 95. Rings 12.5 thick: z = 0..12.5 and 87.5..100, centres 87.5 apart. Hook 16 thick, centre z = 49.

Cases: a  simply supported, radial-only line of nodes on the lower half at z = 5, 95; load z = 42..58
       b  both end sections fully fixed at z = 5, 95; same load
       c  real span: radial-only line on the lower half at z = 6.25, 93.75; real hook position z = 41..57
       cb real bands: radial-only over the whole lower half of the 12.5 mm bands; real hook position
"""
import argparse
import json
import os
import shutil
import time

import gmsh
import matplotlib
import meshio
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt

import contact_common as gc

FF, P = 12557.0, 7848.0
K = P / FF
D, R, L = 29.0, 14.5, 100.0
AREA = np.pi * D ** 2 / 4
Z_EL = np.pi * D ** 3 / 32
E, NU = 190000.0, 0.3

GEO = {"g1": (5.0, 42.0, 58.0, 95.0), "g2": (6.25, 12.5, 41.0, 57.0, 87.5, 93.75)}
CASES = {
    "a": dict(geo="g1", kind="line", sup=(5.0, 95.0), load=(42.0, 58.0), title="a) Simply supported, 90 span"),
    "b": dict(geo="g1", kind="fixed", sup=(5.0, 95.0), load=(42.0, 58.0), title="b) Fixed ends, 90 span"),
    "c": dict(geo="g2", kind="line", sup=(6.25, 93.75), load=(41.0, 57.0), title="c) Real span 87.5, hook at z = 49, line supports"),
    "cb": dict(geo="g2", kind="band", sup=(6.25, 93.75), load=(41.0, 57.0), title="c band) Radial-only over the 12.5 mm bands"),
}


def build(zs):
    gmsh.clear()
    occ = gmsh.model.occ
    c1 = occ.addCone(0, 0, 0, 0, 0, 2, 12.5, R)
    c2 = occ.addCylinder(0, 0, 2, 0, 0, L - 2, R)
    vol, _ = occ.fuse([(3, c1)], [(3, c2)])
    tools = [(2, occ.addRectangle(-20, -20, z, 40, 40)) for z in zs]
    ry = occ.addRectangle(-20, -5, 0, 40, 110)
    occ.rotate([(2, ry)], 0, 0, 0, 1, 0, 0, np.pi / 2)
    occ.fragment(vol, tools + [(2, ry)])
    occ.synchronize()
    stray = [(2, t) for _, t in gmsh.model.getEntities(2) if len(gmsh.model.getAdjacencies(2, t)[0]) == 0]
    if stray:
        occ.remove(stray, recursive=True)
        occ.synchronize()
    vols = gmsh.model.getEntities(3)
    if len(vols) != 2 * (len(zs) + 1):
        raise SystemExit(f"Expected {2 * (len(zs) + 1)} volumes, got {len(vols)}")
    return vols


def cyl_surfaces(z0, z1, side):
    """Cylinder surfaces between z0 and z1 on the upper (+1) or lower (-1) half."""
    out = []
    for _, t in gmsh.model.getEntities(2):
        if gmsh.model.getType(2, t) == "Plane":
            continue
        cx, cy, cz = gmsh.model.occ.getCenterOfMass(2, t)
        if abs(abs(cy) - 2 * R / np.pi) < 0.5 and cy * side > 0 and z0 < cz < z1:
            out.append(t)
    return out


def arc_curves(zlist):
    out = []
    for _, t in gmsh.model.getEntities(1):
        bb = gmsh.model.getBoundingBox(1, t)
        if abs(bb[5] - bb[2]) < 1e-3 and any(abs(bb[2] - z) < 1e-3 for z in zlist) and bb[3] - bb[0] > 20:
            out.append(t)
    return out


def do_mesh(h, hl, surfaces, curves, threads, grading=1.4):
    gmsh.model.mesh.clear()
    f = gmsh.model.mesh.field
    for tag in list(f.list()):
        f.remove(tag)
    f.add("Distance", 1)
    f.setNumbers(1, "SurfacesList", list(surfaces))
    f.setNumbers(1, "CurvesList", list(curves))
    f.setNumber(1, "Sampling", 80)
    f.add("MathEval", 2)
    f.setString(2, "F", f"min({h}, {hl} + {grading - 1.0}*F1)")
    f.setAsBackgroundMesh(2)
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", hl)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", 16)
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("Mesh.ElementOrder", 2)
    gmsh.option.setNumber("Mesh.SecondOrderLinear", 0)
    gmsh.option.setNumber("Mesh.HighOrderOptimize", 1)
    gmsh.option.setNumber("General.NumThreads", threads)
    gmsh.model.mesh.generate(3)


def grab(vols):
    tags, xyz, _ = gmsh.model.mesh.getNodes()
    tags = np.asarray(tags, dtype=np.int64)
    xyz = np.asarray(xyz).reshape(-1, 3)
    coords = np.zeros((tags.max() + 1, 3))
    coords[tags] = xyz
    parts = [gc.tet10(v) for v in vols]
    etags = np.concatenate([p[0] for p in parts])
    conn = np.vstack([p[1] for p in parts])
    gc.check_midside(coords, conn)
    return tags, xyz, coords, etags, conn


def solve_case(name, case, mesh, a, level):
    tags, xyz, coords, etags, conn = mesh
    zl, zh = case["load"]
    p0 = FF / (D * (zh - zl))
    tris = np.vstack([gc.tri_corners(t) for t in cyl_surfaces(zl, zh, +1)])
    nodes = np.unique(tris)
    near = np.isin(conn[:, :4], nodes).sum(axis=1) >= 3
    faces = gc.pressure_faces(etags[near], conn[near], tris)

    z, rad = coords[tags, 2], np.hypot(coords[tags, 0], coords[tags, 1])
    y = coords[tags, 1]
    surf = rad > R - 0.02
    z0, z1 = case["sup"]
    if case["kind"] == "fixed":
        fixed = tags[(np.abs(z - z0) < 1e-6) | (np.abs(z - z1) < 1e-6)]
        lower, stop = None, None
    else:
        if case["kind"] == "line":
            band = (np.abs(z - z0) < 1e-6) | (np.abs(z - z1) < 1e-6)
        else:
            band = ((z >= 2.0 - 1e-6) & (z <= 12.5 + 1e-6)) | ((z >= 87.5 - 1e-6) & (z <= L + 1e-6))
        lower = tags[surf & band & (y <= 1e-6)]
        at0 = lower[np.abs(coords[lower, 2] - z0) < (1e-6 if case["kind"] == "line" else 1.0)]
        stop = int(at0[np.argmin(np.hypot(coords[at0, 0], coords[at0, 2] - z0) + 1000 * (coords[at0, 1] > -R + 0.5))])
        fixed = None

    job = f"pin_{name}_L{level}"
    with open(os.path.join(a.work, job + ".inp"), "w") as fh:
        fh.write(f"*HEADING\nHook pin case {name}\n*NODE, NSET=NALL\n")
        for t, (px, py, pz) in zip(tags, xyz):
            fh.write(f"{t}, {px:.6f}, {py:.6f}, {pz:.6f}\n")
        fh.write("*ELEMENT, TYPE=C3D10, ELSET=EPIN\n")
        for t, e in zip(etags, conn):
            fh.write(f"{t}, " + ", ".join(map(str, e)) + "\n")
        fh.write(f"*MATERIAL, NAME=A304L\n*ELASTIC\n{E}, {NU}\n*SOLID SECTION, ELSET=EPIN, MATERIAL=A304L\n")
        if fixed is not None:
            fh.write("*NSET, NSET=FIX\n")
            gc.write_lines(fh, fixed.tolist())
        else:
            fh.write("*NSET, NSET=SUP\n")
            gc.write_lines(fh, lower.tolist())
            fh.write(f"*NSET, NSET=STOP\n{stop},\n")
            fh.write("*TRANSFORM, NSET=SUP, TYPE=C\n0., 0., 0., 0., 0., 1.\n")
        fh.write("*STEP\n*STATIC\n*BOUNDARY\n")
        if fixed is not None:
            fh.write("FIX, 1, 3\n")
        else:
            fh.write("SUP, 1, 1\nSTOP, 2, 3\n")
        fh.write("*DLOAD\n")
        for e, fc in faces:
            fh.write(f"{e}, P{fc}, {p0:.6f}\n")
        fh.write("*NODE FILE\nU, RF\n*EL FILE\nS\n*END STEP\n")
    frd = gc.run_ccx(a.ccx, a.work, job, a.threads)
    disp, stress, forc = gc.read_frd(frd, tags.max())
    return dict(disp=disp, stress=stress, forc=forc, frd=frd, p0=p0, sup_nodes=fixed if fixed is not None else lower)


def hand_moment(zv, case):
    """Beam moment at station z, positive with tension at the bottom fibre; uniform load over the band."""
    z0, z1 = case["sup"]
    zl, zh = case["load"]
    span, zc = z1 - z0, (zl + zh) / 2
    w = FF / (zh - zl)
    r0 = FF * (z1 - zc) / span
    c = np.clip(zv, zl, zh)
    m = r0 * (zv - z0) - w * (c - zl) * (zv - (zl + c) / 2)
    if case["kind"] == "fixed":
        b = zh - zl
        m = m - FF * (span / 8 - b ** 2 / (24 * span))
    return m


def section_resultants(fld, stress, zv, nr=10, nt=36):
    r = (np.arange(nr) + 0.5) * (R - 0.02) / nr
    th = (np.arange(nt) + 0.5) * 2 * np.pi / nt
    rr, tt = np.meshgrid(r, th, indexing="ij")
    w = rr * (R - 0.02) / nr * 2 * np.pi / nt * (R / (R - 0.02)) ** 2
    px, py = rr * np.cos(tt), rr * np.sin(tt)
    s = fld.sample(np.column_stack((px.ravel(), py.ravel(), np.full(px.size, zv))), stress).reshape(nr, nt, 6)
    moment = -float(np.sum(s[:, :, 2] * py * w))  # positive with tension at the bottom
    shear = float(np.sum(s[:, :, 4] * w))
    axial = float(np.sum(s[:, :, 2] * w))
    return moment, shear, axial


def evaluate(name, case, mesh, sol):
    tags, _, coords, _, conn = mesh
    stress, disp, forc = sol["stress"], sol["disp"], sol["forc"]
    fld = gc.Field(coords, conn)
    vm = gc.von_mises(stress)
    z0, z1 = case["sup"]
    zl, zh = case["load"]
    zm = (zl + zh) / 2
    zq = (z0 + zl) / 2
    zq2 = (z1 + zh) / 2
    m_mid, _, ax_mid = section_resultants(fld, stress, zm)
    _, v_l, _ = section_resultants(fld, stress, zq)
    _, v_r, _ = section_resultants(fld, stress, zq2)
    bottom = float(fld.sample([(0, -R + 0.01, zm)], stress)[0][2])
    top = float(fld.sample([(0, R - 0.01, zm)], stress)[0][2])
    tau_na = float(fld.sample([(0, 0, zq)], stress)[0][4])
    rf = forc[sol["sup_nodes"]]
    v = vm[tags]
    z, y = coords[tags, 2], coords[tags, 1]
    if case["kind"] == "band":
        away = ((z > 12.5 + 4) & (z < 87.5 - 4))
    else:
        away = (np.abs(z - z0) > 4) & (np.abs(z - z1) > 4) & (z > z0) & (z < z1)
    i_all = int(np.nanargmax(v))
    i_far = np.flatnonzero(away)[int(np.nanargmax(v[away]))]
    i_bot = np.flatnonzero((z >= zl) & (z <= zh) & (y < -R + 1.5))
    res = dict(case=name, reaction_N=rf.sum(axis=0).tolist(), p0=sol["p0"],
               M_mid=m_mid, M_hand=float(hand_moment(zm, case)), sig_nom=m_mid / Z_EL, sig_hand=float(hand_moment(zm, case)) / Z_EL,
               axial_mid_N=ax_mid, bottom=bottom, top=top, v_left=abs(v_l), v_right=abs(v_r),
               tau_left=abs(v_l) / AREA, tau_right=abs(v_r) / AREA, tau_na=abs(tau_na),
               vm_max=float(v[i_all]), vm_max_at=[round(float(q), 2) for q in coords[tags[i_all]]],
               vm_span=float(v[i_far]), vm_span_at=[round(float(q), 2) for q in coords[tags[i_far]]],
               vm_bottom=float(np.nanmax(v[i_bot])), umax=float(np.nanmax(np.linalg.norm(disp[tags], axis=1))))
    # surface points for comparing with Inventor probes: von Mises and axial stress, bottom and top fibre
    res["surface"] = {}
    for zv in (8.0, 25.0, 40.0, zl - 0.2, zm):
        for side, yv in (("bottom", -R + 0.01), ("top", R - 0.01)):
            sv = fld.sample([(0, yv, zv)], stress)
            res["surface"][f"{side}_z{zv:g}"] = dict(vm=float(gc.von_mises(sv)[0]), szz=float(sv[0][2]))
    side_tau = fld.sample([(R - 0.01, 0, zq)], stress)
    res["surface"][f"side_z{zq:g}"] = dict(vm=float(gc.von_mises(side_tau)[0]), syz=float(side_tau[0][4]))
    stations = np.linspace(z0 + 3, z1 - 3, 19)
    mom = [section_resultants(fld, stress, zv, nr=6, nt=24)[0] for zv in stations]
    res["stations"] = stations.tolist()
    res["M_sections"] = mom
    if case["kind"] == "fixed":
        # moment is linear between support and load: extrapolate to the fixed section
        z_a, z_b = z0 + 4, z0 + 16
        m_a = section_resultants(fld, stress, z_a)[0]
        m_b = section_resultants(fld, stress, z_b)[0]
        res["M_end"] = m_a + (m_b - m_a) * (z0 - z_a) / (z_b - z_a)
        res["sig_end"] = abs(res["M_end"]) / Z_EL
        res["M_end_hand"] = float(hand_moment(z0, case))
        res["sig_end_hand"] = abs(res["M_end_hand"]) / Z_EL
    return res, fld, vm


KEYS = ("sig_nom", "bottom", "tau_left", "tau_na", "vm_span")


def plots(final, out):
    fig, axes = plt.subplots(4, 1, figsize=(11, 10), sharex=True)
    for ax, name in zip(axes, CASES):
        res, fld, stress = final[name]
        zg = np.linspace(0.3, 99.7, 200)
        yg = np.linspace(-14.4, 14.4, 37)
        zz, yy = np.meshgrid(zg, yg)
        inside = ~((zz < 2.0) & (np.abs(yy) > 12.5 + zz - 0.1))
        pts = np.column_stack((np.zeros(zz.size), yy.ravel(), zz.ravel()))
        vals = np.full(zz.size, np.nan)
        keep = inside.ravel()
        vals[keep] = gc.von_mises(fld.sample(pts[keep], stress))
        cs = ax.contourf(zz, yy, np.clip(vals.reshape(zz.shape), 0, 150), levels=np.linspace(0, 150, 26), cmap="turbo")
        ax.set_aspect("equal")
        ax.set_ylabel("y [mm]")
        ax.set_title(f"{CASES[name]['title']}: peak in span {res['vm_span']:.0f}, overall {res['vm_max']:.0f} MPa", fontsize=10)
    axes[-1].set_xlabel("z along the pin [mm]")
    fig.colorbar(cs, ax=axes, shrink=0.6, label="von Mises on the x = 0 section at Ff [MPa], scale capped at 150")
    fig.savefig(os.path.join(out, "von_mises_section.png"), dpi=150, bbox_inches="tight")
    plt.close(fig)

    fig, ax = plt.subplots(figsize=(9, 5))
    colours = dict(a="#1f77b4", b="#d62728", c="#2ca02c", cb="#9467bd")
    for name, case in CASES.items():
        res = final[name][0]
        zs = np.array(res["stations"])
        ax.plot(zs, np.array(res["M_sections"]) / Z_EL, "o", ms=4, color=colours[name], label=f"{name} FEA section")
        if name != "cb":
            zf = np.linspace(case["sup"][0], case["sup"][1], 200)
            ax.plot(zf, np.array([hand_moment(q, case) for q in zf]) / Z_EL, "-", lw=1, color=colours[name], label=f"{name} hand")
    ax.axhline(0, color="k", lw=0.5)
    ax.axhline(157.5, color="k", ls="--", lw=0.8)
    ax.annotate("phi fy = 157.5", (20, 150), fontsize=8)
    ax.set_xlabel("z along the pin [mm]")
    ax.set_ylabel("M / Z at Ff [MPa], tension at the bottom positive")
    ax.legend(fontsize=8)
    ax.grid(alpha=0.3)
    fig.savefig(os.path.join(out, "bending_diagram.png"), dpi=150, bbox_inches="tight")
    plt.close(fig)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ccx", required=True)
    p.add_argument("--out", default="results_pin")
    p.add_argument("--work", required=True)
    p.add_argument("--levels", default="6:2,4:1.5,3:1", help="global:local sizes, mm")
    p.add_argument("--threads", type=int, default=os.cpu_count())
    a = p.parse_args()
    a.ccx = shutil.which(a.ccx) or os.path.abspath(a.ccx)
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    os.makedirs(a.work, exist_ok=True)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    specs = [tuple(float(q) for q in s.split(":")) for s in a.levels.split(",")]
    hist = {n: [] for n in CASES}
    final = {}
    for geo, zs in GEO.items():
        vols = build(zs)
        names = [n for n, c in CASES.items() if c["geo"] == geo]
        load = CASES[names[0]]["load"]
        local = cyl_surfaces(load[0], load[1], +1)
        if geo == "g1":
            curves = arc_curves((5.0, 95.0))
        else:
            local += cyl_surfaces(2.0, 12.5, -1) + cyl_surfaces(87.5, L, -1)
            curves = []
        for level, (h, hl) in enumerate(specs):
            t0 = time.time()
            do_mesh(h, hl, local, curves, a.threads)
            mesh = grab(vols)
            for n in names:
                t1 = time.time()
                sol = solve_case(n, CASES[n], mesh, a, level)
                res, fld, vm = evaluate(n, CASES[n], mesh, sol)
                res.update(level=level, h=h, h_local=hl, nodes=int(len(mesh[0])), elements=int(len(mesh[3])), solve_s=round(time.time() - t1, 1))
                if hist[n]:
                    prev = hist[n][-1]
                    res["change_pct"] = {k: 100 * abs(res[k] - prev[k]) / max(abs(prev[k]), 1e-6) for k in KEYS}
                hist[n].append(res)
                print(f"{n} L{level} {h}:{hl}: {res['nodes']} nodes, {res['elements']} tets, {res['solve_s']} s; Ry {res['reaction_N'][1]:.1f}, "
                      f"M/Z {res['sig_nom']:.2f} (hand {res['sig_hand']:.2f}), bottom {res['bottom']:.2f}, tau {res['tau_left']:.2f}, "
                      f"tauNA {res['tau_na']:.2f}, vM span {res['vm_span']:.1f}, max {res['vm_max']:.1f}"
                      + (f", max change {max(res['change_pct'].values()):.1f} %" if "change_pct" in res else ""), flush=True)
                if level == len(specs) - 1:
                    final[n] = (res, fld, sol["stress"])
                    idx = np.zeros(mesh[2].shape[0], dtype=np.int64)
                    idx[mesh[0]] = np.arange(len(mesh[0]))
                    meshio.Mesh(mesh[2][mesh[0]], [("tetra10", idx[mesh[4]])],
                                point_data={"von_Mises_MPa": vm[mesh[0]], "U_mm": sol["disp"][mesh[0]]}).write(
                        os.path.join(out, f"hookpin_{n}.vtu"))
                os.remove(sol["frd"])
    gmsh.finalize()
    plots(final, out)
    with open(os.path.join(out, "results.json"), "w") as fh:
        json.dump(dict(F_factored=FF, P_rated=P, cases=hist), fh, indent=1)


if __name__ == "__main__":
    main()
