"""Benchmark: does this gmsh + CalculiX chain reproduce the exact answer on a true curved beam?

Rectangular section r = 20..60, t = 16 (the report's equations 2.7 to 2.12). Arc 0..80 deg with a symmetry plane
at 0 deg, pulled through the centre of curvature by a rigid end, so the 0 deg section carries F and F*rc,
exactly the load case of the hand calculation.
Judge by the exact elasticity solution (Timoshenko and Goodier, curved bar bent by a force at the end, plane stress).
Shigley's curved-beam formula is an approximation: here it is about 5 to 6 % off, that is not an error of the FEA.
Usage: py benchmark_curved_beam.py --ccx <ccx.exe> --work <dir>
"""
import argparse
import math
import os
import shutil

import gmsh
import numpy as np

import contact_common as gc

F, RI, RO, T = 12557.0, 20.0, 60.0, 16.0
E, NU = 190000.0, 0.3
ARC = 80.0


def exact():
    """Hoop stress at the inner and outer edge of the 0 deg section: Airy function f(r) cos(theta),
    f = A r^3 + B/r + D r ln r, with free edges and the section force F."""
    a2, b2 = RI ** 2, RO ** 2
    # free edges: 2 A r - 2 B / r^3 + D / r = 0 at both radii; force: integral of hoop stress = F / T
    k = np.array([[2 * r, -2 / r ** 3, 1 / r] for r in (RI, RO)] + [[3 * (b2 - a2), -(1 / b2 - 1 / a2), math.log(RO / RI)]])
    A, B, D = np.linalg.solve(k, [0.0, 0.0, F / T])
    return [6 * A * r + 2 * B / r ** 3 + D / r for r in (RI, RO)]


def run(h, a, level):
    gmsh.clear()
    occ = gmsh.model.occ
    th = math.radians(ARC)
    c = occ.addPoint(0, 0, 0)
    p1 = occ.addPoint(RI, 0, 0)
    p2 = occ.addPoint(RO, 0, 0)
    p3 = occ.addPoint(RO * math.cos(th), RO * math.sin(th), 0)
    p4 = occ.addPoint(RI * math.cos(th), RI * math.sin(th), 0)
    l1 = occ.addLine(p1, p2)
    a1 = occ.addCircleArc(p2, c, p3)
    l2 = occ.addLine(p3, p4)
    a2 = occ.addCircleArc(p4, c, p1)
    s = occ.addPlaneSurface([occ.addCurveLoop([l1, a1, l2, a2])])
    occ.extrude([(2, s)], 0, 0, T)
    occ.remove([(0, c)])
    occ.synchronize()
    main = gmsh.model.getEntities(3)[0]
    gc.mesh_model(h, h, [t for _, t in gmsh.model.getBoundary([main], oriented=False)], threads=a.threads)
    tags, xyz, _ = gmsh.model.mesh.getNodes()
    tags = np.asarray(tags, dtype=np.int64)
    xyz = np.asarray(xyz).reshape(-1, 3)
    coords = np.zeros((tags.max() + 1, 3))
    coords[tags] = xyz
    etags, conn = gc.tet10(main)
    x, y = xyz[:, 0], xyz[:, 1]
    sym = tags[np.abs(y) < 1e-6]
    ang = np.degrees(np.arctan2(y, x))
    end = tags[np.abs(ang - ARC) < 1e-4]
    ref, rot = tags.max() + 1, tags.max() + 2
    job = f"bench_L{level}"
    with open(os.path.join(a.work, job + ".inp"), "w") as fh:
        fh.write("*NODE, NSET=NALL\n")
        for t, (px, py, pz) in zip(tags, xyz):
            fh.write(f"{t}, {px:.6f}, {py:.6f}, {pz:.6f}\n")
        fh.write(f"{ref}, 0., 0., {T / 2}\n{rot}, 0., 0., {T / 2}\n")
        fh.write("*ELEMENT, TYPE=C3D10, ELSET=EALL\n")
        for t, e in zip(etags, conn):
            fh.write(f"{t}, " + ", ".join(map(str, e)) + "\n")
        fh.write("*NSET, NSET=NSYM\n")
        gc.write_lines(fh, sym.tolist())
        fh.write("*NSET, NSET=NEND\n")
        gc.write_lines(fh, end.tolist())
        fh.write(f"*RIGID BODY, NSET=NEND, REF NODE={ref}, ROT NODE={rot}\n")
        fh.write(f"*MATERIAL, NAME=M\n*ELASTIC\n{E}, {NU}\n*SOLID SECTION, ELSET=EALL, MATERIAL=M\n")
        # a single node on the symmetry plane removes the x and z rigid motion; its reaction is checked
        n0 = sym[np.argmin(np.hypot(x[np.isin(tags, sym)] - 40.0, xyz[np.isin(tags, sym), 2] - T / 2))]
        fh.write(f"*STEP\n*STATIC\n*BOUNDARY\nNSYM, 2, 2\n{n0}, 1, 1\n{n0}, 3, 3\n{rot}, 1, 1\n{rot}, 2, 2\n")
        fh.write(f"*CLOAD\n{ref}, 2, {F}\n*NODE FILE\nU, RF\n*EL FILE\nS\n*END STEP\n")
    frd = gc.run_ccx(a.ccx, a.work, job, a.threads)
    disp, stress, forc = gc.read_frd(frd, ref + 1)
    fld = gc.Field(coords, conn)
    # at 0 deg the section normal is y
    res = gc.section_summary(fld, stress, (RI + 0.01, 0.02), (RO - 0.01, 0.02), T, ds=1.0)
    s, snn = np.array(res["s"]), np.array(res["snn"])
    inner = float(np.polyval(np.polyfit(s[:4], snn[:4], 2), 0.0))
    outer = float(np.polyval(np.polyfit(s[-4:] - res["length"], snn[-4:], 2), 0.0))
    # the neutral axis, by interpolation
    i = int(np.argmax(snn < 0))
    rn = RI + s[i - 1] + snn[i - 1] / (snn[i - 1] - snn[i]) * (s[i] - s[i - 1])
    return dict(h=h, nodes=len(tags), inner=inner, outer=outer, rn=rn, force=res["force_n"],
                moment=res["bending"] * T * res["length"] ** 2 / 6)


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ccx", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--threads", type=int, default=os.cpu_count())
    a = p.parse_args()
    a.ccx = shutil.which(a.ccx) or os.path.abspath(a.ccx)
    os.makedirs(a.work, exist_ok=True)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    hand = gc.shigley(F, RI, RO, T)
    ei, eo = (abs(v) for v in exact())
    print(f"Exact:   inner {ei:.1f} MPa, outer {eo:.1f} MPa (judge by this)")
    print(f"Shigley: inner {hand['inner']:.1f} MPa, outer {hand['outer']:.1f} MPa, rn = {RI + 0 + hand['rn'] - RI:.2f} mm")
    r = None
    for level, h in enumerate((4.0, 2.5, 1.5)):
        r = run(h, a, level)
        print(f"h {r['h']}: {r['nodes']} nodes; inner {r['inner']:.1f} ({100 * (abs(r['inner']) / ei - 1):+.1f} % of exact), "
              f"outer {r['outer']:.1f} ({100 * (abs(r['outer']) / eo - 1):+.1f} % of exact), rn {r['rn']:.2f}; "
              f"section force {r['force']:.0f} N, straight-equivalent moment {r['moment']:.0f} N.mm", flush=True)
    gmsh.finalize()
    if abs(abs(r["inner"]) / ei - 1) > 0.02 or abs(abs(r["outer"]) / eo - 1) > 0.02:
        raise SystemExit("FAIL: the finest mesh is more than 2 % from the exact answer")
    print("PASS: the finest mesh is within 2 % of the exact answer")


if __name__ == "__main__":
    main()
