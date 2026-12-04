"""Clean stress pictures from the Inventor Nastran results: no mesh, part outlines kept, SAME colour scale for all designs.

    py inn_render.py CASE [CASE ...] [--nas CASE=path.nas]
Reads the mesh from the deck Inventor Nastran wrote (.nas) and the nodal von Mises / Uz saved by inn_run_case.py
(nodes_vm.npz). Undeformed shape. Colours 0..301.5 MPa (limit 0.9 x 335); anything above the limit is magenta.
Probe labels: the maximum of each region that matters, read from the same numbers.
Output: results_example/inventor_nastran/CASE/clean/*.png
"""
import json
import os
import sys

import numpy as np
import pyvista as pv
from scipy.spatial import cKDTree

ROOT = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "mcp"))
import results as R  # noqa: E402

pv.OFF_SCREEN = True
B = os.path.join(ROOT, "results_example", "inventor_nastran")
LIM = 301.5
TITLE = {"plain": "Plain plate", "grid": "# grid, 4 flat bars 25 x 200", "cross": "+ cross, 2 flat bars 30 x 250",
         "ibeam": "Single I-beam, sharp-cornered model (old)", "icross": "I-beam cross, sharp-cornered model (old)",
         "ibeam_r": "Single I-beam, real profile, square-cut ends", "icross_r": "I-beam cross, real profile, square-cut ends",
         "ibeam_s": "Single I-beam, real profile, smooth ends", "icross_s": "I-beam cross, real profile, smooth ends (step 1)",
         "icross_f": "I-beam cross, real profile, smooth ends + rounded crossing",
         "f3": "Three flat bars 25 x 200", "i2": "Two I-beams 305x165x54, straight cut", "i3": "Three I-beams 203x133x25"}


def find_nas(case):
    out = []
    for base in (os.path.join(B, case, "model"),):
        for d, _, fs in os.walk(base):
            if "print_all" in d or "eqcheck" in d:
                continue
            out += [os.path.join(d, f) for f in fs if f.lower().endswith(".nas")]
    if out:
        return max(out, key=os.path.getsize)
    return json.load(open(os.path.join(B, case, "setup.json")))["nas"]


def surface(case, nas):
    units, grids, tets = R.read_deck(nas)
    L = R.UNITS[units][0]
    ids = np.array(sorted(grids))
    pts = np.array([grids[g] for g in ids]) * L
    pos = {g: i for i, g in enumerate(ids)}
    t4 = np.array([[pos[n] for n in ns[:4]] for ns in tets.values()])
    f = np.vstack([t4[:, [0, 1, 2]], t4[:, [0, 1, 3]], t4[:, [0, 2, 3]], t4[:, [1, 2, 3]]])
    opp = np.concatenate([t4[:, 3], t4[:, 2], t4[:, 1], t4[:, 0]])  # 4th corner: turn every face outwards
    nrm = np.cross(pts[f[:, 1]] - pts[f[:, 0]], pts[f[:, 2]] - pts[f[:, 0]])
    flip = np.einsum("ij,ij->i", nrm, pts[opp] - pts[f[:, 0]]) > 0
    f[flip] = f[flip][:, [0, 2, 1]]
    key = np.sort(f, axis=1)
    _, idx, cnt = np.unique(key, axis=0, return_index=True, return_counts=True)
    f = f[idx[cnt == 1]]  # outer faces only
    used, inv = np.unique(f, return_inverse=True)
    p = pts[used]
    f = inv.reshape(-1, 3)
    d = np.load(os.path.join(B, case, "nodes_vm.npz"))
    dist, j = cKDTree(d["xyz"]).query(p)
    vm = np.where(dist < 0.05, d["vm"][j], np.nan)  # the Ø10 restraint disks have no value (grey)
    s = pv.PolyData(p, np.hstack([np.full((len(f), 1), 3), f]).ravel())
    s.point_data["vm"] = vm
    return s, d


def label_max(d, sel, name):
    x, v = d["xyz"][sel], d["vm"][sel]
    if not len(v):
        return None
    i = int(np.argmax(v))
    return x[i], f"{name} {v[i]:.0f}"


def add_legend(path):
    """Colour legend on a white strip to the right of the picture (never over the model)."""
    import matplotlib
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt
    from PIL import Image
    im = Image.open(path).convert("RGB")
    lp = os.path.join(os.path.dirname(path), "_legend.png")
    cm = plt.get_cmap("turbo").copy()
    cm.set_over("magenta")
    fg = plt.figure(figsize=(2.3, im.height / 200))
    ax = fg.add_axes([0.12, 0.12, 0.2, 0.7])
    sm = plt.cm.ScalarMappable(norm=plt.Normalize(0, LIM), cmap=cm)
    cb = fg.colorbar(sm, cax=ax, extend="max", extendfrac=0.06, ticks=[0, 50, 100, 150, 200, 250, LIM])
    cb.ax.set_yticklabels(["0", "50", "100", "150", "200", "250", "301.5\n(limit)"], fontsize=13)
    fg.text(0.05, 0.88, "von Mises\n[MPa]\npink = over limit", fontsize=12, va="bottom")
    fg.savefig(lp, dpi=200, facecolor="white")
    plt.close(fg)
    lg = Image.open(lp).convert("RGB")
    out = Image.new("RGB", (im.width + lg.width, im.height), "white")
    out.paste(im, (0, 0))
    out.paste(lg, (im.width, 0))
    out.save(path)
    os.remove(lp)


def shot(s, path, cam, title, labels, zoom=1.0, parallel=False):
    p = pv.Plotter(off_screen=True, window_size=(2100, 1400))
    p.set_background("white")
    p.add_mesh(s, scalars="vm", cmap="turbo", clim=[0, LIM], above_color="magenta", nan_color="lightgrey",
               smooth_shading=True, split_sharp_edges=True, feature_angle=35, specular=0.1, ambient=0.25, show_scalar_bar=False)
    e = s.extract_feature_edges(feature_angle=30, boundary_edges=False, non_manifold_edges=False, manifold_edges=False)
    p.add_mesh(e, color="black", line_width=2)
    if labels:
        p.add_point_labels(np.array([q for q, _ in labels]), [t for _, t in labels], font_size=46, point_size=16,
                           point_color="black", text_color="black", shape_color="white", shape_opacity=0.85,
                           always_visible=True, tolerance=0.02)
    p.camera_position = cam
    if parallel:
        p.enable_parallel_projection()
        p.camera.parallel_scale = 1060
    p.camera.zoom(zoom)
    p.screenshot(path)
    p.close()
    add_legend(path)


def main(case, nas):
    s, d = surface(case, nas)
    x, v = d["xyz"], d["vm"]
    r = np.hypot(x[:, 0], x[:, 1])
    st, dry, wet = x[:, 2] < -0.01, abs(x[:, 2]) < 0.01, x[:, 2] > 44.9
    out = os.path.join(B, case, "clean")
    os.makedirs(out, exist_ok=True)
    t = TITLE[case]
    L1 = [q for q in (label_max(d, dry & (r < 5), "centre"), label_max(d, dry & (r < 840), "plate max (r<840)"),
                      label_max(d, st & (r < 100), "stiffener centre"), label_max(d, st, "stiffener max")) if q]
    Lw = [q for q in (label_max(d, wet & (abs(r - 25) < 12), "centre"),
                      label_max(d, wet & (abs(r - 855.5) < 2), "on support line"),
                      label_max(d, wet & (abs(r - 855.5) > 15), "off support line")) if q]
    up = (0, 0, -1)
    shot(s, os.path.join(out, "1_dry_iso.png"), [(2300, -2500, -2300), (0, 0, -60), up], t + "\ndry (outside) face", L1, 1.15)
    shot(s, os.path.join(out, "2_wet_face.png"), [(0, 0, 4000), (0, 0, 45), (0, 1, 0)], t + "\nwet (pressure) face", Lw, 1.0, True)
    if st.any():
        near = st & (x[:, 0] > 700) & (abs(x[:, 1]) < 400)
        Le = [q for q in (label_max(d, near, "end max"), label_max(d, near & (r < 850) & (r > 800), "r 800-850")) if q]
        yc = 287.5 if case in ("grid", "i2") else 0.0
        shot(s, os.path.join(out, "3_end.png"), [(1750, yc - 900, -900), (850, yc, -110), up], t + "\nstiffener end", Le, 1.5)
        c = (287.5, 287.5) if case == "grid" else (0.0, 287.5) if case == "i2" else (0.0, 0.0)
        m = st & (np.hypot(x[:, 0] - c[0], x[:, 1] - c[1]) < 260)
        Lc = [q for q in (label_max(d, m, "max here"),) if q]
        shot(s, os.path.join(out, "4_middle.png"), [(c[0] + 750, c[1] - 850, -1000), (c[0], c[1], -150), up],
             t + ("\ncrossing" if "cross" in case or case == "grid" else "\nmiddle of the beam"), Lc, 1.4)
    print(case, "ok", os.listdir(out), flush=True)


if __name__ == "__main__":
    for c in sys.argv[1:]:
        main(c, find_nas(c))
