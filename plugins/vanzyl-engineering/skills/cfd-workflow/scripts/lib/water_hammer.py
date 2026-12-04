"""Water hammer in pipes in series: reservoir upstream; valve (to zero head) or reservoir downstream; surge tanks at the
joints between pipes. Method of characteristics, steady friction (Darcy f fixed).

    run_system(pipes, H0, Q0, close=None, tanks=None, ...)   pipes = [dict(L=, D=, a=, f=0.0, z=(z_start, z_end)), ...]
    run(L, D, a, H0, Q0, close, f=0.0, n=50, ...)              one pipe (the first version; same results)
    joukowsky(a, dv), transmitted(Z_from, Z_to), surge_tank_rigid(L, A, As, Q0)   formulas to check against
    allievi(a, L, V0, H0, close, steps)                         frictionless heads at the valve every 2 L/a

close(t) = valve opening, 1 (open) to 0 (shut); None = reservoir downstream at the steady head.
tanks = {j: As}: tank of area As (m2) at the joint after pipe j (0 = between the first and second pipe); no throttle, never empties.
Wave speeds are rounded so that each pipe has a whole number of steps: 'a_change_pct' says by how much.

NOT in it: pumps, branches, air vessels, air valves, unsteady friction, column separation (the time the head first goes below
vapour pressure is given in 'cavitation'; the result after that time is not valid).
"""
import math

import numpy as np

G = 9.80665


def joukowsky(a, dv):
    return a * dv / G


def transmitted(Z_from, Z_to):
    """Head jump passed on at a joint, as a fraction of the arriving jump. Z = a / (g A) of each pipe."""
    return 2 * Z_to / (Z_from + Z_to)


def surge_tank_rigid(L, A, As, Q0):
    """Frictionless rigid column after a sudden stop downstream of the tank: (largest rise, period)."""
    return Q0 / A * math.sqrt(L * A / (G * As)), 2 * math.pi * math.sqrt(L * As / (G * A))


def run_system(pipes, H0, Q0, close=None, tanks=None, t_end=None, n=50, h_vapour=-10.0, monitor=None):
    """monitor(t, H, Q, levels, dt) is called every step if given (for checks such as an energy balance)."""
    tanks = tanks or {}
    m = len(pipes)
    dt = min(p["L"] / p["a"] for p in pipes) / n
    N, A, B, R, Z, ach = [], [], [], [], [], []
    for p in pipes:
        k = max(1, round(p["L"] / (p["a"] * dt)))
        a = p["L"] / (k * dt)
        ach.append(100 * (a / p["a"] - 1))
        area = math.pi / 4 * p["D"] ** 2
        z = p.get("z", (0.0, 0.0))
        N.append(k); A.append(area); B.append(a / (G * area)); R.append(p.get("f", 0.0) * p["L"] / k / (2 * G * p["D"] * area * area))
        Z.append(np.linspace(z[0], z[1], k + 1))
    Q = [np.full(k + 1, float(Q0)) for k in N]
    H, h = [], H0
    for i in range(m):
        H.append(h - R[i] * Q0 * abs(Q0) * np.arange(N[i] + 1)); h = H[i][-1]
    Hend = h
    if close is not None and Hend <= 0:
        raise ValueError("no head left at the valve in the steady state")
    level = {j: H[j][-1] for j in tanks}
    qnet = {j: 0.0 for j in tanks}
    t_end = t_end or 12 * sum(p["L"] / p["a"] for p in pipes)
    hi, lo = [x.copy() for x in H], [x.copy() for x in H]
    out = {"t": [0.0], "H_valve": [H[-1][-1]], "Q_valve": [Q[-1][-1]], "H_joint": [[H[j][-1]] for j in range(m - 1)], "cavitation": None}
    for s in range(1, int(round(t_end / dt)) + 1):
        t = s * dt
        Cp = [H[i][:-1] + B[i] * Q[i][:-1] - R[i] * Q[i][:-1] * np.abs(Q[i][:-1]) for i in range(m)]   # to nodes 1..k
        Cm = [H[i][1:] - B[i] * Q[i][1:] + R[i] * Q[i][1:] * np.abs(Q[i][1:]) for i in range(m)]       # to nodes 0..k-1
        Hn = [np.empty(k + 1) for k in N]
        Qn = [np.empty(k + 1) for k in N]
        for i in range(m):
            Hn[i][1:-1] = (Cp[i][:-1] + Cm[i][1:]) / 2
            Qn[i][1:-1] = (Cp[i][:-1] - Cm[i][1:]) / (2 * B[i])
        Hn[0][0] = H0
        Qn[0][0] = (H0 - Cm[0][0]) / B[0]
        for j in range(m - 1):
            cp, bj, cm, bk = Cp[j][-1], B[j], Cm[j + 1][0], B[j + 1]
            S = 1 / bj + 1 / bk
            if j in tanks:   # level from the flow into the tank, trapezoidal in time
                c = dt / (2 * tanks[j])
                hj = (level[j] + c * (qnet[j] + cp / bj + cm / bk)) / (1 + c * S)
                qnet[j] = cp / bj + cm / bk - hj * S
                level[j] = hj
            else:
                hj = (cp / bj + cm / bk) / S
            Hn[j][-1], Qn[j][-1] = hj, (cp - hj) / bj
            Hn[j + 1][0], Qn[j + 1][0] = hj, (hj - cm) / bk
        cp, b = Cp[-1][-1], B[-1]
        if close is None:
            qv = (cp - Hend) / b
        else:
            c = (close(t) * Q0) ** 2 / (2 * Hend)
            if cp > 0:
                qv = -b * c + math.sqrt((b * c) ** 2 + 2 * c * cp)
            else:            # back flow through the valve from zero head
                qv = b * c - math.sqrt((b * c) ** 2 - 2 * c * cp) if c > 0 else 0.0
        Qn[-1][-1], Hn[-1][-1] = qv, cp - b * qv
        H, Q = Hn, Qn
        if monitor:
            monitor(t, H, Q, level, dt)
        for i in range(m):
            hi[i], lo[i] = np.maximum(hi[i], H[i]), np.minimum(lo[i], H[i])
            if out["cavitation"] is None and (H[i] - Z[i]).min() < h_vapour:
                out["cavitation"] = t
        out["t"].append(t); out["H_valve"].append(H[-1][-1]); out["Q_valve"].append(Q[-1][-1])
        for j in range(m - 1):
            out["H_joint"][j].append(H[j][-1])
    for k in ("t", "H_valve", "Q_valve"):
        out[k] = np.array(out[k])
    out["H_joint"] = [np.array(x) for x in out["H_joint"]]
    out.update(H_max=hi, H_min=lo, dt=dt, a_change_pct=max(abs(x) for x in ach), impedance=[b for b in B])
    return out


def run(L, D, a, H0, Q0, close, f=0.0, n=50, t_end=None, z=None, h_vapour=-10.0):
    """One pipe, reservoir and valve. z = level at the start and end of the pipe."""
    zz = (0.0, 0.0) if z is None else (float(np.asarray(z)[0]), float(np.asarray(z)[-1]))
    r = run_system([dict(L=L, D=D, a=a, f=f, z=zz)], H0, Q0, close, t_end=t_end or 12 * L / a, n=n, h_vapour=h_vapour)
    r["H_max"], r["H_min"], r["period"] = r["H_max"][0], r["H_min"][0], 4 * L / a
    return r


def allievi(a, L, V0, H0, close, steps):
    """Allievi's chain equations, frictionless (from memory, checked by its limits: no closing = no change, sudden closing = Joukowsky)."""
    r = a * V0 / (2 * G * H0)
    z = [1.0]
    for i in range(1, steps + 1):
        e0, e1 = close((i - 1) * 2 * L / a), close(i * 2 * L / a)
        k = 2 - z[-1] ** 2 + 2 * r * e0 * z[-1]          # x^2 + 2 r e1 x - k = 0
        z.append(-r * e1 + math.sqrt((r * e1) ** 2 + k))
    return [H0 * x * x for x in z]
