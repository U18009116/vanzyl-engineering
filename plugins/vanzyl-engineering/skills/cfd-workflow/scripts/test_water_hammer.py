"""Water hammer tool against theory. Test values only.    py test_water_hammer.py"""
import math
import os
import sys

import numpy as np

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "lib"))
from water_hammer import G, allievi, joukowsky, run, run_system, surge_tank_rigid, transmitted  # noqa: E402

ok = True


def rep(name, a, b, tol, unit="m"):
    global ok
    g = abs(a - b) <= tol * max(abs(b), 1e-9)
    ok &= g
    print(f"{'PASS' if g else 'FAIL'}  {name}: {a:.4f} {unit}, expected {b:.4f} {unit}")


L, D, a, H0 = 1000.0, 0.5, 1000.0, 150.0
A = math.pi / 4 * D * D
V = 1.0
r = run(L, D, a, H0, V * A, lambda t: 0.0)
rep("sudden closing, head rise", r["H_valve"][1] - H0, joukowsky(a, V), 1e-9)
rep("lowest head (no friction)", r["H_valve"].min(), H0 - joukowsky(a, V), 1e-9)
t, h = r["t"], r["H_valve"]
rep("period, head is high again", t[np.where((h[1:] > H0) & (h[:-1] <= H0))[0][1] + 1] - t[1], 4 * L / a, 0.01, "s")
r = run(L, D, a, H0, V * A, lambda t: 1.0, f=0.02)
rep("valve not moved: steady head kept", r["H_valve"][-1], H0 - 0.02 * L / D * V * V / 2 / G, 1e-9)
for name, Tc, v, h0 in (("slow closing A", 6.0, 1.0, 150.0), ("slow closing B, low head", 10.0, 1.5, 60.0)):
    cl = lambda t, Tc=Tc: max(0.0, 1 - t / Tc)  # noqa: E731
    r = run(L, D, a, h0, v * A, cl, n=100, t_end=14.0)
    an = allievi(a, L, v, h0, cl, 6)
    k = [int(round(i * 2 * L / a / r["dt"])) for i in range(7)]
    worst = max(abs(r["H_valve"][j] - x) for j, x in zip(k, an))
    g = worst < 1e-6 * h0
    ok &= g
    print(f"{'PASS' if g else 'FAIL'}  {name}: largest difference from Allievi {worst:.2e} m; highest head {max(r['H_valve']):.2f} m")
r = run(L, D, a, 30.0, V * A, lambda t: 0.0)
g = r["cavitation"] is not None
ok &= g
print(f"{'PASS' if g else 'FAIL'}  head below vapour pressure is flagged (at {r['cavitation']} s)")
# --- pipes in series: the jump that passes the joint (frictionless, sudden closing)
p1, p2 = dict(L=600.0, D=0.6, a=1100.0), dict(L=400.0, D=0.4, a=900.0)
Q0 = 0.2
r = run_system([p1, p2], 100.0, Q0, lambda t: 0.0, t_end=1.0, n=40)
Z1, Z2 = r["impedance"]
k = int(round(p2["L"] / p2["a"] / r["dt"])) + 2
rep("series: head at the joint after the wave arrives", r["H_joint"][0][k] - 100.0, transmitted(Z2, Z1) * Z2 * Q0, 1e-6)
rep("series: valve jump", r["H_valve"][1] - 100.0, Z2 * Q0, 1e-6)
r = run_system([dict(p1, f=0.018), dict(p2, f=0.022)], 100.0, Q0, lambda t: 1.0, t_end=5.0)
hl = sum(p["f"] * p["L"] / p["D"] * (Q0 / (math.pi / 4 * p["D"] ** 2)) ** 2 / 2 / G for p in (dict(p1, f=0.018), dict(p2, f=0.022)))
rep("series: valve not moved, steady head kept", r["H_valve"][-1], 100.0 - hl, 1e-9)
# --- surge tank at the joint: mass oscillation of the long pipe (rigid column theory; elastic model, so about 1 %)
pl, ps = dict(L=3000.0, D=1.0, a=1000.0), dict(L=100.0, D=1.0, a=1000.0)
As, Q0 = 20.0, 1.0
r = run_system([pl, ps], 50.0, Q0, lambda t: 0.0, tanks={0: As}, t_end=1300.0, n=20)
zmax, T = surge_tank_rigid(pl["L"], math.pi / 4, As, Q0)
hj = r["H_joint"][0] - 50.0
rep("surge tank: largest rise", hj.max(), zmax, 0.015)
up = []
for i in np.where((hj[1:] >= 0) & (hj[:-1] < 0))[0]:   # upward zero crossings, small pressure-wave wiggles skipped
    if not up or r["t"][i] - r["t"][up[-1]] > 50.0:
        up.append(i)
rep("surge tank: period of the oscillation", r["t"][up[1]] - r["t"][up[0]], T, 0.015, "s")
# Between tank and valve, WITHOUT friction, the peak grows slowly while the energy stays constant (wave gets peakier; see tools.md).
# With friction it must die out:
r = run_system([dict(pl, f=0.015), dict(ps, f=0.015)], 50.0, Q0, lambda t: 0.0, tanks={0: As}, t_end=300.0, n=10)
d, t = r["H_valve"] - r["H_joint"][0], r["t"]
g = d[t < 20].max() <= joukowsky(ps["a"], Q0 / (math.pi / 4)) * 1.001 and d[t > 280].max() < 0.7 * d[t < 20].max()
ok &= g
print(f"{'PASS' if g else 'FAIL'}  surge tank, with friction: wave between tank and valve {d[t < 20].max():.1f} m at first, {d[t > 280].max():.1f} m after 280 s")
print("ALL PASS" if ok else "SOME TESTS FAILED")
sys.exit(0 if ok else 1)
