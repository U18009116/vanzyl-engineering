"""blank-flange static FEA (from flange_fea.py): gmsh mesh -> CalculiX solve -> results + plots.

Usage:
    py plate_pressure_fea.py --step results_example\\example_plate.stp --ccx path\\to\\ccx.exe
        --out results_example --work <scratch dir> --split-dia 1600 --pressure 0.689 --hole-dia 38.1

Model (units mm, N, MPa):
  * Pin constraint on every bolt-hole face: radial + axial fixed, tangential free
    (CalculiX *TRANSFORM TYPE=C about each hole's own axis).
  * Uniform pressure on the split face.
  * Added: reaction sum (global RF over all hole nodes), through-thickness linearisation
    (membrane + bending) at the probe lines.
  * 10-node curved tetrahedra, 3 mm local size on the bolt holes, size growth 1.5.
  * Convergence: global size divided by 1.5 per refinement until max von Mises,
    centre von Mises and centre deflection all change less than --stop %.
"""
import argparse
import json
import math
import os
import shutil
import subprocess
import time

import gmsh
import matplotlib
import meshio
import numpy as np

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import matplotlib.tri as mtri

# gmsh tetra10 -> CalculiX C3D10 node order (last two mid-side nodes swap)
GMSH_TO_CCX_TET10 = [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]
# C3D10 face numbering by corner nodes (0-based)
CCX_TET_FACES = {1: (0, 1, 2), 2: (0, 3, 1), 3: (1, 3, 2), 4: (2, 3, 0)}


def parse_args():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--step", default="flange.stp")
    p.add_argument("--ccx", required=True, help="CalculiX ccx executable")
    p.add_argument("--out", default="results")
    p.add_argument("--pressure", type=float, default=0.9, help="MPa on the split face")
    p.add_argument("--split-dia", type=float, default=900.0, help="diameter of the loaded split face, mm")
    p.add_argument("--hole-dia", type=float, default=35.0)
    p.add_argument("--E", type=float, default=210000.0, help="MPa")
    p.add_argument("--nu", type=float, default=0.3)
    p.add_argument("--yield-stress", type=float, default=335.0, help="MPa")
    p.add_argument("--allow-factor", type=float, default=0.9)
    p.add_argument("--avg-size", type=float, default=0.05, help="fraction of largest bbox dimension")
    p.add_argument("--min-size", type=float, default=0.1, help="fraction of average size")
    p.add_argument("--grading", type=float, default=1.5)
    p.add_argument("--turn-angle", type=float, default=30.0, help="max turn angle, degrees")
    p.add_argument("--hole-size", type=float, default=3.0, help="local mesh size on bolt holes, mm")
    p.add_argument("--refinements", type=int, default=3)
    p.add_argument("--stop", type=float, default=5.0, help="convergence stop criterion, %%")
    p.add_argument("--edge-radius", type=float, default=None,
                   help="probe radius for the edge stress, mm (default: hole edge minus 3 mm)")
    p.add_argument("--threads", type=int, default=os.cpu_count())
    p.add_argument("--work", default=None, help="solver work folder (default <out>/ccx)")
    p.add_argument("--hole-refine", action="store_true", help="divide the hole mesh size by --grading per level too")
    p.add_argument("--min-levels", type=int, default=4, help="solve at least this many mesh levels")
    return p.parse_args()


# ---------------------------------------------------------------- geometry
def load_geometry(step, split_dia, hole_dia):
    gmsh.model.occ.importShapes(step)
    gmsh.model.occ.synchronize()
    vols = gmsh.model.getEntities(3)
    main = max(vols, key=lambda v: gmsh.model.occ.getMass(*v))
    others = [v for v in vols if v != main]
    if others:
        gmsh.model.occ.remove(others, recursive=True)
        gmsh.model.occ.synchronize()

    holes, split, bottom = [], None, None
    zmin, zmax = gmsh.model.getBoundingBox(*main)[2], gmsh.model.getBoundingBox(*main)[5]
    for dim, tag in gmsh.model.getBoundary([main], oriented=False):
        x0, y0, z0, x1, y1, z1 = gmsh.model.getBoundingBox(dim, tag)
        kind = gmsh.model.getType(dim, tag)
        if kind == "Cylinder" and abs((x1 - x0) - hole_dia) < 0.1 and abs((y1 - y0) - hole_dia) < 0.1 \
                and abs((z1 - z0) - (zmax - zmin)) < 0.1:
            holes.append((tag, ((x0 + x1) / 2, (y0 + y1) / 2)))
        elif kind == "Plane" and abs(z1 - z0) < 1e-3:
            if abs((x1 - x0) - split_dia) < 0.5 and abs((y1 - y0) - split_dia) < 0.5:
                split = (tag, z0)
            elif abs(z0 - zmin) < 1e-3 and (x1 - x0) > split_dia:
                bottom = tag
    if not holes or split is None or bottom is None:
        raise SystemExit("Could not identify holes / split face / bottom face in the STEP.")
    # the face opposite the loaded face is the one used for plots and probes
    loaded_top = abs(split[1] - zmax) < 1e-3
    return main, holes, split[0], bottom, (zmin, zmax), loaded_top


def faces_at_z(main, z):
    out = []
    for dim, tag in gmsh.model.getBoundary([main], oriented=False):
        if gmsh.model.getType(dim, tag) == "Plane":
            bb = gmsh.model.getBoundingBox(dim, tag)
            if abs(bb[2] - z) < 1e-3 and abs(bb[5] - z) < 1e-3:
                out.append(tag)
    return out


def mesh_model(main, holes, h, a):
    gmsh.model.mesh.clear()
    gmsh.model.mesh.field.remove(1) if 1 in gmsh.model.mesh.field.list() else None
    gmsh.model.mesh.field.remove(2) if 2 in gmsh.model.mesh.field.list() else None
    f = gmsh.model.mesh.field
    f.add("Distance", 1)
    f.setNumbers(1, "SurfacesList", [t for t, _ in holes])
    f.setNumber(1, "Sampling", 60)
    slope = a.grading - 1.0  # element-to-element growth ratio -> size gradient
    f.add("MathEval", 2)
    f.setString(2, "F", f"min({h}, {a.hole_size} + {slope}*F1)")
    f.setAsBackgroundMesh(2)
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", min(a.hole_size, a.min_size * h))
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", round(360.0 / a.turn_angle))
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)  # HXT
    gmsh.option.setNumber("Mesh.ElementOrder", 2)
    gmsh.option.setNumber("Mesh.SecondOrderLinear", 0)  # curved: mid-side nodes on the geometry
    gmsh.option.setNumber("Mesh.HighOrderOptimize", 1)
    gmsh.option.setNumber("General.NumThreads", a.threads)
    gmsh.model.mesh.generate(3)


def tet10(main):
    types, tags, nodes = gmsh.model.mesh.getElements(3, main[1])
    i = list(types).index(11)
    conn = np.asarray(nodes[i], dtype=np.int64).reshape(-1, 10)[:, GMSH_TO_CCX_TET10]
    return np.asarray(tags[i], dtype=np.int64), conn


def tri_corners(surf):
    types, _, nodes = gmsh.model.mesh.getElements(2, surf)
    i = list(types).index(9)  # 6-node triangle
    return np.asarray(nodes[i], dtype=np.int64).reshape(-1, 6)[:, :3]


def surface_nodes(surf):
    tags, _, _ = gmsh.model.mesh.getNodes(2, surf, includeBoundary=True)
    return np.unique(np.asarray(tags, dtype=np.int64))


def check_midside(coords, conn):
    """Verify C3D10 ordering: node 8 (0-based) sits between corners 1 and 3, not 2 and 3.

    Checked on a sample of elements, since mid-side nodes on curved faces sit on the arc.
    """
    e = conn[:: max(1, len(conn) // 500)]
    d13 = np.linalg.norm(coords[e[:, 8]] - 0.5 * (coords[e[:, 1]] + coords[e[:, 3]]), axis=1)
    d23 = np.linalg.norm(coords[e[:, 8]] - 0.5 * (coords[e[:, 2]] + coords[e[:, 3]]), axis=1)
    assert np.median(d13) < np.median(d23), "unexpected tet10 node order"


# ---------------------------------------------------------------- CalculiX
def write_lines(fh, items, per_line=16):
    for i in range(0, len(items), per_line):
        fh.write(", ".join(str(x) for x in items[i:i + per_line]) + ",\n")


def write_inp(path, node_tags, xyz, etags, conn, holes_nodes, holes, press_faces, a):
    with open(path, "w") as fh:
        fh.write("*HEADING\nBlank flange static\n*NODE, NSET=NALL\n")
        for t, (x, y, z) in zip(node_tags, xyz):
            fh.write(f"{t}, {x:.6f}, {y:.6f}, {z:.6f}\n")
        fh.write("*ELEMENT, TYPE=C3D10, ELSET=EALL\n")
        for t, c in zip(etags, conn):
            fh.write(f"{t}, " + ", ".join(map(str, c)) + "\n")
        for k, ((_, (xc, yc)), nodes) in enumerate(zip(holes, holes_nodes), 1):
            fh.write(f"*NSET, NSET=HOLE{k}\n")
            write_lines(fh, list(nodes))
            fh.write(f"*TRANSFORM, NSET=HOLE{k}, TYPE=C\n{xc:.6f}, {yc:.6f}, 0., {xc:.6f}, {yc:.6f}, 1.\n")
        fh.write("*SURFACE, NAME=SPRESS, TYPE=ELEMENT\n")
        for e, f in press_faces:
            fh.write(f"{e}, S{f}\n")
        fh.write(f"*MATERIAL, NAME=S355JR\n*ELASTIC\n{a.E}, {a.nu}\n")
        fh.write("*SOLID SECTION, ELSET=EALL, MATERIAL=S355JR\n")
        fh.write("*STEP\n*STATIC\n*BOUNDARY\n")
        for k in range(1, len(holes) + 1):
            fh.write(f"HOLE{k}, 1, 1\nHOLE{k}, 3, 3\n")  # local 1 radial, 2 tangential, 3 axial
        fh.write(f"*DSLOAD\nSPRESS, P, {a.pressure}\n")
        fh.write("*NODE FILE\nU, RF\n*EL FILE\nS\n*END STEP\n")


def pressure_faces(etags, conn, tri):
    lookup = {}
    for e, c in zip(etags, conn):
        for fid, (i, j, k) in CCX_TET_FACES.items():
            lookup[frozenset((c[i], c[j], c[k]))] = (e, fid)
    faces = [lookup.get(frozenset(t)) for t in tri]
    if any(f is None for f in faces):
        raise SystemExit("Pressure face triangles not matched to tet faces.")
    return faces


def run_ccx(ccx, workdir, job, threads):
    env = dict(os.environ, OMP_NUM_THREADS=str(threads), CCX_NPROC_EQUATION_SOLVER="1" if "SOLVER=SPOOLES" in open(os.path.join(workdir, job + ".inp")).read() else str(threads),
               CCX_NPROC_STIFFNESS=str(threads), CCX_NPROC_RESULTS=str(threads))
    with open(os.path.join(workdir, job + ".log"), "w") as log:
        r = subprocess.run([ccx, "-i", job], cwd=workdir, env=env, stdout=log, stderr=subprocess.STDOUT)
    frd = os.path.join(workdir, job + ".frd")
    if r.returncode != 0 or not os.path.exists(frd):
        raise SystemExit(f"CalculiX failed (exit {r.returncode}); see {job}.log")
    return frd


def read_frd(path, max_tag):
    """Return nodal DISP (n,3), STRESS (n,6) and FORC (n,3) arrays indexed by node tag."""
    disp = np.full((max_tag + 1, 3), np.nan)
    stress = np.full((max_tag + 1, 6), np.nan)
    forc = np.zeros((max_tag + 1, 3))
    block = None
    with open(path) as fh:
        for line in fh:
            if line.startswith(" -4"):
                name = line[5:13].strip()
                block = {"DISP": disp, "STRESS": stress, "FORC": forc}.get(name)
                ncomp = 6 if name == "STRESS" else 3
            elif line.startswith(" -1") and block is not None:
                n = int(line[3:13])
                vals = [float(line[13 + 12 * i:25 + 12 * i]) for i in range(ncomp)]
                block[n] = vals
            elif line.startswith(" -3"):
                block = None
    return disp, stress, forc


def linearise(coords, conn, stress, xy, z0, z1, n=41):
    """Membrane and bending of all six stress components along a through-thickness line at (x, y).

    Stress is interpolated linearly (corner nodes) inside the containing tetrahedron.
    Returns dict with z, sampled radial stress, and linearised values at both surfaces.
    """
    from scipy.spatial import cKDTree
    corners = conn[:, :4]
    cen = coords[corners].mean(axis=1)
    tree = cKDTree(cen)
    zs = np.linspace(z0 + 1e-3, z1 - 1e-3, n)
    pts = np.column_stack([np.full(n, xy[0]), np.full(n, xy[1]), zs])
    vals = np.full((n, 6), np.nan)
    for i, p in enumerate(pts):
        for k in tree.query(p, k=40)[1]:
            X = coords[corners[k]]
            T = (X[1:] - X[0]).T
            lam = np.linalg.solve(T, p - X[0])
            w = np.array([1 - lam.sum(), *lam])
            if (w >= -1e-6).all():
                vals[i] = w @ stress[corners[k]]
                break
    ok = ~np.isnan(vals[:, 0])
    zs, vals = zs[ok], vals[ok]
    t = z1 - z0
    zc = 0.5 * (z0 + z1)
    mem = np.trapezoid(vals, zs, axis=0) / t
    ben = 6.0 / t ** 2 * np.trapezoid(vals * (zs - zc)[:, None], zs, axis=0)  # value at z1 surface
    th = math.atan2(xy[1], xy[0])
    c, s = math.cos(th), math.sin(th)

    def rad(v):
        return v[..., 0] * c * c + v[..., 1] * s * s + 2 * v[..., 3] * s * c

    def hoop(v):
        return v[..., 0] * s * s + v[..., 1] * c * c - 2 * v[..., 3] * s * c

    lo, hi = mem - ben, mem + ben  # z0 and z1 surfaces
    return {"r_mm": round(math.hypot(*xy), 2), "angle_deg": round(math.degrees(th), 3), "samples": int(ok.sum()),
            "radial_membrane_MPa": float(rad(mem)), "radial_bending_MPa": float(rad(ben)),
            "hoop_membrane_MPa": float(hoop(mem)), "hoop_bending_MPa": float(hoop(ben)),
            "vm_linearised_z0_MPa": float(von_mises(lo[None])[0]), "vm_linearised_z1_MPa": float(von_mises(hi[None])[0]),
            "vm_peak_line_MPa": float(np.max(von_mises(vals))),
            "profile": {"z": zs.round(3).tolist(), "radial": rad(vals).round(3).tolist()}}


def von_mises(s):
    sxx, syy, szz, sxy, syz, szx = s.T
    return np.sqrt(0.5 * ((sxx - syy) ** 2 + (syy - szz) ** 2 + (szz - sxx) ** 2)
                   + 3.0 * (sxy ** 2 + syz ** 2 + szx ** 2))


def radial_stress(s, xy):
    th = np.arctan2(xy[:, 1], xy[:, 0])
    c, sn = np.cos(th), np.sin(th)
    return s[:, 0] * c * c + s[:, 1] * sn * sn + 2 * s[:, 3] * sn * c


# ---------------------------------------------------------------- post
class Face:
    def __init__(self, tris, coords):
        used, inv = np.unique(tris, return_inverse=True)
        self.tags = used
        self.xy = coords[used][:, :2]
        self.tri = mtri.Triangulation(self.xy[:, 0], self.xy[:, 1], inv.reshape(-1, 3))
        self.finder = self.tri.get_trifinder()

    def at(self, values, x, y):
        v = mtri.LinearTriInterpolator(self.tri, values[self.tags])
        return float(v(x, y))


def plot_face(face, values, title, label, path, cmap="turbo", marks=()):
    fig, ax = plt.subplots(figsize=(8.5, 8))
    vals = values[face.tags]
    cs = ax.tricontourf(face.tri, vals, levels=24, cmap=cmap)
    cb = fig.colorbar(cs, ax=ax, shrink=0.85)
    cb.set_label(label)
    for (x, y, txt) in marks:
        ax.plot(x, y, "k+", ms=12, mew=2)
        ax.annotate(txt, (x, y), xytext=(8, 8), textcoords="offset points", fontsize=9,
                    bbox=dict(boxstyle="round,pad=0.2", fc="white", alpha=0.8))
    ax.set_aspect("equal")
    ax.set_xlabel("x [mm]")
    ax.set_ylabel("y [mm]")
    ax.set_title(title)
    fig.tight_layout()
    fig.savefig(path, dpi=150)
    plt.close(fig)


def solve_level(level, h, geo, a, workdir):
    main, holes, split, bottom, (zmin, zmax), loaded_top = geo
    t0 = time.time()
    mesh_model(main, holes, h, a)
    node_tags, xyz, _ = gmsh.model.mesh.getNodes()
    node_tags = np.asarray(node_tags, dtype=np.int64)
    xyz = np.asarray(xyz).reshape(-1, 3)
    coords = np.zeros((node_tags.max() + 1, 3))
    coords[node_tags] = xyz
    etags, conn = tet10(main)
    check_midside(coords, conn)
    press = pressure_faces(etags, conn, tri_corners(split))
    holes_nodes = [surface_nodes(t) for t, _ in holes]
    job = f"flange_L{level}"
    write_inp(os.path.join(workdir, job + ".inp"), node_tags, xyz, etags, conn, holes_nodes, holes, press, a)
    t_mesh = time.time() - t0
    frd = run_ccx(a.ccx, workdir, job, a.threads)
    disp, stress, forc = read_frd(frd, node_tags.max())
    all_hole = np.unique(np.concatenate(holes_nodes))
    reaction = forc[all_hole].sum(axis=0)
    vm = von_mises(stress)
    sr = radial_stress(stress, coords[:, :2])

    unloaded_z = zmin if loaded_top else zmax
    loaded_z = zmax if loaded_top else zmin
    unl = Face(np.vstack([tri_corners(t) for t in faces_at_z(main, unloaded_z)]), coords)
    lod = Face(np.vstack([tri_corners(t) for t in faces_at_z(main, loaded_z)]), coords)

    r_hole = a.hole_dia / 2
    pcd_r = float(np.mean([math.hypot(*c) for _, c in holes]))
    r_edge = a.edge_radius if a.edge_radius else pcd_r - r_hole - 3.0
    # angle between two holes, and angle in line with a hole
    ang_hole = math.atan2(holes[0][1][1], holes[0][1][0])
    pitch = 2 * math.pi / len(holes)
    ang_mid = ang_hole + pitch / 2
    ex_m, ey_m = r_edge * math.cos(ang_mid), r_edge * math.sin(ang_mid)
    ex_h, ey_h = r_edge * math.cos(ang_hole), r_edge * math.sin(ang_hole)

    valid = ~np.isnan(vm)
    imax = int(np.nanargmax(vm))
    res = {
        "level": level, "global_size_mm": h,
        "nodes": int(len(node_tags)), "elements": int(len(etags)),
        "mesh_s": round(t_mesh, 1), "total_s": round(time.time() - t0, 1),
        "pcd_mm": 2 * pcd_r, "edge_probe_radius_mm": r_edge,
        "max_von_mises_MPa": float(vm[imax]),
        "max_von_mises_at_mm": [round(float(v), 2) for v in coords[imax]],
        "centre_von_mises_unloaded_face_MPa": unl.at(vm, 0.0, 0.0),
        "centre_von_mises_loaded_face_MPa": lod.at(vm, 0.0, 0.0),
        "centre_radial_stress_unloaded_face_MPa": unl.at(sr, 0.0, 0.0),
        "edge_von_mises_between_holes_MPa": unl.at(vm, ex_m, ey_m),
        "edge_von_mises_in_line_with_hole_MPa": unl.at(vm, ex_h, ey_h),
        "edge_radial_stress_between_holes_MPa": unl.at(sr, ex_m, ey_m),
        "edge_von_mises_loaded_face_between_holes_MPa": lod.at(vm, ex_m, ey_m),
        "centre_deflection_uz_mm": unl.at(disp[:, 2], 0.0, 0.0),
        "max_displacement_mm": float(np.nanmax(np.linalg.norm(disp[valid], axis=1))),
        "reaction_sum_N": [float(v) for v in reaction],
        "applied_load_N": a.pressure * math.pi * (a.split_dia / 2) ** 2,
    }
    res["linearised"] = {name: linearise(coords, conn, stress, xy, zmin, zmax)
                         for name, xy in (("centre", (0.0, 0.0)), ("edge_between_holes", (ex_m, ey_m)),
                                          ("edge_in_line_with_hole", (ex_h, ey_h)))}
    post = dict(coords=coords, node_tags=node_tags, etags=etags, conn=conn, disp=disp, vm=vm,
                unl=unl, lod=lod, edge=((ex_m, ey_m), (ex_h, ey_h)), loaded_top=loaded_top)
    return res, post


def write_outputs(res, post, a, out):
    vm, disp, unl, lod = post["vm"], post["disp"], post["unl"], post["lod"]
    (ex_m, ey_m), (ex_h, ey_h) = post["edge"]
    side_u = "bottom (z=0)" if post["loaded_top"] else "top"
    side_l = "top (z=45)" if post["loaded_top"] else "bottom"
    marks = [(0, 0, f"centre {res['centre_von_mises_unloaded_face_MPa']:.1f}"),
             (ex_m, ey_m, f"edge {res['edge_von_mises_between_holes_MPa']:.1f}"),
             (ex_h, ey_h, f"{res['edge_von_mises_in_line_with_hole_MPa']:.1f}")]
    plot_face(unl, vm, f"Von Mises stress, unloaded face {side_u}  |  max in model {res['max_von_mises_MPa']:.1f} MPa",
              "von Mises [MPa]", os.path.join(out, "von_mises_unloaded_face.png"), marks=marks)
    plot_face(lod, vm, f"Von Mises stress, loaded face {side_l} (p = {a.pressure} MPa)",
              "von Mises [MPa]", os.path.join(out, "von_mises_loaded_face.png"))
    plot_face(unl, disp[:, 2], f"Displacement Uz  |  centre {res['centre_deflection_uz_mm']:.3f} mm",
              "Uz [mm]", os.path.join(out, "displacement_uz.png"), cmap="turbo_r",
              marks=[(0, 0, f"{res['centre_deflection_uz_mm']:.3f} mm")])
    # ParaView / PrePoMax readable result
    tags = post["node_tags"]
    idx = np.zeros(post["coords"].shape[0], dtype=np.int64)
    idx[tags] = np.arange(len(tags))
    m = meshio.Mesh(post["coords"][tags], [("tetra10", idx[post["conn"]])],
                    point_data={"von_Mises_MPa": vm[tags], "U_mm": disp[tags],
                                "U_magnitude_mm": np.linalg.norm(disp[tags], axis=1)})
    m.write(os.path.join(out, "flange_results.vtu"))


def main():
    a = parse_args()
    out = os.path.abspath(a.out)
    os.makedirs(out, exist_ok=True)
    work = os.path.abspath(a.work) if a.work else os.path.join(out, "ccx")
    os.makedirs(work, exist_ok=True)
    a.ccx = shutil.which(a.ccx) or os.path.abspath(a.ccx)

    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    geo = load_geometry(os.path.abspath(a.step), a.split_dia, a.hole_dia)
    main_vol = geo[0]
    bb = gmsh.model.getBoundingBox(*main_vol)
    h0 = a.avg_size * max(bb[3] - bb[0], bb[4] - bb[1], bb[5] - bb[2])
    print(f"Holes found: {len(geo[1])}, loaded face on {'top' if geo[5] else 'bottom'}, "
          f"start global size {h0:.1f} mm")

    keys = ("max_von_mises_MPa", "centre_von_mises_unloaded_face_MPa", "centre_deflection_uz_mm")
    history, post, prev = [], None, None
    hole0 = a.hole_size
    for level in range(a.refinements + 1):
        h = h0 / a.grading ** level
        if a.hole_refine:
            a.hole_size = hole0 / a.grading ** level
        res, post = solve_level(level, h, geo, a, work)
        if prev:
            res["change_pct"] = {k: 100 * abs(res[k] - prev[k]) / abs(prev[k]) for k in keys}
        history.append(res)
        ch = res.get("change_pct")
        print(f"L{level}: h {h:6.1f} mm  {res['nodes']:8d} nodes  max vM {res['max_von_mises_MPa']:7.2f}  "
              f"centre vM {res['centre_von_mises_unloaded_face_MPa']:6.2f}  "
              f"edge vM {res['edge_von_mises_between_holes_MPa']:6.2f}  Uz {res['centre_deflection_uz_mm']:.4f} mm  "
              f"RFz {res['reaction_sum_N'][2]/1000:.1f} kN"
              + (f"  max change {max(ch.values()):.2f} %" if ch else "") + f"  [{res['total_s']} s]", flush=True)
        res["hole_size_mm"] = a.hole_size
        if ch and max(ch.values()) < a.stop and level >= a.min_levels - 1:
            print(f"Converged (all changes < {a.stop} %).")
            break
        prev = res
    gmsh.finalize()

    final = history[-1]
    final["allowable_MPa"] = a.allow_factor * a.yield_stress
    final["utilisation_max"] = final["max_von_mises_MPa"] / final["allowable_MPa"]
    final["converged"] = bool(final.get("change_pct") and max(final["change_pct"].values()) < a.stop)
    write_outputs(final, post, a, out)
    with open(os.path.join(out, "results.json"), "w") as fh:
        json.dump({"inputs": vars(a), "history": history, "final": final}, fh, indent=2)
    short = {k: v for k, v in final.items() if k not in ("linearised",)}
    print(json.dumps(short, indent=1))
    for k, v in final["linearised"].items():
        print(k, {kk: (round(vv, 2) if isinstance(vv, float) else vv) for kk, vv in v.items() if kk != "profile"})


if __name__ == "__main__":
    main()
