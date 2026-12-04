"""General gmsh + CalculiX helpers (no job values in here). mm, N, MPa.

Typical use (see selftest.py):
    import fea_lib as F
    F.start(); F.load_step("part.stp") or gmsh geometry; F.mesh(size)
    m = F.Model(); m.fix(face_tags, (1, 2, 3)); m.pressure(face_tags, 0.1); m.springs(face_tags, k_per_area, dof=3)
    r = m.solve("work", "job1"); r.vm, r.u, r.reaction
Pick faces with faces_where(lambda f: ...): f has tag, kind, box, centre, area.
"""
import glob
import math
import os
import shutil
import subprocess
from types import SimpleNamespace as NS

import gmsh
import numpy as np

TET10 = [0, 1, 2, 3, 4, 5, 6, 7, 9, 8]  # gmsh -> CalculiX node order
TET_FACES = {1: (0, 1, 2), 2: (0, 3, 1), 3: (1, 3, 2), 4: (2, 3, 0)}


def find_ccx():
    """ccx_static.exe: env CCX, then tools\\calculix in this or a parent folder, then PATH."""
    if os.environ.get("CCX") and os.path.exists(os.environ["CCX"]):
        return os.environ["CCX"]
    d = os.path.abspath(os.path.dirname(__file__))
    for base in [os.path.abspath(os.path.join(d, *[".."] * k)) for k in range(1, 7)] + [os.getcwd()]:
        h = sorted(glob.glob(os.path.join(base, "tools", "calculix", "**", "ccx_static.exe"), recursive=True))
        if h:
            return h[-1]
    p = shutil.which("ccx_static") or shutil.which("ccx")
    if not p:
        raise SystemExit("CalculiX not found: run setup.ps1 -Install")
    return p


def start(name="job"):
    if gmsh.isInitialized():
        gmsh.finalize()
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    gmsh.model.add(name)


def load_step(path):
    gmsh.model.occ.importShapes(os.path.abspath(path))
    gmsh.model.occ.synchronize()
    return [t for _, t in gmsh.model.getEntities(3)]


def faces():
    out = []
    for _, t in gmsh.model.getEntities(2):
        b = gmsh.model.getBoundingBox(2, t)
        out.append(NS(tag=t, kind=gmsh.model.getType(2, t), box=b, centre=tuple(gmsh.model.occ.getCenterOfMass(2, t)), area=gmsh.model.occ.getMass(2, t)))
    return out


def faces_where(fn):
    return [f.tag for f in faces() if fn(f)]


def mesh(size, curvature=12, local=()):
    """size: global element size. local: [(face_tags, size, growth_slope)] for refinement near faces."""
    f, ids = gmsh.model.mesh.field, []
    for tags, s, slope in local:
        a = f.add("Distance")
        f.setNumbers(a, "SurfacesList", list(tags))
        f.setNumber(a, "Sampling", 40)
        b = f.add("MathEval")
        f.setString(b, "F", f"min({size}, {s} + {slope}*F{a})")
        ids.append(b)
    if ids:
        c = f.add("Min")
        f.setNumbers(c, "FieldsList", ids)
        f.setAsBackgroundMesh(c)
    for k, v in (("MeshSizeMax", size), ("MeshSizeFromCurvature", curvature), ("MeshSizeExtendFromBoundary", 0 if ids else 1), ("ElementOrder", 2),
                 ("SecondOrderLinear", 0), ("HighOrderOptimize", 1)):
        gmsh.option.setNumber("Mesh." + k, v)
    for alg in (10, 1):  # HXT can fail on slivers: fall back to Delaunay
        try:
            gmsh.option.setNumber("Mesh.Algorithm3D", alg)
            gmsh.model.mesh.generate(3)
            return
        except Exception:  # noqa: BLE001
            gmsh.model.mesh.clear()
    raise SystemExit("meshing failed with HXT and Delaunay")


def von_mises(s):
    a, b, c, d, e, f = s.T
    return np.sqrt(0.5 * ((a - b) ** 2 + (b - c) ** 2 + (c - a) ** 2) + 3 * (d ** 2 + e ** 2 + f ** 2))


def read_frd(path, nmax):
    u, s, r = np.full((nmax + 1, 3), np.nan), np.full((nmax + 1, 6), np.nan), np.zeros((nmax + 1, 3))
    pe, block, nc = np.zeros(nmax + 1), None, 0
    with open(path) as fh:
        for ln in fh:
            if ln.startswith(" -4"):
                n = ln[5:13].strip()
                block, nc = {"DISP": (u, 3), "STRESS": (s, 6), "FORC": (r, 3), "PE": (pe, 1)}.get(n, (None, 0))
            elif ln.startswith(" -1") and block is not None:
                i = int(ln[3:13])
                v = [float(ln[13 + 12 * k:25 + 12 * k]) for k in range(nc)]
                block[i] = v[0] if nc == 1 else v
            elif ln.startswith(" -3"):
                block = None
    return u, s, r, pe


class Model:
    """Linear static model of everything that is meshed now. Values are always given by the caller."""

    def __init__(self, E=None, nu=None):
        if E is None or nu is None:
            raise SystemExit("give E and nu for this job's material")
        self.E, self.nu = E, nu
        t, x, _ = gmsh.model.mesh.getNodes()
        self.tags = np.asarray(t, int)
        self.xyz = np.full((self.tags.max() + 1, 3), np.nan)
        self.xyz[self.tags] = np.asarray(x).reshape(-1, 3)
        et, cn = [], []
        for _, v in gmsh.model.getEntities(3):
            ty, el, nd = gmsh.model.mesh.getElements(3, v)
            k = list(ty).index(11)
            et.append(np.asarray(el[k], int))
            cn.append(np.asarray(nd[k], int).reshape(-1, 10)[:, TET10])
        self.et, self.cn = np.concatenate(et), np.vstack(cn)
        self.lookup = {frozenset((c[i], c[j], c[k])): (e, f) for e, c in zip(self.et, self.cn) for f, (i, j, k) in TET_FACES.items()}
        self.bc, self.pr, self.sp, self.cl, self.gnd = [], [], [], [], []
        self.applied = np.zeros(3)
        self._e, self._n = int(self.et.max()) + 10, int(self.tags.max()) + 1

    def tri(self, fs):
        out = []
        for f in fs:
            ty, _, nd = gmsh.model.mesh.getElements(2, f)
            out.append(np.asarray(nd[list(ty).index(9)], int).reshape(-1, 6))
        return np.vstack(out)

    def nodes(self, fs):
        return np.unique(self.tri(fs))

    def area(self, fs):
        p = self.xyz[self.tri(fs)[:, :3]]
        return float(0.5 * np.linalg.norm(np.cross(p[:, 1] - p[:, 0], p[:, 2] - p[:, 0]), axis=1).sum())

    def fix(self, fs, dofs):
        self.bc += [(int(n), dofs) for n in self.nodes(fs)]

    def fix_nodes(self, nodes, dofs):
        self.bc += [(int(n), dofs) for n in nodes]

    def pressure(self, fs, p):
        """Positive pushes on the face. Adds the resultant to 'applied' (needed for the balance check)."""
        tr = self.tri(fs)[:, :3]
        self.pr.append(([self.lookup[frozenset(t)] for t in tr], p))
        for t in tr:
            e, f = self.lookup[frozenset(t)]
            c = self.cn[np.searchsorted(self.et, e)] if (np.diff(self.et) > 0).all() else self.cn[np.where(self.et == e)[0][0]]
            q = self.xyz[t]
            n = 0.5 * np.cross(q[1] - q[0], q[2] - q[0])
            if np.dot(n, self.xyz[c[:4]].mean(0) - q[0]) < 0:
                n = -n  # inward
            self.applied += p * n

    def springs(self, fs, k_area, dof):
        """Elastic foundation on faces: stiffness per area (N/mm per mm2) in one direction, to ground."""
        w = {}
        for t in self.tri(fs):
            q = self.xyz[t[:3]]
            a = 0.5 * np.linalg.norm(np.cross(q[1] - q[0], q[2] - q[0]))
            for n in t[3:]:
                w[int(n)] = w.get(int(n), 0.0) + a / 3
        bins = {}
        for n, a in w.items():
            bins.setdefault(round(math.log(k_area * a) / 0.01), []).append(n)
        for b, ns in bins.items():
            el = []
            for n in ns:
                self._e += 1
                el.append(f"{self._e}, {n}, {self._n}")
                self.gnd.append(self._n)
                self._n += 1
            i = len(self.sp)
            self.sp.append("\n".join([f"*ELEMENT, TYPE=SPRING2, ELSET=SP{i}"] + el + [f"*SPRING, ELSET=SP{i}", f"{dof},{dof}", f"{math.exp(b * 0.01):.6e}"]))

    def solve(self, work, job, yield_MPa=None, threads=None, solver=None, max_balance_pct=0.5):
        """yield_MPa: elastic-perfectly plastic run. Returns u, vm, reaction sum, plastic strain. Stops when the force balance is worse than max_balance_pct."""
        os.makedirs(work, exist_ok=True)
        p = os.path.join(work, job + ".inp")
        solver = solver or ("SPOOLES" if self.sp and 3 * len(self.tags) < 1.15e6 else "ITERATIVE CHOLESKY" if self.sp else None)
        with open(p, "w") as fh:
            fh.write("*NODE, NSET=NALL\n" + "".join(f"{n}, {x:.6f}, {y:.6f}, {z:.6f}\n" for n, (x, y, z) in zip(self.tags, self.xyz[self.tags])))
            if self.gnd:
                fh.write("*NODE, NSET=GND\n" + "".join(f"{g}, 0., 0., 0.\n" for g in self.gnd))
            fh.write("*ELEMENT, TYPE=C3D10, ELSET=EALL\n" + "".join(f"{e}, " + ", ".join(map(str, c)) + "\n" for e, c in zip(self.et, self.cn)))
            for i, (fl, _) in enumerate(self.pr):
                fh.write(f"*SURFACE, NAME=S{i}, TYPE=ELEMENT\n" + "".join(f"{e}, S{f}\n" for e, f in fl))
            fh.write("\n".join(self.sp) + ("\n" if self.sp else ""))
            fh.write(f"*MATERIAL, NAME=M\n*ELASTIC\n{self.E}, {self.nu}\n")
            if yield_MPa:
                fh.write(f"*PLASTIC\n{yield_MPa}, 0.\n{yield_MPa + 100}, 1.\n")
            fh.write("*SOLID SECTION, ELSET=EALL, MATERIAL=M\n*STEP, INC=200\n*STATIC" + (f", SOLVER={solver}" if solver else "") + "\n" + ("0.25, 1., 1e-4, 0.5\n" if yield_MPa else "") + "*BOUNDARY\n")
            if self.gnd:
                fh.write("GND, 1, 3\n")
            fh.write("".join(f"{n}, {d}, {d}\n" for n, ds in self.bc for d in ds))
            fh.write("*DSLOAD\n" + "".join(f"S{i}, P, {pp}\n" for i, (_, pp) in enumerate(self.pr)))
            fh.write("*NODE FILE, FREQUENCY=999\nU, RF\n*EL FILE, FREQUENCY=999\nS" + (", PEEQ" if yield_MPa else "") + "\n*END STEP\n")
        th = str(threads or os.cpu_count())
        eq = "1" if solver == "SPOOLES" else th  # SPOOLES with several threads was wrong in about 1 of 15 runs (2026-11-25, springs): use one
        env = dict(os.environ, OMP_NUM_THREADS=th, CCX_NPROC_EQUATION_SOLVER=eq, CCX_NPROC_STIFFNESS=th, CCX_NPROC_RESULTS=th)
        with open(os.path.join(work, job + ".log"), "w") as lg:
            rc = subprocess.run([find_ccx(), "-i", job], cwd=work, env=env, stdout=lg, stderr=subprocess.STDOUT).returncode
        frd = os.path.join(work, job + ".frd")
        if rc or not os.path.exists(frd):
            raise SystemExit(f"CalculiX failed (exit {rc}); see {job}.log (exit 3221225477 = model too big for SPOOLES: coarsen)")
        u, s, r, pe = read_frd(frd, self._n)
        # load that lands directly on held nodes is not seen in RF: a few 0.1 % on coarse meshes
        held = sorted({n for n, _ in self.bc}) + list(self.gnd)
        reac = np.nansum(r[held], axis=0)
        bal = 100 * np.linalg.norm(reac + self.applied) / max(np.linalg.norm(self.applied), 1e-9)
        if max_balance_pct is not None and bal > max_balance_pct:
            raise SystemExit(f"{job}: force balance {bal:.2f} % is worse than {max_balance_pct} %: do not use this result (check the model, rerun, try another solver or finer mesh)")
        return NS(u=u, s=s, vm=von_mises(s), peeq=pe, reaction=reac, applied=self.applied, balance_pct=bal)

    def nearest(self, p):
        return int(self.tags[np.argmin(np.linalg.norm(self.xyz[self.tags] - np.asarray(p, float), axis=1))])
