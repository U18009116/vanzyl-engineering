"""Clean 3D stress pictures of the CalculiX gasket + bolt runs (no mesh, outlines kept, same scale 0..301.5 as inn_render).

    py ccx_render.py NAME WORKDIR "TITLE" [ENDX ENDY]    NAME = folder in results_example/support, WORKDIR has B_tot.inp
Output: results_example/report_word/ccx_NAME_*.png and the gasket map gasket_NAME.png
"""
import os
import sys

import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pyvista as pv
from scipy.spatial import cKDTree

import inn_render as IR

ROOT = os.path.dirname(os.path.abspath(__file__))
S = os.path.join(ROOT, "results_example", "support")
OUT = os.path.join(ROOT, "results_example", "report_word")
os.makedirs(OUT, exist_ok=True)


def read_inp(path):
    nodes, tets, mode = {}, [], None
    with open(path) as fh:
        for line in fh:
            if line.startswith("*"):
                u = line.upper()
                mode = "n" if u.startswith("*NODE, NSET=NALL") else "e" if "TYPE=C3D10" in u else None
                continue
            if mode == "n":
                a = line.split(",")
                nodes[int(a[0])] = (float(a[1]), float(a[2]), float(a[3]))
            elif mode == "e":
                tets.append([int(q) for q in line.split(",")[1:5]])
    return nodes, np.array(tets)


def surface(name, work):
    nodes, tets = read_inp(os.path.join(work, "B_tot.inp"))
    ids = np.array(sorted(nodes))
    pts = np.array([nodes[i] for i in ids])
    look = np.zeros(ids.max() + 1, int)
    look[ids] = np.arange(len(ids))
    t4 = look[tets]
    f = np.vstack([t4[:, [0, 1, 2]], t4[:, [0, 1, 3]], t4[:, [0, 2, 3]], t4[:, [1, 2, 3]]])
    opp = np.concatenate([t4[:, 3], t4[:, 2], t4[:, 1], t4[:, 0]])
    nrm = np.cross(pts[f[:, 1]] - pts[f[:, 0]], pts[f[:, 2]] - pts[f[:, 0]])
    fl = np.einsum("ij,ij->i", nrm, pts[opp] - pts[f[:, 0]]) > 0
    f[fl] = f[fl][:, [0, 2, 1]]
    _, idx, cnt = np.unique(np.sort(f, axis=1), axis=0, return_index=True, return_counts=True)
    f = f[idx[cnt == 1]]
    used, inv = np.unique(f, return_inverse=True)
    p, f = pts[used], inv.reshape(-1, 3)
    d = np.load(os.path.join(S, name, "nodes_B_total.npz"))
    _, j = cKDTree(d["xyz"]).query(p)
    s = pv.PolyData(p, np.hstack([np.full((len(f), 1), 3), f]).ravel())
    s.point_data["vm"] = d["vm"][j]
    s.point_data["uz"] = d["uz"][j]
    return s, d


def gasket(name, title):
    g = np.load(os.path.join(S, name, "gasket_B_total.npz"))
    xy, c = g["xy"], g["comp"]
    k = float(g["kg"])
    fg, ax = plt.subplots(figsize=(5.2, 4.6))
    o = c < 0
    ax.scatter(*xy[o].T, s=3, color="#c62828", label="open: water gets in")
    q = ax.scatter(*xy[~o].T, s=3, c=k * c[~o], cmap="Greens", vmin=0, vmax=8)
    fg.colorbar(q, ax=ax, label="gasket pressure [MPa]", shrink=0.8)
    ax.set_aspect("equal")
    ax.axis("off")
    ax.legend(loc="center", frameon=False, markerscale=4)
    ax.set_title(title, fontsize=10)
    fg.savefig(os.path.join(OUT, f"gasket_{name}.png"), dpi=200, bbox_inches="tight", facecolor="white")
    plt.close(fg)


def main(name, work, title, end=None):
    s, d = surface(name, work)
    x, v, pl = d["xyz"], d["vm"], d["plate"]
    ok = np.isfinite(v)
    r = np.hypot(x[:, 0], x[:, 1])
    dd = dict(xyz=x, vm=np.where(ok, v, 0))
    L = [q for q in (IR.label_max(dd, pl & (r < 700), "plate inside"), IR.label_max(dd, pl & (r >= 860), "plate, outer ring"),
                     IR.label_max(dd, ~pl & (r < 700), "stiffener"), IR.label_max(dd, ~pl & (r >= 700), "stiffener end")) if q]
    up = (0, 0, -1)
    IR.shot(s, os.path.join(OUT, f"ccx_{name}_dry.png"), [(2300, -2500, -2300), (0, 0, -60), up], title, L, 1.15)
    if end:
        ex, ey = end
        m = ~pl & (x[:, 0] > 600) & (abs(x[:, 1] - ey) < 130)
        mp = pl & (x[:, 0] > 600) & (abs(x[:, 1] - ey) < 130)
        Le = [q for q in (IR.label_max(dd, m, "stiffener"), IR.label_max(dd, mp, "plate")) if q]
        IR.shot(s, os.path.join(OUT, f"ccx_{name}_end.png"), [(ex + 800, ey - 900, -850), (ex, ey, -100), up], title + "\nstiffener end", Le, 1.5)
    ep = os.path.join(S, name, "ep_nodes.npz")
    if end and os.path.exists(ep):
        e = np.load(ep)
        _, j = cKDTree(e["xyz"]).query(s.points)
        s.point_data["pe"] = 100 * e["peeq"][j]
        ex, ey = end
        p = pv.Plotter(off_screen=True, window_size=(2100, 1400))
        p.set_background("white")
        p.add_mesh(s, scalars="pe", cmap=["#d9dce0", "#ffd54f", "#fb8c00", "#c62828"], clim=[0, 0.8], smooth_shading=True, split_sharp_edges=True,
                   feature_angle=35, ambient=0.3, show_scalar_bar=False)
        p.add_mesh(s.extract_feature_edges(feature_angle=30, boundary_edges=False, non_manifold_edges=False, manifold_edges=False), color="black", line_width=2)
        p.camera_position = [(ex + 800, ey - 900, -850), (ex, ey, -100), up]
        p.camera.zoom(1.5)
        p.screenshot(os.path.join(OUT, f"ccx_{name}_yield.png"))
        p.close()
    gasket(name, title)
    print(name, "ok")


if __name__ == "__main__":
    a = sys.argv
    main(a[1], a[2], a[3], (float(a[4]), float(a[5])) if len(a) > 5 else None)
