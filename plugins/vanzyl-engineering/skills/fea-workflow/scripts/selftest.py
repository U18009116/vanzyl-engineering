"""Does the toolchain work on this PC? Textbook problems with known answers (not job values).

    py selftest.py [--work DIR]
1 cantilever: gmsh + CalculiX against beam theory and force balance   2 springs   3 yielding   4 section tables
(Inventor Nastran is checked by the MCP server, the Word report by engineering-common/scripts/selftest.py)
"""
import argparse
import os
import sys
import tempfile

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, os.path.join(HERE, "lib"))
ok = True


def report(name, good, text):
    global ok
    ok &= bool(good)
    print(f"{'PASS' if good else 'FAIL'}  {name}: {text}", flush=True)


def main(work):
    import gmsh
    import numpy as np
    import fea_lib as F
    print("CalculiX:", F.find_ccx())
    E, p, L, b, h = 200000.0, 0.1, 200.0, 50.0, 10.0
    F.start()
    gmsh.model.occ.addBox(0, 0, 0, L, b, h)
    gmsh.model.occ.synchronize()
    F.mesh(5.0)
    m = F.Model(E=E, nu=0.3)
    end, top = F.faces_where(lambda f: f.box[3] < 0.01), F.faces_where(lambda f: f.box[2] > h - 0.01)
    m.fix(end, (1, 2, 3))
    m.pressure(top, p)
    r = m.solve(work, "cantilever")
    hand_u, hand_s = p * b * L ** 4 / (8 * E * b * h ** 3 / 12), 6 * (p * b * (L / 2) ** 2 / 2) / (b * h ** 2)
    u, s = -r.u[m.nearest((L, b / 2, h / 2)), 2], r.vm[m.nearest((L / 2, b / 2, h))]
    report("cantilever deflection", abs(u / hand_u - 1) < 0.04, f"{u:.3f} mm, hand {hand_u:.3f}")
    report("cantilever stress at mid-length", abs(s / hand_s - 1) < 0.04, f"{s:.1f} MPa, hand {hand_s:.1f}")
    report("force balance", r.balance_pct < 0.5, f"{r.balance_pct:.4f} % (applied {np.round(r.applied, 1)})")
    report("loaded area", abs(m.area(top) / (L * b) - 1) < 1e-3, f"{m.area(top):.0f} mm2 of {L * b:.0f}")
    m2 = F.Model(E=E, nu=0.3)
    bot = F.faces_where(lambda f: f.box[5] < 0.01)
    m2.springs(bot, 5.0, 3)
    m2.pressure(top, p)
    m2.fix_nodes([m2.nearest((0, 0, 0))], (1, 2))
    m2.fix_nodes([m2.nearest((L, 0, 0))], (2,))
    r2 = m2.solve(work, "springs")
    du = -np.nanmean(r2.u[m2.nodes(bot), 2])
    report("spring foundation", abs(du / (p / 5.0) - 1) < 0.03 and r2.balance_pct < 0.5, f"{du:.4f} mm, hand {p / 5.0:.4f}, balance {r2.balance_pct:.3f} %")
    again = [m2.solve(work, "springs") for _ in range(5)]
    worst = max(float(np.nanmax(np.abs(q.u - r2.u))) for q in again)
    report("same answer every time (5 reruns)", worst < 1e-6, f"largest difference {worst:.2e} mm")
    m3 = F.Model(E=E, nu=0.3)
    m3.fix(end, (1, 2, 3))
    m3.pressure(top, p)
    r3 = m3.solve(work, "yield", yield_MPa=hand_s * 3.2)  # root moment 1.25 x first yield, below the plastic limit 1.5
    report("yielding run", 0 < r3.peeq.max() < 0.03 and np.nanmax(r3.vm) < np.nanmax(r.vm) * 1.02, f"plastic strain {100 * r3.peeq.max():.3f} % at the root")
    gmsh.finalize()
    import sections
    bad = sections.check_all()
    report("section tables", not bad, f"{len(sections.TABLE)} profiles, {len(bad)} differ over 1.5 % {bad[:3]}")
    families = {s["family"]: n for n, s in sections.TABLE.items()}
    F.start()
    worst = 0.0
    for n in families.values():
        gmsh.model.add("sec")
        v = sections.beam(gmsh.model.occ, n, 50)
        gmsh.model.occ.synchronize()
        worst = max(worst, abs(sum(gmsh.model.occ.getMass(3, t) for _, t in v) / (10000 * sections.properties(sections.TABLE[n])["A"]) - 1))
        gmsh.model.remove()
    gmsh.finalize()
    report("section solids", worst < 1e-3, f"{len(families)} families drawn, worst volume error {100 * worst:.3f} %")
    print("ALL PASS" if ok else "SOME TESTS FAILED")
    return 0 if ok else 1


if __name__ == "__main__":
    a = argparse.ArgumentParser()
    a.add_argument("--work", default=os.path.join(tempfile.gettempdir(), "fea_selftest"))
    w = a.parse_args().work
    os.makedirs(w, exist_ok=True)
    sys.exit(main(w))
