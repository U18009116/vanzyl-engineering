"""Run one flange variant in Inventor Nastran through the inventor-nastran MCP tools (support model A).

    py inn_run_case.py CASE --work DIR [--size 15] [--skip-solve]

STEP from inn_models.py. BCs (as bolted_plate_support_fea.py model A):
  wet face (z = 45): 0.689 MPa on Ø1600; uz = 0 on the gasket band Ø1705..1717 (G = 1711);
                     ux = uy = 0 on the Ø10 centre disk, uy = 0 on the Ø10 disk at (830, 0) (rigid-body modes, ~0 reaction)
  dry face (z = 0):  W = p*pi*800^2 = 1385.3 kN as pressure on the 40 washer annuli Ø66 (bolt load).
Material S355JR (E 210 GPa, nu 0.3), parabolic tets, global size --size.
Outputs in results_example/inventor_nastran/CASE/: shots/*.png, setup.json, results.json. Model + Nastran files in --work.
"""
import argparse
import asyncio
import json
import math
import os
import sys
import time

from mcp import ClientSession, StdioServerParameters
from mcp.client.stdio import stdio_client

ROOT = os.path.dirname(os.path.abspath(__file__))
SRV = os.path.join(os.path.dirname(ROOT), "mcp", "server.py")
sys.path.insert(0, os.path.join(os.path.dirname(ROOT), "mcp"))
import results as R  # noqa: E402

P = 0.689
W = P * math.pi * 800.0 ** 2  # N
HEIGHT = {"plain": 0, "grid": 200.0, "cross": 250.0, "ibeam": 303.4, "icross": 303.4,
          "ibeam_r": 303.4, "icross_r": 303.4, "ibeam_s": 303.4, "icross_s": 303.4, "icross_f": 303.4,
          "f3": 200.0, "i2": 310.9, "i3": 203.2}


def args():
    a = argparse.ArgumentParser()
    a.add_argument("case")
    a.add_argument("--work", required=True)
    a.add_argument("--size", type=float, default=15.0)
    a.add_argument("--skip-solve", action="store_true")
    a.add_argument("--max-angle", type=float, default=0.0, help="max triangle angle, deg (refines curved faces)")
    a.add_argument("--growth", type=float, default=1.5)
    a.add_argument("--mesh-only", action="store_true")
    return a.parse_args()


A = args()
OUT = os.path.join(ROOT, "results_example", "inventor_nastran", A.case)
SHOTS = os.path.join(OUT, "shots")
GEO = json.load(open(os.path.join(OUT, "geometry.json")))
LOG = []


def log(*a):
    s = " ".join(str(x) for x in a)
    print(s, flush=True)
    LOG.append(s)


async def call(s, tool, **kw):
    t0 = time.time()
    res = await s.call_tool(tool, kw)
    txt = res.content[0].text if res.content else "{}"
    try:
        data = json.loads(txt)
    except json.JSONDecodeError:
        data = {"text": txt}
    short = {k: v for k, v in data.items() if k != "faces"} if isinstance(data, dict) else data
    log(f"--- {tool} ({time.time() - t0:.0f} s): {json.dumps(short, default=str)[:400]}")
    if isinstance(data, dict) and data.get("error"):
        raise SystemExit(f"{tool} failed: {data['error']}")
    return data


def pick(faces):
    def r(f):
        return math.hypot(f["centroid_mm"][0], f["centroid_mm"][1])

    planes = [f for f in faces if f["normal"]]
    wet = [f for f in planes if abs(f["centroid_mm"][2] - 45.0) < 0.5 and f["normal"][2] > 0.99]
    dry = [f for f in planes if abs(f["centroid_mm"][2]) < 0.5 and f["normal"][2] < -0.99]
    sel = {
        # Ø1600 face (minus the Ø10 centre disk) must be pi*800^2 within 0.2 % - catches a lost split edge
        "pressure": [f for f in wet if (abs(f["area_mm2"] - math.pi * 800 ** 2) < 0.002 * math.pi * 800 ** 2
                                        and r(f) < 5) or (f["area_mm2"] < 200 and r(f) < 1)],
        "centre": [f for f in wet if f["area_mm2"] < 200 and r(f) < 1],
        "side": [f for f in wet if f["area_mm2"] < 200 and abs(f["centroid_mm"][0] - 830) < 1],
        "washers": [f for f in dry if abs(f["area_mm2"] - math.pi / 4 * (66 ** 2 - 38.1 ** 2)) < 250
                    and abs(r(f) - 930.3) < 5],
    }
    log("wet faces:", json.dumps([(f["geometry_id"], round(f["area_mm2"], 1), [round(c, 1) for c in f["centroid_mm"]])
                                  for f in wet]))
    want = {"pressure": 2, "centre": 1, "side": 1, "washers": 40}
    for k, n in want.items():
        if len(sel[k]) != n:
            raise SystemExit(f"face pick {k}: {len(sel[k])} found, {n} expected: "
                             + json.dumps([(f['geometry_id'], f['area_mm2'], f['centroid_mm']) for f in sel[k]][:6]))
    return sel


async def solve():
    os.makedirs(SHOTS, exist_ok=True)
    params = StdioServerParameters(command=sys.executable, args=[SRV], env=dict(os.environ))
    async with stdio_client(params) as (r, w):
        async with ClientSession(r, w) as s:
            await s.initialize()
            await call(s, "start_inventor")
            await call(s, "close_document", path=os.path.join(A.work, A.case + ".ipt"), save=False)
            await call(s, "open_document", path=GEO["step"], work_dir=A.work)
            await call(s, "enter_nastran")
            await call(s, "add_material", name="S355JR", id=101, E_MPa=210000, nu=0.3, density_kg_m3=7850,
                       yield_MPa=355, tensile_MPa=470)
            await call(s, "add_solid_idealization", name="Solid S355JR", id=101, material_id=101)
            await call(s, "set_mesh", element_size_mm=A.size, parabolic=True, max_growth_rate=A.growth,
                       max_triangle_angle_deg=A.max_angle)
            t0 = time.time()
            await call(s, "generate_mesh")
            t_mesh = time.time() - t0
            await call(s, "screenshot", path=os.path.join(SHOTS, "01_mesh_iso_dry.png"), view="iso",
                       eye_mm=[2200, -2200, -1800], target_mm=[0, 0, -50], up=[0, 0, 1])
            if A.case.startswith("i"):
                await call(s, "screenshot", path=os.path.join(SHOTS, "01_mesh_beam_end.png"), view="iso",
                           eye_mm=[1500, -420, -420], target_mm=[885, 0, -150], up=[0, 0, 1], zoom=6, fit=False)
            if A.mesh_only:
                log("mesh only", round(t_mesh), "s")
                return None
            faces = (await call(s, "list_faces"))["faces"]
            sel = pick(faces)
            comp = faces[0]["component"]
            ids = {k: [f["geometry_id"] for f in v] for k, v in sel.items()}
            edges = (await call(s, "list_edges", radius_mm=855.5, radius_tol_mm=0.5))["edges"]
            gl = [e for e in edges if abs(e["centre_mm"][2] - 45.0) < 0.5]
            if len(gl) != 1:
                raise SystemExit(f"gasket line edge: {len(gl)} found: {json.dumps(edges)[:500]}")
            ids["gasket_line"] = [gl[0]["geometry_id"]]
            aw = 40 * math.pi / 4 * (66 ** 2 - 38.1 ** 2)  # nominal
            pb = W / aw  # reported only: the bolt load is applied as a total force (exact W on any mesh)
            await call(s, "add_constraint", face_ids=ids["gasket_line"], tx=False, ty=False, tz=True,
                       name="Gasket line G1711 uz=0", id=1, component=comp, geometry_type=1)
            await call(s, "add_constraint", face_ids=ids["centre"], tx=True, ty=True, tz=False,
                       name="Centre ux uy", id=2, component=comp)
            await call(s, "add_constraint", face_ids=ids["side"], tx=False, ty=True, tz=False,
                       name="Rotation stop uy", id=3, component=comp)
            await call(s, "add_pressure", face_ids=ids["pressure"], pressure_MPa=P, name="Test pressure 0.689 MPa",
                       id=1, component=comp)
            # Inventor Nastran applies a Force to EACH selected entity (verified: 40 faces -> 40 x F in the deck)
            await call(s, "add_force", face_ids=ids["washers"], fz_N=W / len(ids["washers"]),
                       name=f"Bolt load W {W / 1000:.1f} kN", id=2, component=comp)
            await call(s, "screenshot", path=os.path.join(SHOTS, "02_setup_wet.png"), view="iso",
                       eye_mm=[2200, -2200, 2200], target_mm=[0, 0, 0], up=[0, 0, 1])
            await call(s, "screenshot", path=os.path.join(SHOTS, "02_setup_dry.png"), view="iso",
                       eye_mm=[2200, -2200, -2200], target_mm=[0, 0, -50], up=[0, 0, 1])
            t0 = time.time()
            st = await call(s, "run_analysis", wait=True, timeout_s=7200)
            t_solve = time.time() - t0
            await call(s, "show_contour", id=1)
            v = [
                ("03_vm_dry_iso.png", dict(eye_mm=[2200, -2200, -2200], target_mm=[0, 0, -50], up=[0, 0, 1])),
                ("04_vm_dry_face.png", dict(eye_mm=[0, 0, -4000], target_mm=[0, 0, 0], up=[0, 1, 0])),
                ("05_vm_wet_face.png", dict(eye_mm=[0, 0, 4000], target_mm=[0, 0, 45], up=[0, 1, 0])),
                ("06_vm_hole_zoom.png", dict(eye_mm=[1500, -600, -900], target_mm=[900, 70, 20], up=[0, 0, 1],
                                             zoom=4, fit=False)),
                ("07_vm_side.png", dict(eye_mm=[0, -4000, -100], target_mm=[0, 0, -50], up=[0, 0, 1])),
            ]
            h = HEIGHT[A.case]
            zooms = {
                "grid": [("08_zoom_bar_end.png", [940, 287.5, -100], [1700, -400, -900]),
                         ("09_zoom_crossing.png", [287.5, 287.5, -150], [900, -300, -900])],
                "cross": [("08_zoom_bar_end.png", [940, 0, -120], [1700, -700, -900]),
                          ("09_zoom_crossing.png", [0, 0, -150], [600, -600, -900])],
                "f3": [("08_zoom_bar_end.png", [940, 0, -100], [1700, -700, -900]),
                       ("09_zoom_mid.png", [0, 0, -100], [600, -900, -900])],
                "i2": [("08_zoom_beam_end.png", [807, 287.5, -155], [1700, -400, -900]),
                       ("09_zoom_mid.png", [0, 287.5, -155], [600, -700, -900])],
                "ibeam": [("08_zoom_beam_end.png", [885, 0, -150], [1700, -700, -800]),
                          ("09_zoom_beam_mid.png", [0, 0, -150], [600, -900, -900])],
                "icross": [("08_zoom_beam_end.png", [885, 0, -150], [1700, -700, -800]),
                           ("09_zoom_crossing.png", [0, 0, -150], [700, -700, -900])],
            }.get(A.case.removesuffix("_r").removesuffix("_s").removesuffix("_f"), [])
            for name, tgt, eye in zooms:
                v.append((name, dict(eye_mm=eye, target_mm=tgt, up=[0, 0, 1], zoom=3.5 if h else 1, fit=False)))
            for name, kw in v:
                await call(s, "screenshot", path=os.path.join(SHOTS, name), view="iso", **kw)
            files = await call(s, "result_files")
            await call(s, "save_document")
    nas = [f["path"] for f in files["files"] if f["path"].lower().endswith(".nas")][0]
    setup = {"case": A.case, "size_mm": A.size, "faces": ids, "washer_area_mm2": aw, "bolt_pressure_MPa": pb,
             "W_N": W, "mesh_s": round(t_mesh), "solve_s": round(t_solve), "nas": nas, "state": st.get("state")}
    json.dump(setup, open(os.path.join(OUT, "setup.json"), "w"), indent=1)
    return setup


def numbers(nas):
    wd = os.path.join(os.path.dirname(nas), "print_all")
    os.makedirs(wd, exist_ok=True)
    pn = os.path.join(wd, "print_" + os.path.basename(nas))
    units, _, _ = R.make_print_deck(nas, pn, None, 0.0)
    r = R.run(pn, 7200)
    if not r.get("out") or not r.get("normal"):
        raise SystemExit("print run failed: " + json.dumps(r)[:500])
    disp, vm_max, vm_avg, cmax = R.parse_out(r["out"], units)
    _, grids, tets = R.read_deck(nas)
    L, _ = R.UNITS.get(units, (1.0, 1.0))
    xyz = {g: tuple(c * L for c in p) for g, p in grids.items()}

    def near(p):
        return min(xyz, key=lambda g: (xyz[g][0] - p[0]) ** 2 + (xyz[g][1] - p[1]) ** 2 + (xyz[g][2] - p[2]) ** 2)

    def avg_within(p, rad):
        ns = [g for g in vm_avg if math.dist(xyz[g], p) <= rad]
        return max(vm_avg[g] for g in ns) if ns else None

    holes = GEO["holes_xy"]
    angs = sorted(math.degrees(math.atan2(y, x)) % 360 for x, y in holes)
    a0 = min(angs, key=lambda a: min(a, 360 - a))  # hole nearest the 0 deg line (beam/bar line for ibeam/cross)
    rr = 908.2
    # the Ø10 in-plane restraint disks (wet face, centre and (830,0)) stop the local surface strain -> local artefact;
    # read the wet-face centre 25 mm off the disk and exclude both disks from the maxima
    pts = {"centre_dry": (0, 0, 0), "centre_wet": (25, 0, 45)}
    for tag, a in (("hole_at_0deg", a0), ("hole_at_45deg", min(angs, key=lambda q: abs(q - 45))),
                   ("hole_at_90deg", min(angs, key=lambda q: abs(q - 90)))):
        c, s_ = math.cos(math.radians(a)), math.sin(math.radians(a))
        pts[tag + "_dry"] = (rr * c, rr * s_, 0)
        pts[tag + "_wet"] = (rr * c, rr * s_, 45)
    gap = a0 + 4.5
    pts["between_holes_dry"] = (rr * math.cos(math.radians(gap + 9)), rr * math.sin(math.radians(gap + 9)), 0)
    h = HEIGHT[A.case]
    if h:
        if A.case in ("grid", "i2"):
            a = 930.275 * math.sin(math.radians(18))
            pts["stiff_bottom_mid"] = (0, a, -h)
            pts["stiff_bottom_crossing"] = (a, a, -h) if A.case == "grid" else (450, a, -h)
        else:
            pts["stiff_bottom_centre"] = (0, 0, -h)
            pts["stiff_bottom_mid"] = (450, 0, -h)
    out = {"case": A.case, "nodes": len(grids), "elements": len(tets), "points": {}}
    for k, p in pts.items():
        g = near(p)
        out["points"][k] = {"xyz": [round(c, 1) for c in xyz[g]], "uz_mm": round(disp[g][2], 3),
                            "vm_nodal_avg": round(vm_avg.get(g, float("nan")), 1),
                            "vm_avg_max_r10": round(avg_within(p, 10.0) or float("nan"), 1)}
    def artefact(g):
        x, y, z = xyz[g]
        return z > 30 and (math.hypot(x, y) < 18 or math.hypot(x - 830, y) < 18)

    plate = [g for g in vm_avg if -0.01 <= xyz[g][2] <= 45.01 and not artefact(g)]
    stiff = [g for g in vm_avg if xyz[g][2] < -0.01]
    import numpy as np
    keep = [g for g in vm_avg if not artefact(g)]
    np.savez_compressed(os.path.join(OUT, "nodes_vm.npz"), xyz=np.array([xyz[g] for g in keep]),
                        vm=np.array([vm_avg[g] for g in keep]), uz=np.array([disp[g][2] for g in keep]))
    gp = max(plate, key=vm_avg.get)
    out["plate_max_vm_nodal_avg"] = {"value": round(vm_avg[gp], 1), "xyz": [round(c, 1) for c in xyz[gp]]}
    gpc = max(plate, key=vm_max.get)
    out["plate_max_vm_corner"] = {"value": round(vm_max[gpc], 1), "xyz": [round(c, 1) for c in xyz[gpc]]}
    if stiff:
        gs = max(stiff, key=vm_avg.get)
        out["stiffener_max_vm_nodal_avg"] = {"value": round(vm_avg[gs], 1), "xyz": [round(c, 1) for c in xyz[gs]]}
    gu = max(disp, key=lambda g: abs(disp[g][2]))
    out["max_abs_uz"] = {"value": round(disp[gu][2], 3), "xyz": [round(c, 1) for c in xyz[gu]]}
    # plate stress percentiles away from the singular spots: share of plate nodes above the limit
    lim = 301.5
    out["plate_nodes_above_limit_pct"] = round(100.0 * sum(vm_avg[g] > lim for g in plate) / len(plate), 3)
    if stiff:
        out["stiff_nodes_above_limit_pct"] = round(100.0 * sum(vm_avg[g] > lim for g in stiff) / len(stiff), 3)
    json.dump(out, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    log(json.dumps(out, indent=1))
    return out


def c360_watch():
    """Inventor's start-up 'Configurator 360' error blocks COM (also during STEP import): keep OK-ing it."""
    import threading
    import dialogs

    def loop():
        while True:
            try:
                for d in dialogs.list_dialogs():
                    if d.get("title") == "Configurator 360":
                        dialogs.press(d, "OK")
            except Exception:  # noqa: BLE001
                pass
            time.sleep(5)
    threading.Thread(target=loop, daemon=True).start()


if __name__ == "__main__":
    os.makedirs(A.work, exist_ok=True)
    c360_watch()
    if A.skip_solve:
        setup = json.load(open(os.path.join(OUT, "setup.json")))
    else:
        setup = asyncio.run(solve())
        if A.mesh_only:
            sys.exit(0)
    res = numbers(setup["nas"])
    import subprocess
    eq = subprocess.run([sys.executable, os.path.join(ROOT, "inn_check_loads.py"), setup["nas"]], capture_output=True,
                        text=True).stdout
    line = [ln for ln in eq.splitlines() if ln.startswith("SPC force sum")]
    res["reaction_check"] = line[0] if line else eq[-500:]
    log("REACTIONS:", res["reaction_check"])
    json.dump(res, open(os.path.join(OUT, "results.json"), "w"), indent=1)
    open(os.path.join(OUT, "run.log"), "a", encoding="utf-8").write("\n".join(LOG) + "\n")
