"""EPANET against Darcy-Weisbach (fluids, Colebrook): one pipe, two parallel pipes, pump with system curve. Test values only."""
import math, os, subprocess, sys
import fluids
EXE = os.environ.get("EPANET_EXE", r"C:\CFD_tools\epanet\64bit\runepanet.exe")
W = sys.argv[1]; os.makedirs(W, exist_ok=True)
NU, G = 1.0e-6, 9.80665
def q_pipe(H, D, L, e, K=0.0):
    f = 0.02
    for _ in range(60):
        v = math.sqrt(2 * G * H / (f * L / D + K)); f = fluids.friction_factor(Re=v * D / NU, eD=e / D, Method="Colebrook")
    return v * math.pi / 4 * D * D * 1000
def run(name, body):
    p = os.path.join(W, name)
    open(p + ".inp", "w").write("[TITLE]\n" + name + "\n" + body + f"\n[OPTIONS]\nUNITS LPS\nHEADLOSS D-W\nVISCOSITY {NU / 1.022e-6:.6f}\nACCURACY 1e-8\nTRIALS 200\n[REPORT]\nLINKS ALL\nNODES ALL\nSTATUS NO\n[TIMES]\nDURATION 0\n[END]\n")
    r = subprocess.run([EXE, p + ".inp", p + ".rpt"], capture_output=True, text=True)
    txt = open(p + ".rpt", errors="replace").read()
    if "Error" in txt: print(txt[:1500])
    flow = {}; on = False
    for l in txt.splitlines():
        if "Link Results" in l: on = True
        if "Node Results" in l: on = False
        s = l.split()
        if on and len(s) >= 4 and s[0][0] in "PU":
            try: flow[s[0]] = float(s[1])
            except ValueError: pass
    return flow
ok = True
def rep(n, a, b, tol):
    global ok; d = 100 * (a / b - 1); g = abs(d) < tol; ok &= g
    print(f"{'PASS' if g else 'FAIL'}  {n}: EPANET {a:.3f} L/s, hand {b:.3f} L/s, {d:+.2f} %")
res = "[RESERVOIRS]\nA {a}\nB 0\n[JUNCTIONS]\nJ 0 0\n"
f = run("one", res.format(a=20) + "[PIPES]\nP1 A J 1000 300 0.1 0\nP2 J B 1 2000 0.1 0\n")
rep("one pipe", f["P1"], q_pipe(20, .3, 1000, 1e-4), 1.5)
f = run("parallel", res.format(a=10) + "[PIPES]\nP1 A J 500 200 0.05 0\nP2 A J 800 300 0.2 0\nP3 J B 1 3000 0.1 0\n")
rep("parallel 1", f["P1"], q_pipe(10, .2, 500, 5e-5), 1.5); rep("parallel 2", f["P2"], q_pipe(10, .3, 800, 2e-4), 1.5)
# pump: three-point curve H = H0 - r Q^2 with H0 = 4/3 of the design head; lifts 15 m through a pipe
f = run("pump", "[RESERVOIRS]\nA 0\nB 15\n[JUNCTIONS]\nJ 0 0\n[PUMPS]\nU1 A J HEAD C\n[CURVES]\nC 60 30\n[PIPES]\nP1 J B 600 250 0.1 0\n")
lo, hi = 1.0, 119.0
for _ in range(80):
    q = (lo + hi) / 2; v = q / 1000 / (math.pi / 4 * .25 ** 2); ff = fluids.friction_factor(Re=v * .25 / NU, eD=4e-4, Method="Colebrook")
    if 40 - 10 * (q / 60) ** 2 > 15 + ff * 600 / .25 * v * v / 2 / G: lo = q
    else: hi = q
rep("pump duty point", f["P1"], q, 1.5)
print("ALL PASS" if ok else "SOME FAILED")
sys.exit(0 if ok else 1)