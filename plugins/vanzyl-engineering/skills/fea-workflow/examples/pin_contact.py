"""Hook pin contact check: Ø29 pin in the Ø30 bores of the two 12.5 mm rings (frictionless, half model on x = 0).

Usage: py pin_contact.py --ccx tools\\calculix\\calculix_2.23_4win\\ccx_static.exe --work <dir>
Rings Ø85, outer surface fixed (welded in the plate), z = 0..12.5 and 87.5..100; real hook position z = 41..57.
Writes results_pin/contact.json.
"""
import argparse
import json
import os
import shutil

import gmsh
import numpy as np

import contact_common as gc
import pin_fea as hp

R, FF = hp.R, hp.FF
YC = 0.5 + 0.001  # bore centre: the pin sits on the bottom of the bore, 1 micron overlap to start the contact
RB, RO = 15.0, 42.5
BANDS = ((0.0, 12.5), (87.5, 100.0))


def build():
    gmsh.clear()
    occ = gmsh.model.occ
    c1 = occ.addCone(0, 0, 0, 0, 0, 2, 12.5, R)
    c2 = occ.addCylinder(0, 0, 2, 0, 0, 98, R)
    pin, _ = occ.fuse([(3, c1)], [(3, c2)])
    box = occ.addBox(0, -20, -5, 20, 40, 110)
    pin, _ = occ.intersect(pin, [(3, box)])
    tools = [(2, occ.addRectangle(0, -20, z, 20, 40)) for z in (12.5, 41.0, 57.0, 87.5)]
    ry = occ.addRectangle(0, -5, 0, 20, 110)
    occ.rotate([(2, ry)], 0, 0, 0, 1, 0, 0, np.pi / 2)
    pin_parts, _ = occ.fragment(pin, tools + [(2, ry)])
    rings = []
    for z0, z1 in BANDS:
        o = occ.addCylinder(0, YC, z0, 0, 0, z1 - z0, RO)
        b = occ.addCylinder(0, YC, z0 - 1, 0, 0, z1 - z0 + 2, RB)
        cut, _ = occ.cut([(3, o)], [(3, b)])
        hb = occ.addBox(0, YC - 50, z0 - 1, 50, 100, z1 - z0 + 2)
        half, _ = occ.intersect(cut, [(3, hb)])
        rings.append(half[0])
    occ.synchronize()
    stray = [(2, t) for _, t in gmsh.model.getEntities(2) if len(gmsh.model.getAdjacencies(2, t)[0]) == 0]
    if stray:
        occ.remove(stray, recursive=True)
        occ.synchronize()
    pins = [v for v in gmsh.model.getEntities(3) if v not in rings]
    return pins, rings


def main():
    p = argparse.ArgumentParser()
    p.add_argument("--ccx", required=True)
    p.add_argument("--work", required=True)
    p.add_argument("--out", default="results_pin")
    p.add_argument("--h", type=float, default=3.0)
    p.add_argument("--hl", type=float, default=1.0)
    p.add_argument("--k", type=float, default=2e5)
    p.add_argument("--threads", type=int, default=os.cpu_count())
    a = p.parse_args()
    a.ccx = shutil.which(a.ccx) or os.path.abspath(a.ccx)
    os.makedirs(a.work, exist_ok=True)
    os.makedirs(a.out, exist_ok=True)
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    pins, rings = build()

    pin_surfs = {t for v in pins for _, t in gmsh.model.getBoundary([v], oriented=False)}
    load, band_surfs = [], []
    for t in pin_surfs:
        if gmsh.model.getType(2, t) == "Plane":
            continue
        _, cy, cz = gmsh.model.occ.getCenterOfMass(2, t)
        if cy > 0 and 41 < cz < 57:
            load.append(t)
        if cy < 0 and (cz < 12.5 or cz > 87.5):
            band_surfs.append(t)
    bores, outers = [], []
    for v in rings:
        for _, t in gmsh.model.getBoundary([v], oriented=False):
            if gmsh.model.getType(2, t) != "Plane":
                bb = gmsh.model.getBoundingBox(2, t)
                (bores if bb[3] < 20 else outers).append(t)
    hp.do_mesh(a.h, a.hl, load + band_surfs + bores, [], a.threads)
    tags, xyz, coords, _, _ = hp.grab(pins + rings)
    pp = [gc.tet10(v) for v in pins]
    rp = [gc.tet10(v) for v in rings]
    ep, cp = np.concatenate([q[0] for q in pp]), np.vstack([q[1] for q in pp])
    er, cr = np.concatenate([q[0] for q in rp]), np.vstack([q[1] for q in rp])

    p0 = FF / (hp.D * 16.0)
    tris = np.vstack([gc.tri_corners(t) for t in load])
    near = np.isin(cp[:, :4], np.unique(tris)).sum(axis=1) >= 3
    faces = gc.pressure_faces(ep[near], cp[near], tris)
    btri = np.vstack([gc.tri_corners(t) for t in bores])
    near = np.isin(cr[:, :4], np.unique(btri)).sum(axis=1) >= 3
    master = gc.pressure_faces(er[near], cr[near], btri)
    slave = np.unique(np.concatenate([gc.surface_nodes(t) for t in band_surfs]))
    outer = np.unique(np.concatenate([gc.surface_nodes(t) for t in outers]))
    sym = tags[np.abs(coords[tags, 0]) < 1e-6]
    stopz = int(slave[np.argmin(np.abs(coords[slave, 0]) + np.abs(coords[slave, 2] - 95.0) + 10 * np.abs(coords[slave, 1] + R))])

    job = "pin_contact"
    with open(os.path.join(a.work, job + ".inp"), "w") as fh:
        fh.write("*HEADING\nHook pin contact\n*NODE, NSET=NALL\n")
        for t, (x, y, z) in zip(tags, xyz):
            fh.write(f"{t}, {x:.6f}, {y:.6f}, {z:.6f}\n")
        for name, et, cn in (("EPIN", ep, cp), ("ERING", er, cr)):
            fh.write(f"*ELEMENT, TYPE=C3D10, ELSET={name}\n")
            for t, e in zip(et, cn):
                fh.write(f"{t}, " + ", ".join(map(str, e)) + "\n")
        fh.write("*NSET, NSET=SYM\n")
        gc.write_lines(fh, sym.tolist())
        fh.write("*NSET, NSET=OUTER\n")
        gc.write_lines(fh, outer.tolist())
        fh.write("*NSET, NSET=SLV\n")
        gc.write_lines(fh, slave.tolist())
        fh.write("*SURFACE, NAME=SS, TYPE=NODE\nSLV\n*SURFACE, NAME=MS, TYPE=ELEMENT\n")
        for e, fc in master:
            fh.write(f"{e}, S{fc}\n")
        fh.write(f"*MATERIAL, NAME=A304L\n*ELASTIC\n{hp.E}, {hp.NU}\n*SOLID SECTION, ELSET=EPIN, MATERIAL=A304L\n*SOLID SECTION, ELSET=ERING, MATERIAL=A304L\n")
        fh.write(f"*SURFACE INTERACTION, NAME=SI\n*SURFACE BEHAVIOR, PRESSURE-OVERCLOSURE=LINEAR\n{a.k}\n")
        fh.write("*CONTACT PAIR, INTERACTION=SI, TYPE=NODE TO SURFACE\nSS, MS\n")
        fh.write(f"*STEP, INC=200\n*STATIC\n0.2, 1., 0.005, 0.25\n*BOUNDARY\nSYM, 1, 1\nOUTER, 1, 3\n{stopz}, 3, 3\n*DLOAD\n")
        for e, fc in faces:
            fh.write(f"{e}, P{fc}, {p0:.6f}\n")
        fh.write("*NODE FILE\nU, RF\n*EL FILE\nS\n*END STEP\n")
    gmsh.finalize()
    frd = gc.run_ccx(a.ccx, a.work, job, a.threads)
    disp, stress, forc = gc.read_frd(frd, int(tags.max()))
    fld = gc.Field(coords, cp)

    def res(zv, nr=10, nt=20):
        r = (np.arange(nr) + 0.5) * (R - 0.02) / nr
        th = -np.pi / 2 + (np.arange(nt) + 0.5) * np.pi / nt
        rr, tt = np.meshgrid(r, th, indexing="ij")
        w = rr * (R - 0.02) / nr * np.pi / nt * (R / (R - 0.02)) ** 2
        px, py = rr * np.cos(tt), rr * np.sin(tt)
        s = fld.sample(np.column_stack((px.ravel(), py.ravel(), np.full(px.size, zv))), stress).reshape(nr, nt, 6)
        return -2 * float(np.sum(s[:, :, 2] * py * w)), 2 * float(np.sum(s[:, :, 4] * w))

    m49, _ = res(49.0)
    m_a, m_b = res(16.0)[0], res(36.0)[0]
    m_c, m_d = res(84.0)[0], res(64.0)[0]
    # moment is linear outside the load band: the zero crossing gives the effective support position
    z_l = 16.0 - m_a * (36.0 - 16.0) / (m_b - m_a)
    z_r = 84.0 - m_c * (64.0 - 84.0) / (m_d - m_c)
    vm = gc.von_mises(stress)
    pin_nodes = np.unique(cp)
    z = coords[pin_nodes, 2]
    v = vm[pin_nodes]
    mid = (z > 16) & (z < 84)
    bands = ~mid
    uy = disp[pin_nodes, 1]
    out = dict(nodes=int(len(tags)), tets=int(len(cp) + len(cr)), h=a.h, h_local=a.hl, k=a.k,
               Ry_half=float(forc[outer, 1].sum()), M49=m49, sig_nom=m49 / hp.Z_EL,
               bottom=float(fld.sample([(0.01, -R + 0.01, 49.0)], stress)[0][2]),
               z_eff_left=z_l, z_eff_right=z_r, span_eff=z_r - z_l,
               vm_span=float(np.nanmax(v[mid])), vm_band=float(np.nanmax(v[bands])),
               uy_min=float(np.nanmin(uy)), uy_max=float(np.nanmax(uy)))
    with open(os.path.join(a.out, "contact.json"), "w") as fh:
        json.dump(out, fh, indent=1)
    print(json.dumps(out, indent=1))


if __name__ == "__main__":
    main()
