"""Shared tools for part studies: gmsh mesh -> CalculiX -> sampling and linearisation.

Units mm, N, MPa. Reuses the mesh and solver helpers of plate_pressure_fea.py.
"""
import math
import os

import gmsh
import numpy as np
from scipy.spatial import cKDTree

from plate_pressure_fea import (Face, check_midside, pressure_faces, run_ccx, surface_nodes, tet10, tri_corners,
                        von_mises, write_lines)

__all__ = ["Face", "Field", "bbox_surfaces", "check_midside", "faces_on", "import_step", "linearise", "mesh_model",
           "pressure_faces", "read_frd", "run_ccx", "section", "section_summary", "surface_nodes", "tet10",
           "tri_corners", "von_mises", "write_lines"]


def import_step(step):
    gmsh.model.occ.importShapes(step)
    gmsh.model.occ.synchronize()
    vols = gmsh.model.getEntities(3)
    return max(vols, key=lambda v: gmsh.model.occ.getMass(*v))


def bbox_surfaces(main, box, tol=0.05, kind=None):
    """Tags of boundary surfaces lying inside box = (x0, y0, z0, x1, y1, z1)."""
    out = []
    for dim, tag in gmsh.model.getBoundary([main], oriented=False):
        bb = gmsh.model.getBoundingBox(dim, tag)
        if all(bb[i] >= box[i] - tol for i in range(3)) and all(bb[i + 3] <= box[i + 3] + tol for i in range(3)):
            if kind is None or gmsh.model.getType(dim, tag) == kind:
                out.append(tag)
    return out


def faces_on(main, z):
    """Planar boundary surfaces at height z."""
    out = []
    for dim, tag in gmsh.model.getBoundary([main], oriented=False):
        bb = gmsh.model.getBoundingBox(dim, tag)
        if gmsh.model.getType(dim, tag) == "Plane" and abs(bb[2] - z) < 1e-3 and abs(bb[5] - z) < 1e-3:
            out.append(tag)
    return out


def mesh_model(h, h_local, local_surfaces, grading=1.5, threads=None, turn_angle=30.0):
    """Quadratic tets: global size h, h_local on the given surfaces, size gradient from the grading factor."""
    gmsh.model.mesh.clear()
    f = gmsh.model.mesh.field
    for tag in list(f.list()):
        f.remove(tag)
    f.add("Distance", 1)
    f.setNumbers(1, "SurfacesList", list(local_surfaces))
    f.setNumber(1, "Sampling", 120)
    f.add("MathEval", 2)
    f.setString(2, "F", f"min({h}, {h_local} + {grading - 1.0}*F1)")
    f.setAsBackgroundMesh(2)
    gmsh.option.setNumber("Mesh.MeshSizeMax", h)
    gmsh.option.setNumber("Mesh.MeshSizeMin", h_local)
    gmsh.option.setNumber("Mesh.MeshSizeFromCurvature", round(360.0 / turn_angle))
    gmsh.option.setNumber("Mesh.MeshSizeExtendFromBoundary", 0)
    gmsh.option.setNumber("Mesh.MeshSizeFromPoints", 0)
    gmsh.option.setNumber("Mesh.Algorithm3D", 10)  # HXT
    gmsh.option.setNumber("Mesh.ElementOrder", 2)
    gmsh.option.setNumber("Mesh.SecondOrderLinear", 0)
    gmsh.option.setNumber("Mesh.HighOrderOptimize", 1)
    gmsh.option.setNumber("General.NumThreads", threads or os.cpu_count())
    gmsh.model.mesh.generate(3)


def read_frd(path, max_tag):
    """Nodal DISP (n,3), STRESS (n,6) and reaction FORC (n,3) arrays indexed by node tag."""
    disp = np.full((max_tag + 1, 3), np.nan)
    stress = np.full((max_tag + 1, 6), np.nan)
    forc = np.zeros((max_tag + 1, 3))
    block, ncomp = None, 0
    with open(path) as fh:
        for line in fh:
            if line.startswith(" -4"):
                name = line[5:13].strip()
                block, ncomp = {"DISP": (disp, 3), "STRESS": (stress, 6), "FORC": (forc, 3)}.get(name, (None, 0))
            elif line.startswith(" -1") and block is not None:
                block[int(line[3:13])] = [float(line[13 + 12 * i:25 + 12 * i]) for i in range(ncomp)]
            elif line.startswith(" -3"):
                block = None
    return disp, stress, forc


class Field:
    """Interpolates nodal fields inside the 10-node tets (ccx node order)."""

    MID = ((0, 1), (1, 2), (2, 0), (0, 3), (1, 3), (2, 3))

    def __init__(self, coords, conn):
        self.coords, self.conn = coords, conn
        self.cent = coords[conn[:, :4]].mean(axis=1)
        self.tree = cKDTree(self.cent)

    def _locate(self, p, k=40):
        _, cand = self.tree.query(p, k=min(k, len(self.cent)))
        best, best_l, best_min = None, None, -1e9
        for e in np.atleast_1d(cand):
            x = self.coords[self.conn[e, :4]]
            a = np.column_stack((x[1] - x[0], x[2] - x[0], x[3] - x[0]))
            l123 = np.linalg.solve(a, p - x[0])
            l = np.array([1 - l123.sum(), *l123])
            if l.min() >= -1e-9:
                return e, l
            if l.min() > best_min:
                best, best_l, best_min = e, l, l.min()
        return best, np.clip(best_l, 0, 1) / np.clip(best_l, 0, 1).sum()

    def sample(self, points, values):
        out = []
        for p in np.atleast_2d(points):
            e, l = self._locate(np.asarray(p, float))
            n = [l[i] * (2 * l[i] - 1) for i in range(4)] + [4 * l[i] * l[j] for i, j in self.MID]
            out.append(np.dot(n, values[self.conn[e]]))
        return np.array(out)


def stress_tensor(s):
    return np.array([[s[0], s[3], s[5]], [s[3], s[1], s[4]], [s[5], s[4], s[2]]])


def section(field, stress, p0, p1, thickness, z0=0.0, ds=1.0, nz=8):
    """Section across the plate from p0 to p1 (x, y): through-thickness mean stresses at stations along the path.

    Returns s, sigma_nn (normal to the section), tau_ns (in-plane shear), both averaged through the thickness.
    """
    p0, p1 = np.array(p0, float), np.array(p1, float)
    length = np.linalg.norm(p1 - p0)
    t = (p1 - p0) / length
    n = np.array([-t[1], t[0], 0.0])
    t3 = np.array([t[0], t[1], 0.0])
    ns = max(int(round(length / ds)), 4)
    s = (np.arange(ns) + 0.5) * length / ns
    zs = z0 + (np.arange(nz) + 0.5) * thickness / nz
    pts = np.array([[*(p0 + si * t), z] for si in s for z in zs])
    vals = field.sample(pts, stress).reshape(ns, nz, 6)
    snn, tns = np.zeros(ns), np.zeros(ns)
    for i in range(ns):
        for j in range(nz):
            m = stress_tensor(vals[i, j])
            snn[i] += n @ m @ n / nz
            tns[i] += n @ m @ t3 / nz
    return s, snn, tns


def linearise(s, sig, length):
    """Membrane and bending from a stress profile; bending positive when tension is at s = 0."""
    m = np.trapezoid(sig, s) / length if s[0] < 1e-9 else float(np.mean(sig))
    b = 6.0 / length ** 2 * float(np.mean(sig * (length / 2 - s))) * length
    return m, b


def section_summary(field, stress, p0, p1, thickness, **kw):
    s, snn, tns = section(field, stress, p0, p1, thickness, **kw)
    length = float(np.linalg.norm(np.array(p1, float) - np.array(p0, float)))
    m, b = linearise(s, snn, length)
    return dict(length=length, s=s.tolist(), snn=snn.tolist(), tns=tns.tolist(), membrane=m, bending=b,
                mb_start=m + b, mb_end=m - b, tau_avg=float(np.mean(tns)), force_n=m * length * thickness,
                force_t=float(np.mean(tns)) * length * thickness)


def shigley(F, ri, ro, t, lever=None):
    """Curved-beam stresses on a rectangular section; load F at lever arm from the section centroid."""
    h = ro - ri
    rc = (ri + ro) / 2
    rn = h / math.log(ro / ri)
    e = rc - rn
    area = h * t
    m = F * (lever if lever is not None else rc)
    return dict(rn=rn, e=e, rc=rc, inner=F / area + m * (rn - ri) / (area * e * ri),
                outer=F / area - m * (ro - rn) / (area * e * ro))
