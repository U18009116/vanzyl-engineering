"""SU2 against theory: (a) laminar channel, Poiseuille; (b) turbulent smooth pipe, friction factor. Test values only.   py test_su2.py WORK [lam|turb] [scale]"""
import math, os, subprocess, sys, time
import numpy as np
EXE = os.environ.get("SU2_EXE", r"C:\CFD_tools\su2\bin\SU2_CFD.exe")
def mesh(path, xs, ys, names):
    nx, ny = len(xs), len(ys); I = lambda i, j: j * nx + i
    with open(path, "w") as f:
        f.write(f"NDIME= 2\nNELEM= {(nx - 1) * (ny - 1)}\n")
        for j in range(ny - 1):
            for i in range(nx - 1): f.write(f"9 {I(i, j)} {I(i + 1, j)} {I(i + 1, j + 1)} {I(i, j + 1)}\n")
        f.write(f"NPOIN= {nx * ny}\n")
        for j in range(ny):
            for i in range(nx): f.write(f"{xs[i]:.12g} {ys[j]:.12g}\n")
        M = {"inlet": [(I(0, j), I(0, j + 1)) for j in range(ny - 1)], "outlet": [(I(nx - 1, j), I(nx - 1, j + 1)) for j in range(ny - 1)],
             names[0]: [(I(i, 0), I(i + 1, 0)) for i in range(nx - 1)], names[1]: [(I(i, ny - 1), I(i + 1, ny - 1)) for i in range(nx - 1)]}
        f.write(f"NMARK= {len(M)}\n")
        for k, v in M.items(): f.write(f"MARKER_TAG= {k}\nMARKER_ELEMS= {len(v)}\n" + "".join(f"3 {a} {b}\n" for a, b in v))
def run(W, name, extra, rho, mu, U, iters, stop):
    cfg = f"""SOLVER= {extra['solver']}
KIND_TURB_MODEL= {extra['turb']}
MATH_PROBLEM= DIRECT
AXISYMMETRIC= {extra['axi']}
INC_DENSITY_MODEL= CONSTANT
INC_ENERGY_EQUATION= NO
INC_DENSITY_INIT= {rho}
INC_VELOCITY_INIT= ( {U}, 0.0, 0.0 )
INC_NONDIM= DIMENSIONAL
VISCOSITY_MODEL= CONSTANT_VISCOSITY
MU_CONSTANT= {mu}
FREESTREAM_TURBULENCEINTENSITY= 0.05
FREESTREAM_TURB2LAMVISCRATIO= 10.0
MARKER_HEATFLUX= ( wall, 0.0 )
MARKER_SYM= ( sym )
INC_INLET_TYPE= VELOCITY_INLET
MARKER_INLET= ( inlet, 288.15, {U}, 1.0, 0.0, 0.0 )
INC_OUTLET_TYPE= PRESSURE_OUTLET
MARKER_OUTLET= ( outlet, 0.0 )
NUM_METHOD_GRAD= WEIGHTED_LEAST_SQUARES
CONV_NUM_METHOD_FLOW= FDS
MUSCL_FLOW= YES
SLOPE_LIMITER_FLOW= NONE
CONV_NUM_METHOD_TURB= SCALAR_UPWIND
MUSCL_TURB= NO
TIME_DISCRE_FLOW= EULER_IMPLICIT
TIME_DISCRE_TURB= EULER_IMPLICIT
CFL_NUMBER= {extra['cfl']}
LINEAR_SOLVER= FGMRES
LINEAR_SOLVER_PREC= ILU
LINEAR_SOLVER_ERROR= 1E-4
LINEAR_SOLVER_ITER= 10
ITER= {iters}
CONV_FIELD= RMS_PRESSURE
CONV_RESIDUAL_MINVAL= {stop}
CONV_STARTITER= 10
MESH_FILENAME= {name}.su2
MESH_FORMAT= SU2
OUTPUT_FILES= ( RESTART_ASCII )
RESTART_FILENAME= {name}_out
CONV_FILENAME= {name}_hist
OUTPUT_WRT_FREQ= 100000
SCREEN_WRT_FREQ_INNER= 200
SCREEN_OUTPUT= ( INNER_ITER, RMS_PRESSURE, RMS_VELOCITY-X )
"""
    open(os.path.join(W, name + ".cfg"), "w").write(cfg)
    t = time.time()
    with open(os.path.join(W, name + ".log"), "w") as lg: rc = subprocess.run([EXE, "-t", "8", name + ".cfg"], cwd=W, stdout=lg, stderr=subprocess.STDOUT).returncode
    d = os.path.join(W, name + "_out.csv")
    if rc or not os.path.exists(d):
        print("SU2 failed", rc); print(open(os.path.join(W, name + ".log")).read()[-1500:]); sys.exit(1)
    h = [c.strip().strip('"') for c in open(d).readline().split(",")]
    a = np.genfromtxt(d, delimiter=",", skip_header=1)
    log = [l for l in open(os.path.join(W, name + ".log")) if l.strip().startswith("|") and l.count("|") >= 4]
    return h, a, time.time() - t, (log[-1].strip() if log else "")
def lam(W, sc):
    H, U, rho, mu, L = 0.02, 0.01, 1000.0, 1e-3, 1.6
    xs = np.linspace(0, L, int(100 * sc) + 1); ys = np.linspace(0, H / 2, int(24 * sc) + 1)
    mesh(os.path.join(W, "lam.su2"), xs, ys, ("sym", "wall"))
    h, a, t, last = run(W, "lam", dict(solver="INC_NAVIER_STOKES", turb="NONE", axi="NO", cfl=60), rho, mu, U, 6000, -13)
    x, y, p, ux = a[:, h.index("x")], a[:, h.index("y")], a[:, h.index("Pressure")], a[:, h.index("Velocity_x")]
    s = (y < 1e-9) & (x > 0.9) & (x < 1.5); g = -np.polyfit(x[s], p[s], 1)[0]
    m = [(np.trapezoid(ux[abs(x - xx) < 1e-9][np.argsort(y[abs(x - xx) < 1e-9])], np.sort(y[abs(x - xx) < 1e-9])) * rho) for xx in (xs[0], xs[-1])]
    uc = ux[(y < 1e-9) & (abs(x - xs[int(len(xs) * .8)]) < 1e-9)][0]; Ua = m[1] / rho / (H / 2)  # real mean velocity (the corner node at the wall has none)
    print(f"laminar x{sc}: dp/dx {g:.4f} Pa/m, theory {12 * mu * Ua / H ** 2:.4f} ({100 * (g / (12 * mu * Ua / H ** 2) - 1):+.2f} %); centre velocity {uc / Ua:.4f} of the mean, theory 1.5; mean velocity {Ua / U:.4f} of intended; flow in {m[0]:.5f} out {m[1]:.5f} kg/s per m ({100 * (m[1] / m[0] - 1):+.3f} %); {t:.0f} s  {last}")
def turb(W, sc):
    import fluids
    D, U, rho, mu, L = 0.1, 1.0, 1000.0, 1e-3, 8.0
    Re = rho * U * D / mu; f = fluids.friction_factor(Re=Re, eD=0.0); ust = U * math.sqrt(f / 8); y1 = float(os.environ.get("YP", 0.8 / sc)) * mu / rho / ust   # first node y+ (YP sets it apart from the count)
    n = int(64 * sc); lo, hi = 1.0001, 1.6
    for _ in range(100):
        r = (lo + hi) / 2
        if y1 * (r ** n - 1) / (r - 1) < D / 2: lo = r
        else: hi = r
    w = y1 * (r ** np.arange(n + 1) - 1) / (r - 1); ys = np.sort(D / 2 - w * (D / 2 / w[-1])); ys[0] = 0
    xs = np.linspace(0, L, int(200 * sc) + 1)
    mesh(os.path.join(W, "turb.su2"), xs, ys, ("sym", "wall"))
    h, a, t, last = run(W, "turb", dict(solver="INC_RANS", turb="SST", axi="YES", cfl=25), rho, mu, U, 12000, -11)
    x, y, p, ux = a[:, h.index("x")], a[:, h.index("y")], a[:, h.index("Pressure")], a[:, h.index("Velocity_x")]
    s = (y < 1e-9) & (x > 5.0) & (x < 7.6); g = -np.polyfit(x[s], p[s], 1)[0]; th = f * rho * U * U / 2 / D
    q = []
    for xx in (xs[0], xs[-1]):
        k = abs(x - xx) < 1e-9; o = np.argsort(y[k]); q.append(2 * math.pi * np.trapezoid(ux[k][o] * y[k][o], y[k][o]) * rho)
    Ua = q[1] / rho / (math.pi / 4 * D * D); f = fluids.friction_factor(Re=rho * Ua * D / mu, eD=0.0); th = f * rho * Ua * Ua / 2 / D
    print(f"turbulent pipe x{sc}: Re {rho * Ua * D / mu:.0f}, growth {r:.3f}, dp/dx {g:.2f} Pa/m, theory {th:.2f} ({100 * (g / th - 1):+.2f} %; f CFD {g * 2 * D / rho / Ua / Ua:.5f}, theory {f:.5f}); mean velocity {Ua / U:.4f} of intended; flow in {q[0]:.4f} out {q[1]:.4f} kg/s ({100 * (q[1] / q[0] - 1):+.3f} %); {t:.0f} s  {last}")
W = os.path.abspath(sys.argv[1]); os.makedirs(W, exist_ok=True)
{"lam": lam, "turb": turb}[sys.argv[2]](W, float(sys.argv[3]) if len(sys.argv) > 3 else 1.0)