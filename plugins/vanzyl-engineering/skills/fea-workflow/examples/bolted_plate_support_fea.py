"""blind flange with realistic supports (no hole-wall constraints) - CalculiX.

Usage:
    py bolted_plate_support_fea.py CASE MODEL --out DIR [options]
      CASE  : plain | ibeam | ribs      (stiffeners as in stiffened_fea.py, bonded)
      MODEL : A | B
Model A (quick linear, UG-34 type): axial support (uz = 0) on the gasket reaction circle G (wet face, z = 45);
    total bolt load W applied as pressure on the 40 washer annuli (dry face, z = 0); test pressure on Ø1600.
    W = p*pi*800^2 (= 1385 kN) reproduces Roark simply supported at the bolt circle (validation).
Model B (bolted joint, linear superposition):
    gasket = elastic foundation (springs to ground, k = Eg/tg per area) on the gasket annulus 1600..Dgo (wet face);
    bolts  = springs to ground on each washer annulus (kb per bolt, spread by area);
    job 1: preload F0 per bolt (pressure on washer annuli) + gasket springs;
    job 2: test pressure + gasket springs + bolt springs;  result = job1 + job2.
    Gasket lift-off (total gasket compression < 0) is reported.
In-plane rigid-body modes: ux = uy = 0 at the wet-face centre node, uy = 0 at one node on +x (both cases).
"""
import argparse
import json
import math
import os
import shutil
import sys

import gmsh
import numpy as np

import plate_pressure_fea as F

T, HOLE, PCD, OD = 45.0, 38.1, 1860.55, 1943.1


def args():
    p = argparse.ArgumentParser()
    p.add_argument("case", choices=["plain", "ibeam", "ribs", "cross", "grid", "icross", "ipar", "igrid", "isq", "fpar"])
    p.add_argument("model", choices=["A", "B"])
    p.add_argument("--step", default=r"results_example\example_plate.stp")
    p.add_argument("--ccx", default=r"tools\calculix\calculix_2.23_4win\ccx_static.exe")
    p.add_argument("--out", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--pressure", type=float, default=0.689)
    p.add_argument("--washer-od", type=float, default=66.0)
    p.add_argument("--gasket-id", type=float, default=1600.0)
    p.add_argument("--gasket-od", type=float, default=1820.0, help="PCD - hole = 1822.5 touches the holes; 1820 used")
    p.add_argument("--G", type=float, default=1711.0, help="model A gasket reaction diameter")
    p.add_argument("--W", type=float, nargs="+", default=[1385.3], help="model A total bolt loads, kN")
    p.add_argument("--preload", type=float, default=100.0, help="model B preload per bolt, kN")
    p.add_argument("--kb", type=float, default=1000.0, help="model B bolt stiffness per bolt, kN/mm")
    p.add_argument("--kg", type=float, default=20.0, help="model B gasket stiffness per area, N/mm^3 (Eg/tg)")
    p.add_argument("--h", type=float, default=41.5, help="global mesh size, mm")
    p.add_argument("--hole-size", type=float, default=4.0)
    p.add_argument("--stiff-size", type=float, default=8.0)
    p.add_argument("--threads", type=int, default=os.cpu_count())
    p.add_argument("--solver", default="SPOOLES", help="CalculiX solver when springs are present; SPOOLES crashes "
                   "above about 1.2 M equations -> 'ITERATIVE CHOLESKY'")
    p.add_argument("--leak", action="store_true", help="model B: test pressure also acts where the gasket is open "
                   "(connected to the bore)")
    p.add_argument("--ep", type=float, default=0.0, help="model B: after the elastic solution also run elastic-perfectly "
                   "plastic steel with this yield stress, MPa (same gasket state and loads)")
    p.add_argument("--nastran", action="store_true", help="also write and run the final linear system in Nastran")
    return p.parse_args()


A = args()


# ---------------------------------------------------------------- geometry
def build():
    occ = gmsh.model.occ
    occ.importShapes(os.path.abspath(A.step))
    occ.synchronize()
    plate = max(gmsh.model.getEntities(3), key=lambda v: occ.getMass(*v))
    stiff = []
    if A.case != "plain":
        sys.argv = [sys.argv[0], A.case]
        import stiffened_fea as S  # noqa: E402
        stiff = {"ibeam": S.ibeam, "ribs": S.ribs, "cross": S.cross, "grid": S.grid, "icross": S.icross,
                 "ipar": S.ipar, "igrid": S.igrid, "isq": S.isq, "fpar": S.fpar}[A.case]()
    curves = []
    holes_xy = []
    for dim, tag in gmsh.model.getBoundary([plate], oriented=False):
        x0, y0, z0, x1, y1, z1 = gmsh.model.getBoundingBox(dim, tag)
        if gmsh.model.getType(dim, tag) == "Cylinder" and abs((x1 - x0) - HOLE) < 0.1:
            holes_xy.append(((x0 + x1) / 2, (y0 + y1) / 2))
    for xc, yc in holes_xy:  # washer annulus on the dry face
        curves.append((1, occ.addCircle(xc, yc, 0.0, A.washer_od / 2)))
    for d in sorted({A.gasket_od, A.G}):  # gasket OD and reaction circle on the wet face
        if d < OD - 1:
            curves.append((1, occ.addCircle(0, 0, T, d / 2)))
    out, omap = occ.fragment([plate] + stiff, curves)
    occ.synchronize()
    vols = [e for e in out if e[0] == 3]
    main = omap[0][0]
    return main, vols, holes_xy


def faces_of(main):
    res = {"holes": [], "split": None, "washer": [], "gasket": [], "top": [], "bottom": []}
    for dim, tag in gmsh.model.getBoundary([main], oriented=False):
        bb = gmsh.model.getBoundingBox(dim, tag)
        kind = gmsh.model.getType(dim, tag)
        dx = bb[3] - bb[0]
        if kind == "Cylinder" and abs(dx - HOLE) < 0.1 and abs((bb[5] - bb[2]) - T) < 0.1:
            res["holes"].append(tag)
        elif kind == "Plane" and abs(bb[5] - bb[2]) < 0.1:
            z = 0.5 * (bb[2] + bb[5])
            if abs(z - T) < 0.1:
                res["top"].append(tag)
                if abs(dx - A.gasket_id) < 2.0:
                    res["split"] = tag
                elif abs(dx - A.gasket_od) < 2.0 or abs(dx - A.G) < 2.0:
                    res["gasket"].append(tag)
            elif abs(z) < 0.1:
                res["bottom"].append(tag)
                if abs(dx - A.washer_od) < 1.0:
                    res["washer"].append(tag)
    return res


def mesh(main, vols, fc):
    f = gmsh.model.mesh.field
    slope = 0.5
    f.add("Distance", 1)
    f.setNumbers(1, "SurfacesList", fc["holes"] + fc["washer"])
    f.setNumber(1, "Sampling", 60)
    f.add("MathEval", 2)
    f.setString(2, "F", f"min({A.h}, {A.hole_size} + {slope}*F1)")
    fields = [2]
    stiff_faces = sorted({abs(t) for v in vols if v != main for _, t in
                          gmsh.model.getBoundary([v], oriented=False, combined=False)})
    if stiff_faces:
        f.add("Distance", 3)
        f.setNumbers(3, "SurfacesList", stiff_faces)
        f.setNumber(3, "Sampling", 30)
        f.add("MathEval", 4)
        f.setString(4, "F", f"min({A.h}, {A.stiff_size} + {slope}*F3)")
        fields.append(4)
    f.add("Min", 5)
    f.setNumbers(5, "FieldsList", fields)
    f.setAsBackgroundMesh(5)
    gmsh.option.setNumber("Mesh.MeshSizeMax", A.h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", 1.0)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", float(os.environ.get("IB_CURV", "12")))
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)
    gmsh.option.setNumber("Mesh.ElementOrder", 2)
    gmsh.option.setNumber("Mesh.SecondOrderLinear", 0)
    gmsh.option.setNumber("Mesh.HighOrderOptimize", 1)
    gmsh.option.setNumber("General.NumThreads", A.threads)
    gmsh.model.mesh.generate(3)


def tet10_all(vols):
    et, cn = [], []
    for _, v in vols:
        types, tags, nodes = gmsh.model.mesh.getElements(3, v)
        i = list(types).index(11)
        et.append(np.asarray(tags[i], dtype=np.int64))
        cn.append(np.asarray(nodes[i], dtype=np.int64).reshape(-1, 10)[:, F.GMSH_TO_CCX_TET10])
    return np.concatenate(et), np.vstack(cn)


def tri6(surfs):
    out = []
    for s in surfs:
        types, _, nodes = gmsh.model.mesh.getElements(2, s)
        i = list(types).index(9)
        out.append(np.asarray(nodes[i], dtype=np.int64).reshape(-1, 6))
    return np.vstack(out) if out else np.zeros((0, 6), np.int64)


def nodal_areas(tris, coords):
    """Consistent nodal areas of 6-node triangles under uniform pressure: corners 0, mid-side nodes A/3."""
    w = {}
    for t in tris:
        p = coords[t[:3]]
        area = 0.5 * np.linalg.norm(np.cross(p[1] - p[0], p[2] - p[0]))
        for n in t[3:]:
            w[int(n)] = w.get(int(n), 0.0) + area / 3.0
    return w


# ---------------------------------------------------------------- input deck
def spring_cards(name, weights, ktot_per_area, coords, gnd0, eid0, compression_only=False):
    """SPRING2 in dof 3 from each node to its own fixed ground node. k_i = c * w_i, binned to 1 %.
    compression_only: ~zero force when the node moves away from the mating flange (uz < 0)."""
    lines, eid, g = [], eid0, gnd0
    gnd = []
    bins = {}
    for n, w in weights.items():
        k = ktot_per_area * w
        if k <= 0:
            continue
        bins.setdefault(round(math.log(k) / 0.01), []).append(n)
    for b, nodes in bins.items():
        k = math.exp(b * 0.01)
        lines.append(f"*ELEMENT, TYPE=SPRING2, ELSET={name}{b}")
        for n in nodes:
            eid += 1
            lines.append(f"{eid}, {n}, {g}")
            gnd.append((g, coords[n]))
            g += 1
        if compression_only:
            # CalculiX SPRING2 elongation = u(node) - u(ground) = +uz = gasket compression -> full k for elong > 0;
            # 0.1 % of k in tension (gasket open) keeps the first iteration non-singular
            lines.append(f"*SPRING, ELSET={name}{b}, NONLINEAR\n3,3\n{-0.1 * k:.6e}, -100.\n0., 0.\n{100 * k:.6e}, 100.")
        else:
            lines.append(f"*SPRING, ELSET={name}{b}\n3,3\n{k:.6e}")
    return lines, gnd, eid, g


def write_job(path, node_tags, xyz, etags, conn, loads, springs, bcs, gnd=(), cloads=(), nonlinear=False, sy=0.0):
    with open(path, "w") as fh:
        fh.write("*HEADING\nblind flange, realistic supports\n*NODE, NSET=NALL\n")
        for t, (x, y, z) in zip(node_tags, xyz):
            fh.write(f"{t}, {x:.6f}, {y:.6f}, {z:.6f}\n")
        if len(gnd):
            fh.write("*NODE, NSET=GND\n")
            for t, (x, y, z) in gnd:
                fh.write(f"{t}, {x:.6f}, {y:.6f}, {z:.6f}\n")
        fh.write("*ELEMENT, TYPE=C3D10, ELSET=EALL\n")
        for t, c in zip(etags, conn):
            fh.write(f"{t}, " + ", ".join(map(str, c)) + "\n")
        for i, (faces, _) in enumerate(loads):
            fh.write(f"*SURFACE, NAME=SL{i}, TYPE=ELEMENT\n")
            for e, f in faces:
                fh.write(f"{e}, S{f}\n")
        if springs:
            fh.write("\n".join(springs) + "\n")
        fh.write("*MATERIAL, NAME=STEEL\n*ELASTIC\n210000., 0.3\n" + (f"*PLASTIC\n{sy}, 0.\n{sy + 100.}, 1.\n" if sy else "")
                 + "*SOLID SECTION, ELSET=EALL, MATERIAL=STEEL\n")
        # PaStiX orders badly when springs carry the support (fill-in x5, 70x slower); SPOOLES gives identical
        # results in seconds (checked on the coarse deck)
        fh.write("*STEP, INC=200\n*STATIC" + (f", SOLVER={A.solver}" if springs else "") + "\n" +("0.25, 1., 1e-4, 0.5\n" if nonlinear else "") + "*BOUNDARY\n")
        if len(gnd):
            fh.write("GND, 1, 3\n")
        for n, dofs in bcs:
            for d in dofs:
                fh.write(f"{n}, {d}, {d}\n")
        fh.write("*DSLOAD\n")
        for i, (_, p) in enumerate(loads):
            fh.write(f"SL{i}, P, {p:.6f}\n")
        if len(cloads):
            fh.write("*CLOAD\n")
            for n, d, f in cloads:
                fh.write(f"{n}, {d}, {f:.6e}\n")
        fh.write("*NODE FILE, FREQUENCY=999\nU, RF\n*EL FILE, FREQUENCY=999\nS, PEEQ\n*END STEP\n" if sy else "*NODE FILE\nU, RF\n*EL FILE\nS\n*END STEP\n")


# ---------------------------------------------------------------- main
def main():
    out = os.path.abspath(A.out)
    work = os.path.abspath(A.work)
    os.makedirs(out, exist_ok=True)
    os.makedirs(work, exist_ok=True)
    ccx = shutil.which(A.ccx) or os.path.abspath(A.ccx)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    main_v, vols, holes_xy = build()
    fc = faces_of(main_v)
    if len(fc["holes"]) != 40 or fc["split"] is None or len(fc["washer"]) != 40:
        raise SystemExit(f"faces: holes {len(fc['holes'])}, split {fc['split']}, washer {len(fc['washer'])}")
    mesh(main_v, vols, fc)
    node_tags, xyz, _ = gmsh.model.mesh.getNodes()
    node_tags = np.asarray(node_tags, dtype=np.int64)
    xyz = np.asarray(xyz).reshape(-1, 3)
    coords = np.zeros((node_tags.max() + 1, 3))
    coords[node_tags] = xyz
    etags, conn = tet10_all(vols)
    print(f"{A.case} {A.model}: {len(node_tags)} nodes, {len(etags)} elements", flush=True)

    split_f = F.pressure_faces(etags, conn, tri6([fc["split"]])[:, :3])
    wash_tri = tri6(fc["washer"])
    wash_f = F.pressure_faces(etags, conn, wash_tri[:, :3])
    a_wash = 40 * math.pi / 4 * (A.washer_od ** 2 - HOLE ** 2)
    H = A.pressure * math.pi * (A.gasket_id / 2) ** 2

    top_nodes = np.unique(tri6(fc["top"]))
    ctr = int(top_nodes[np.argmin(np.hypot(*coords[top_nodes, :2].T))])
    xn = int(top_nodes[np.argmin(np.hypot(coords[top_nodes, 0] - 700, coords[top_nodes, 1]))])
    inplane = [(ctr, (1, 2)), (xn, (2,))]

    def solve(name, loads, springs=(), bcs=inplane, gnd=(), cloads=(), nonlinear=False):
        write_job(os.path.join(work, name + ".inp"), node_tags, xyz, etags, conn, loads, list(springs), bcs,
                  gnd, cloads, nonlinear)
        frd = F.run_ccx(ccx, work, name, A.threads)
        mx = max(int(node_tags.max()), max((g for g, _ in gnd), default=0))
        d, s, fo = F.read_frd(frd, mx)
        print(f"  solved {name}", flush=True)
        return d, s, fo

    cases = {}
    if A.model == "A":
        r = coords[top_nodes, :2]
        ring = top_nodes[np.abs(np.hypot(r[:, 0], r[:, 1]) - A.G / 2) < 0.05]
        bc = inplane + [(int(n), (3,)) for n in ring]
        print(f"  G ring nodes {len(ring)}, washer area {a_wash:.0f} mm2, H {H/1000:.1f} kN", flush=True)
        for W in A.W:
            name = f"A_W{int(W)}"
            cases[name] = solve(name, [(split_f, A.pressure), (wash_f, W * 1000 / a_wash)], bcs=bc)[:2]
    else:
        gw = nodal_areas(tri6(fc["gasket"]), coords)
        gw = {n: w for n, w in gw.items() if A.gasket_id / 2 - 0.1 <= math.hypot(*coords[n, :2]) <= A.gasket_od / 2 + 0.1}
        ww = nodal_areas(wash_tri, coords)
        kb_area = A.kb * 1000 / (a_wash / 40)  # N/mm per mm2 of washer area
        g0, e0 = int(node_tags.max()) + 1, int(etags.max()) + 10
        p_wash = A.preload * 1000 * 40 / a_wash
        print(f"  gasket springs on {len(gw)} nodes ({sum(gw.values()):.0f} mm2), bolt springs on {len(ww)} nodes",
              flush=True)
        gn = np.array(list(gw.keys()))
        gwv = np.array([gw[n] for n in gn])

        gt6 = tri6(fc["gasket"])
        gtf = F.pressure_faces(etags, conn, gt6[:, :3])
        pc = coords[gt6[:, :3]]
        garea = 0.5 * np.linalg.norm(np.cross(pc[:, 1] - pc[:, 0], pc[:, 2] - pc[:, 0]), axis=1)
        wet_kN = {}

        def wet_tris(closed):
            """Gasket triangles whose three mid-side nodes are open AND that connect to the bore through open triangles."""
            opn = set(int(n) for n in gn[~closed])
            cand = np.array([all(int(m) in opn for m in t[3:]) for t in gt6])
            by_node = {}
            for i in np.where(cand)[0]:
                for n in gt6[i][:3]:
                    by_node.setdefault(int(n), []).append(i)
            front = [i for i in np.where(cand)[0]
                     if np.hypot(*coords[gt6[i][:3], :2].T).min() < A.gasket_id / 2 + 1.0]
            hit = np.zeros(len(gt6), bool)
            hit[front] = True
            while front:
                i = front.pop()
                for n in gt6[i][:3]:
                    for j in by_node[int(n)]:
                        if not hit[j]:
                            hit[j] = True
                            front.append(j)
            return hit

        def contact(name, loads, extra=(), extra_gnd=(), cloads=(), leak=False):
            """Compression-only gasket by active set: open nodes keep 0.1 % stiffness; re-solve until stable."""
            act = np.ones(len(gn), bool)
            wet = np.zeros(len(gt6), bool)
            for it in range(1, 26):
                wts = {int(n): w * (1.0 if a else 1e-3) for n, w, a in zip(gn, gwv, act)}
                g_sp, gnd_g, e1, g1 = spring_cards("GS", wts, A.kg, coords, g0, e0)
                assert not extra or g1 <= extra_gnd[0][0]
                ld = list(loads)
                if leak and wet.any():
                    ld.append(([f_ for f_, k in zip(gtf, wet) if k], A.pressure))
                res = solve(f"{name}", ld, g_sp + list(extra), gnd=gnd_g + list(extra_gnd), cloads=cloads)
                new = res[0][gn, 2] > 0
                nchg = int((new != act).sum())
                wet_used = wet
                wet = wet_tris(new) if leak else wet
                dwet = float(abs(garea[wet].sum() - garea[wet_used].sum()) * A.pressure / 1000)
                print(f"    {name} iter {it}: open {int((~new).sum())} of {len(gn)}, changed {nchg}, "
                      f"pressure under gasket {garea[wet_used].sum() * A.pressure / 1000:.1f} kN (next +/-{dwet:.1f})",
                      flush=True)
                wet_kN[name] = float(garea[wet_used].sum() * A.pressure / 1000)
                if nchg <= max(10, len(gn) // 500) and dwet < 2.0:
                    last_wts[name] = wts
                    wet_last[name] = wet_used
                    return res, gnd_g, new
                act = new
            print(f"  WARNING: {name} active set not converged", flush=True)
            last_wts[name] = wts
            wet_last[name] = wet_used
            return res, gnd_g, new

        last_wts, wet_last = {}, {}

        # pass 1: preload only, no bolt springs (bolt force = preload exactly)
        pre, gnd_g, _ = contact("B_pre", [(wash_f, p_wash)])
        cases["B_preload_only"] = pre[:2]
        # pass 2: preload + test pressure, bolt springs carrying the preload:
        #   bolt force on plate = F0 - k (uz - uz0)  ->  apply F0 (washer pressure) + k*uz0 at each washer node
        b_sp, gnd_b, _, _ = spring_cards("BS", ww, kb_area, coords, g0 + len(gn) + 10, e0 + len(gn) + 10)
        uz0 = pre[0][:, 2]
        cl = [(int(n), 3, kb_area * w * uz0[n]) for n, w in ww.items() if w > 0]
        tot, gnd_g, _ = contact("B_tot", [(wash_f, p_wash), (split_f, A.pressure)], b_sp, gnd_b, cl, leak=A.leak)
        cases["B_total"] = tot[:2]
        if A.ep:
            wl = wet_last["B_tot"]
            ld = [(wash_f, p_wash), (split_f, A.pressure)]
            if wl.any():
                ld.append(([f_ for f_, k in zip(gtf, wl) if k], A.pressure))
            g_sp, gnd_g2, _, _ = spring_cards("GS", last_wts["B_tot"], A.kg, coords, g0, e0)
            write_job(os.path.join(work, "B_ep.inp"), node_tags, xyz, etags, conn, ld, g_sp + b_sp, inplane,
                      list(gnd_g2) + list(gnd_b), cl, True, A.ep)
            frd = F.run_ccx(ccx, work, "B_ep", A.threads)
            mx = max(int(node_tags.max()), max(g for g, _ in gnd_b))
            de, se, _ = F.read_frd(frd, mx)
            pe = np.zeros(mx + 1)
            on = False
            with open(frd) as fh:
                for line in fh:
                    if line.startswith(" -4"):
                        on = line[5:13].strip() in ("PE", "PEEQ")
                    elif on and line.startswith(" -1"):
                        pe[int(line[3:13])] = float(line[13:25])
                    elif line.startswith(" -3"):
                        on = False
            cases["B_ep"] = (de, se)
            ep_pe = pe
            np.savez_compressed(os.path.join(out, "ep_nodes.npz"), xyz=xyz, peeq=pe[node_tags], uz=de[node_tags, 2],
                                vm=F.von_mises(se)[node_tags], vm_el=F.von_mises(tot[1])[node_tags])
            print(f"  EP: max plastic strain {100 * pe.max():.3f} %, centre uz {np.nanmin(de[:, 2]):.2f}", flush=True)
        bolt_rf = tot[2][np.array([g for g, _ in gnd_b]), 2].sum() / 1000
        gas_rf = tot[2][np.array([g for g, _ in gnd_g]), 2].sum() / 1000
        print(f"  check: F0 {A.preload * 40:.1f}, sum k*uz0 {sum(c[2] for c in cl) / 1000:.1f}, "
              f"RFz bolt ground {bolt_rf:.1f}, RFz gasket ground {gas_rf:.1f}, H {H / 1000:.1f} kN", flush=True)

    if A.nastran:  # same final linear system for Autodesk Nastran (cross-check + files for the user)
        import nastran_deck as N
        nd = os.path.join(out, "nastran")
        os.makedirs(nd, exist_ok=True)
        spc = [(n, "12" if d == (1, 2) else "2") for n, d in inplane]
        if A.model == "A":
            nm, ref = f"{A.case}_A_W{int(A.W[0])}", cases[f"A_W{int(A.W[0])}"][0]
            N.write_nas(os.path.join(nd, nm + ".nas"), nm, node_tags, xyz, etags, conn,
                        loads=[(split_f, A.pressure), (wash_f, A.W[0] * 1000 / a_wash)],
                        spcs=spc + [(int(n), "3") for n in ring])
        else:
            nm, ref = f"{A.case}_B_total_kg{A.kg:g}", cases["B_total"][0]
            # exact (unbinned) spring stiffnesses; the CalculiX bins differ by up to 0.5 %
            spr = [(n, A.kg * w) for n, w in last_wts["B_tot"].items() if w > 0]
            spr += [(n, kb_area * w) for n, w in ww.items() if w > 0]
            N.write_nas(os.path.join(nd, nm + ".nas"), nm, node_tags, xyz, etags, conn,
                        loads=[(wash_f, p_wash), (split_f, A.pressure)], spcs=spc, springs=spr,
                        forces=[(n, f) for n, _, f in cl])
        sec, st = N.run_nastran(os.path.join(nd, nm + ".nas"))
        print(f"  Nastran {nm}: {st}, {sec:.0f} s", flush=True)
        dn = N.read_out_disp(os.path.join(nd, nm + ".OUT"))
        if dn:
            ids = np.array(list(dn.keys()))
            uzn = np.array([v[2] for v in dn.values()])
            ok = np.isfinite(ref[ids, 2])
            ctr_n = int(top_nodes[np.argmin(np.hypot(*coords[top_nodes, :2].T))])
            cmp_ = {"nodes_compared": int(ok.sum()), "max_abs_diff_uz_mm": float(np.abs(uzn[ok] - ref[ids[ok], 2]).max()),
                    "ccx_max_abs_uz": float(np.nanmax(np.abs(ref[ids[ok], 2]))),
                    "nastran_max_abs_uz": float(np.abs(uzn).max()),
                    "centre_wet_uz_ccx": float(ref[ctr_n, 2]), "centre_wet_uz_nastran": dn.get(ctr_n, (0, 0, np.nan))[2],
                    "seconds": sec, "status": st, "files": os.path.join(nd, nm)}
            print("  Nastran vs CalculiX:", cmp_, flush=True)
            json.dump(cmp_, open(os.path.join(nd, nm + "_compare.json"), "w"), indent=1)
        # the printed displacements are only for the check; the .OUT is large, keep the .nas/.FNO for the user
        o = os.path.join(nd, nm + ".OUT")
        if os.path.exists(o) and os.path.getsize(o) > 5e6:
            os.replace(o, os.path.join(work, nm + ".OUT"))

    unl = F.Face(tri6(fc["bottom"])[:, :3], coords)
    lod = F.Face(tri6(fc["top"])[:, :3], coords)
    rr = PCD / 2 - HOLE / 2 - 3.0
    summary = {"case": A.case, "model": A.model, "nodes": int(len(node_tags)), "inputs": vars(A)}
    main_nodes = np.unique(np.asarray(gmsh.model.mesh.getNodes(3, main_v[1], includeBoundary=True)[0], np.int64))
    stiff_nodes = np.setdiff1d(node_tags, main_nodes)
    for name, (d, s) in cases.items():
        vm = F.von_mises(s)
        per = []
        for xc, yc in holes_xy:
            th = math.atan2(yc, xc)
            L = F.linearise(coords, conn, s, (rr * math.cos(th), rr * math.sin(th)), 0.0, T, n=21)
            per.append(max(L["vm_linearised_z0_MPa"], L["vm_linearised_z1_MPa"]))
        Lc = F.linearise(coords, conn, s, (0.0, 0.0), 0.0, T, n=21)
        pm = main_nodes[np.isfinite(vm[main_nodes])]
        i = int(pm[np.argmax(vm[pm])])
        res = {"centre_vm_dry_face": unl.at(vm, 0, 0), "centre_vm_wet_face": lod.at(vm, 0, 0),
               "centre_linearised": max(Lc["vm_linearised_z0_MPa"], Lc["vm_linearised_z1_MPa"]),
               "centre_uz": unl.at(d[:, 2], 0, 0), "inline_hole_lin_min": min(per), "inline_hole_lin_max": max(per),
               "plate_max_vm": float(vm[i]), "plate_max_at": [round(float(v), 1) for v in coords[i]]}
        if len(stiff_nodes):
            sn = stiff_nodes[np.isfinite(vm[stiff_nodes])]
            j = int(sn[np.argmax(vm[sn])])
            res["stiffener_max_vm"] = float(vm[j])
            res["stiffener_max_at"] = [round(float(v), 1) for v in coords[j]]
        if A.model == "B" and name != "B_ep":
            comp = d[gn, 2]  # +z = towards the mating flange = gasket compression
            wv = np.array([gw[n] for n in gn])
            res["gasket_min_comp_mm"] = float(comp.min())
            res["gasket_max_comp_mm"] = float(comp.max())
            res["gasket_open_nodes"] = int((comp < 0).sum())
            res["gasket_open_area_pct"] = float(100 * wv[comp < 0].sum() / wv.sum())
            res["gasket_force_kN"] = float((A.kg * wv * np.maximum(comp, 0)).sum() / 1000)
            res["gasket_tension_kN_residual"] = float((1e-3 * A.kg * wv * np.minimum(comp, 0)).sum() / 1000)
            res["gasket_max_stress_MPa"] = float(A.kg * comp.max())
            np.savez(os.path.join(out, f"gasket_{name}.npz"), xy=coords[gn, :2], comp=comp, w=wv, kg=A.kg)
            if name == "B_total":
                gg = np.array([g for g, _ in gnd_g])
                res["check_gasket_ground_RFz_kN"] = float(tot[2][gg, 2].sum() / 1000)
                hx = np.array(holes_xy)
                per_bolt = np.full(40, A.preload)
                for n, w in ww.items():
                    k = int(np.argmin(np.hypot(hx[:, 0] - coords[n, 0], hx[:, 1] - coords[n, 1])))
                    per_bolt[k] -= kb_area * w * (d[n, 2] - uz0[n]) / 1000
                res["bolt_force_min_kN"] = float(per_bolt.min())
                res["bolt_force_max_kN"] = float(per_bolt.max())
                res["bolt_force_total_kN"] = float(per_bolt.sum())
                res["bolt_force_per_hole_kN"] = [round(float(v), 2) for v in per_bolt]
                res["pressure_under_open_gasket_kN"] = wet_kN["B_tot"]
                res["check_H_plus_gasket_kN"] = float(H / 1000 + wet_kN["B_tot"] + res["gasket_force_kN"])
        if len(stiff_nodes):
            rs = np.hypot(coords[sn, 0], coords[sn, 1])
            for lab, m in (("stiff_r_lt_700", rs < 700), ("stiff_r_700_850", (rs >= 700) & (rs < 850)), ("stiff_r_gt_850", rs >= 850)):
                res[lab] = float(vm[sn][m].max()) if m.any() else None
        rp = np.hypot(coords[pm, 0], coords[pm, 1])
        for lab, m in (("plate_r_lt_700", rp < 700), ("plate_r_700_860", (rp >= 700) & (rp < 860)), ("plate_r_gt_860", rp >= 860)):
            k = pm[m][np.argmax(vm[pm[m]])]
            res[lab] = float(vm[k])
            res[lab + "_at"] = [round(float(v)) for v in coords[k]]
        res["plate_nodes_over_limit_pct"] = float(100 * (vm[pm] > 301.5).mean())
        if name == "B_ep":
            res["peeq_max_plate_pct"] = float(100 * ep_pe[pm].max())
            res["peeq_max_plate_at"] = [round(float(v)) for v in coords[pm[np.argmax(ep_pe[pm])]]]
            res["plate_nodes_yielded_pct"] = float(100 * (ep_pe[pm] > 1e-5).mean())
            if len(stiff_nodes):
                res["peeq_max_stiff_pct"] = float(100 * ep_pe[sn].max())
                res["peeq_max_stiff_at"] = [round(float(v)) for v in coords[sn[np.argmax(ep_pe[sn])]]]
        if name == "B_total":
            np.savez_compressed(os.path.join(out, "nodes_B_total.npz"), xyz=xyz, vm=vm[node_tags], uz=d[node_tags, 2],
                                plate=np.isin(node_tags, main_nodes))
        summary[name] = res
        print(name, {k: (round(v, 3) if isinstance(v, float) else v) for k, v in res.items()}, flush=True)
        F.plot_face(unl, vm, f"{A.case} model {A.model} {name}: von Mises, dry (outside) face",
                    "von Mises [MPa]", os.path.join(out, f"vm_dry_{name}.png"),
                    marks=[(0, 0, f"centre {res['centre_vm_dry_face']:.0f}")])
        F.plot_face(unl, d[:, 2], f"{A.case} model {A.model} {name}: Uz (mm)", "Uz [mm]",
                    os.path.join(out, f"uz_{name}.png"), cmap="turbo_r")
        np.save(os.path.join(work, f"{name}_vm.npy"), vm)
    json.dump(summary, open(os.path.join(out, f"summary_{A.model}.json"), "w"), indent=1, default=str)
    gmsh.finalize()


if __name__ == "__main__":
    main()
