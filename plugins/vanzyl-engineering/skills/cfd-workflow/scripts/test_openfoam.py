"""OpenFOAM 12 (blueCFD) against theory: laminar channel (Poiseuille), turbulent smooth pipe (friction factor). Test values only.
    py test_openfoam.py WORK lam|turb [scale] [cores]"""
import math, os, re, shutil, subprocess, sys, time
import numpy as np
SETV = os.path.join(os.environ.get("BLUECFD", r"C:\blueCFD-Core\2024"), "setvars_OF12.bat")
HEAD = "FoamFile {{ version 2.0; format ascii; class {c}; object {o}; }}\n"
def w(case, rel, text, cls="dictionary"):
    p = os.path.join(case, rel); os.makedirs(os.path.dirname(p), exist_ok=True)
    open(p, "w", newline="\n").write(HEAD.format(c=cls, o=os.path.basename(rel)) + text)
def foam(case, cmd, log):
    b = os.path.join(case, "_run.bat")
    open(b, "w").write(f'@echo off\ncall "{SETV}" >nul 2>&1\nset PATH=%FOAM_LIBBIN%\\MS-MPI-10.1.2;%PATH%\ncd /d "{case}"\n{cmd} > "{log}" 2>&1\n')
    rc = subprocess.run(["cmd", "/c", b]).returncode
    txt = open(os.path.join(case, log), errors="replace").read()
    if rc or "FOAM FATAL" in txt: print(cmd, "failed", rc, txt[-1800:]); sys.exit(1)
    return txt
def field(case, t, name):
    s = open(os.path.join(case, t, name)).read(); m = re.search(r"internalField\s+nonuniform List<(\w+)>\s*(\d+)\s*\(", s)
    body = s[m.end():s.index("boundaryField")]; body = body[:body.rindex(")")]
    v = np.array(re.sub(r"[()]", " ", body).split(), float); return v.reshape(int(m[2]), -1)
def case(W, name, mesh, U, nu, turb, sc, cores):
    C = os.path.join(W, name); shutil.rmtree(C, ignore_errors=True); os.makedirs(C)
    w(C, "system/blockMeshDict", mesh)
    w(C, "system/controlDict", f"application foamRun; solver incompressibleFluid; startFrom startTime; startTime 0; stopAt endTime; endTime {os.environ.get("ITER", "8000")}; deltaT 1; writeControl timeStep; writeInterval {os.environ.get("ITER", "8000")}; purgeWrite 1; writeFormat ascii; writePrecision 10; timeFormat general; runTimeModifiable false;\n")
    w(C, "system/fvSchemes", "ddtSchemes { default steadyState; } gradSchemes { default Gauss linear; } divSchemes { default none; div(phi,U) bounded Gauss linearUpwind grad(U); div(phi,k) bounded Gauss limitedLinear 1; div(phi,omega) bounded Gauss limitedLinear 1; div((nuEff*dev2(T(grad(U))))) Gauss linear; } laplacianSchemes { default Gauss linear corrected; } interpolationSchemes { default linear; } snGradSchemes { default corrected; } wallDist { method meshWave; }\n")
    w(C, "system/fvSolution", 'solvers { p { solver GAMG; tolerance 1e-10; relTol 0.02; smoother DICGaussSeidel; maxIter 60; } "(U|k|omega)" { solver smoothSolver; smoother symGaussSeidel; tolerance 1e-12; relTol 0.05; } } SIMPLE { consistent yes; nNonOrthogonalCorrectors 0; residualControl { p RESP; "(k|omega)" 1e-7; } } relaxationFactors { equations { U 0.9; k 0.7; omega 0.7; } }\n'.replace("RESP", os.environ.get("RESP", "5e-7")))
    w(C, "system/decomposeParDict", f"numberOfSubdomains {cores}; method simple; simpleCoeffs {{ n ({cores} 1 1); }}\n")
    w(C, "constant/physicalProperties", f"viscosityModel constant; nu {nu};\n")
    w(C, "constant/momentumTransport", "simulationType RAS; RAS { model kOmegaSST; turbulence on; }\n" if turb else "simulationType laminar;\n")
    sides = "front { type wedge; } back { type wedge; }" if turb else "sym { type symmetryPlane; } frontBack { type empty; }"
    f = lambda i, o, wl: "boundaryField { inlet { " + i + " } outlet { " + o + " } wall { " + wl + " } " + sides + " }\n"  # noqa: E731
    w(C, "0/U", f"dimensions [0 1 -1 0 0 0 0]; internalField uniform ({U} 0 0);\n" + f(f"type fixedValue; value uniform ({U} 0 0);", "type pressureInletOutletVelocity; value uniform (0 0 0);", "type noSlip;"), "volVectorField")
    w(C, "0/p", "dimensions [0 2 -2 0 0 0 0]; internalField uniform 0;\n" + f("type zeroGradient;", "type fixedValue; value uniform 0;", "type zeroGradient;"), "volScalarField")
    if turb:
        k = 1.5 * (0.05 * U) ** 2; om = k / (10 * nu)
        w(C, "0/k", f"dimensions [0 2 -2 0 0 0 0]; internalField uniform {k};\n" + f(f"type fixedValue; value uniform {k};", "type zeroGradient;", "type fixedValue; value uniform 1e-12;"), "volScalarField")
        w(C, "0/omega", f"dimensions [0 0 -1 0 0 0 0]; internalField uniform {om};\n" + f(f"type fixedValue; value uniform {om};", "type zeroGradient;", f"type omegaWallFunction; value uniform {om};"), "volScalarField")
        w(C, "0/nut", f"dimensions [0 2 -1 0 0 0 0]; internalField uniform {10 * nu};\n" + f("type calculated; value uniform 0;", "type calculated; value uniform 0;", "type nutLowReWallFunction; value uniform 0;"), "volScalarField")
    t = time.time(); foam(C, "blockMesh", "log.blockMesh"); chk = foam(C, "checkMesh", "log.checkMesh")
    if cores > 1:
        foam(C, "decomposePar", "log.decompose"); log = foam(C, f'"C:\\Program Files\\Microsoft MPI\\Bin\\mpiexec.exe" -n {cores} foamRun -parallel', "log.foamRun"); foam(C, "reconstructPar -latestTime", "log.reconstruct")
    else: log = foam(C, "foamRun", "log.foamRun")
    foam(C, "foamPostProcess -func writeCellCentres -latestTime", "log.cc")
    T = max((d for d in os.listdir(C) if re.fullmatch(r"\d+", d) and d != "0"), key=int)
    conv = "solution converged" in log
    return C, T, conv, time.time() - t, "Mesh OK" in chk
def lam(W, sc, cores):
    H, U, rho, mu, L = 0.02, 0.01, 1000.0, 1e-3, 1.6; nx, ny = int(100 * sc), int(24 * sc); h = H / 2
    m = f"convertToMeters 1; vertices ((0 0 0) ({L} 0 0) ({L} {h} 0) (0 {h} 0) (0 0 0.01) ({L} 0 0.01) ({L} {h} 0.01) (0 {h} 0.01)); blocks (hex (0 1 2 3 4 5 6 7) ({nx} {ny} 1) simpleGrading (1 1 1)); boundary ( inlet {{ type patch; faces ((0 4 7 3)); }} outlet {{ type patch; faces ((1 2 6 5)); }} wall {{ type wall; faces ((3 7 6 2)); }} sym {{ type symmetryPlane; faces ((0 1 5 4)); }} frontBack {{ type empty; faces ((0 3 2 1) (4 5 6 7)); }} );\n"
    C, T, conv, t, ok = case(W, "lam", m, U, mu / rho, False, sc, cores)
    x, y, p, ux = field(C, T, "C")[:, 0], field(C, T, "C")[:, 1], field(C, T, "p")[:, 0] * rho, field(C, T, "U")[:, 0]
    s = (x > 0.9) & (x < 1.5); g = -np.polyfit(x[s], p[s], 1)[0]; th = 12 * mu * U / H ** 2
    col = abs(x - np.unique(x.round(9))[int(nx * .8)]) < 1e-7; q = ux[col].mean(); yc = y[col]; o = np.argsort(yc)
    uc = np.polyval(np.polyfit(yc[o][:3] ** 2, ux[col][o][:3], 1), 0.0)
    print(f"laminar x{sc}: mesh ok {ok}, converged {conv} at {T}, dp/dx {g:.4f} Pa/m, theory {th:.4f} ({100 * (g / th - 1):+.2f} %); centre velocity {uc / q:.4f} of mean, theory 1.5; flow {100 * (q / U - 1):+.4f} % of inlet; {t:.0f} s")
def turb(W, sc, cores):
    import fluids
    D, U, rho, mu, L = 0.1, 1.0, 1000.0, 1e-3, 8.0; nu = mu / rho; Re = U * D / nu; f = fluids.friction_factor(Re=Re, eD=0.0); ust = U * math.sqrt(f / 8)
    n, nx = int(64 * sc), int(os.environ.get("NX", 200 * sc))   # NX = cells along the pipe, to refine wall and length separately
    c1 = 2 * float(os.environ.get("YP", 0.8 / sc)) * nu / ust; lo, hi = 1.0001, 1.6   # first cell: centre at y+ 0.8/sc, or YP if set (refine count and first cell separately)
    for _ in range(100):
        r = (lo + hi) / 2
        if c1 * (r ** n - 1) / (r - 1) < D / 2: lo = r
        else: hi = r
    a = math.radians(2.5); y, z = D / 2 * math.cos(a), D / 2 * math.sin(a); R = D / 2
    m = f"convertToMeters 1; vertices ((0 0 0) ({L} 0 0) ({L} {y} {-z}) (0 {y} {-z}) ({L} {y} {z}) (0 {y} {z})); blocks (hex (0 1 2 3 0 1 4 5) ({nx} {n} 1) simpleGrading (1 {1 / r ** (n - 1)} 1)); boundary ( inlet {{ type patch; faces ((0 5 3 0)); }} outlet {{ type patch; faces ((1 2 4 1)); }} wall {{ type wall; faces ((3 5 4 2)); }} front {{ type wedge; faces ((0 1 4 5)); }} back {{ type wedge; faces ((0 3 2 1)); }} axis {{ type empty; faces ((0 1 1 0)); }} );\n"
    C, T, conv, t, ok = case(W, "turb", m, U, nu, True, sc, cores)
    cc = field(C, T, "C"); x, rr, p, ux = cc[:, 0], np.hypot(cc[:, 1], cc[:, 2]), field(C, T, "p")[:, 0] * rho, field(C, T, "U")[:, 0]
    s = (x > 5.0) & (x < 7.6); g = -np.polyfit(x[s], p[s], 1)[0]
    Rw = R * math.cos(a) ; th = f * rho * U * U / 2 / D
    print(f"turbulent pipe x{sc}: mesh ok {ok}, converged {conv} at {T}, growth {r:.3f}, dp/dx {g:.2f} Pa/m, theory {th:.2f} ({100 * (g / th - 1):+.2f} %; f CFD {g * 2 * D / rho / U / U:.5f}, theory {f:.5f}); {t:.0f} s on {cores} core(s)")
W = os.path.abspath(sys.argv[1]); os.makedirs(W, exist_ok=True)
{"lam": lam, "turb": turb}[sys.argv[2]](W, float(sys.argv[3]) if len(sys.argv) > 3 else 1.0, int(sys.argv[4]) if len(sys.argv) > 4 else 1)