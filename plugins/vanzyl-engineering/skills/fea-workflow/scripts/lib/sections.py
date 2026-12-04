"""Real steel profiles (root, toe and corner radii) for FEA, checked against the published table.

Types: i (I and H), it (taper-flange I), c (channel), ct (taper-flange channel), l (angle), chs, rhs (also square), lc / lz / la (cold-formed lipped
channel / zed / angle), tee (cut from an I), flat, round, or any own outline. Table: SAISC (sections.json, source inside).
A catalogue is not stock and tables change: use the supplier's or mill's current table for the job and state the source.

    import sections as S
    S.find("channel", "180x70"); S.check("PFC 180x70"); S.beam(gmsh.model.occ, "PFC 180x70", half_length)
    S.add("My 200x75", "c", dict(h=200, b=75, tw=6, tf=12.5, r=12), dict(A=.., Ix=.., Iy=..), "URL, date")   # for a section from the internet

Units: mm; A cm2; I cm4; kg/m. Local axes: y sideways (heel or web back at 0, symmetric shapes centred), z up from the bottom.
A value may differ from the table by rounding; check() shows it. "assumed" in a record = not printed in the table.
"""
import json
import math
import os

HERE = os.path.dirname(os.path.abspath(__file__))
_d = json.load(open(os.path.join(HERE, "sections.json"), encoding="utf-8"))
SOURCE, TABLE = _d["source"], _d["sections"]
TOL = 1.5  # percent; the table prints three figures


def loops(s):
    """[outer, hole...]; each loop is a list of (y, z, fillet radius), counter-clockwise or clockwise; ("circle", radius, y, z) for rounds."""
    t = s["type"]
    g = lambda *k: [float(s[x]) for x in k]  # noqa: E731
    if t == "chs":
        D, e = g("D", "t")
        return [("circle", D / 2, 0.0, D / 2), ("circle", D / 2 - e, 0.0, D / 2)]
    if t == "round":
        return [("circle", s["D"] / 2, 0.0, s["D"] / 2)]
    if t == "flat":
        h, b = g("h", "b")
        return [[(-b / 2, 0, 0), (b / 2, 0, 0), (b / 2, h, 0), (-b / 2, h, 0)]]
    if t == "rhs":
        h, b, e, ro, ri = g("h", "b", "t", "ro", "ri")
        box = lambda q, r: [(-b / 2 + q, q, r), (b / 2 - q, q, r), (b / 2 - q, h - q, r), (-b / 2 + q, h - q, r)]  # noqa: E731
        return [box(0, ro), box(e, ri)]
    if t in ("i", "it"):
        h, b, tw, tf, r = g("h", "b", "tw", "tf", "r")
        r2, m = s.get("r2", 0.0), math.tan(math.radians(s["slope"])) if t == "it" else 0.0
        B, w = b / 2, tw / 2
        yt = s.get("y_tf", B - (b - tw) / 4)                       # tf is measured here, from the web centre line
        te, ti = tf - m * (B - yt), tf + m * (yt - w)              # at the toe and at the web
        q = [(B, 0, 0), (B, te, r2), (w, ti, r), (w, h - ti, r), (B, h - te, r2), (B, h, 0)]
        return [q + [(-y, z, f) for y, z, f in reversed(q)]]
    if t == "tee":
        h, b, tw, tf, r = g("h", "b", "tw", "tf", "r")
        B, w = b / 2, tw / 2
        q = [(w, 0, 0), (w, h - tf, r), (B, h - tf, 0), (B, h, 0)]
        return [q + [(-y, z, f) for y, z, f in reversed(q)]]
    if t in ("c", "ct"):
        h, b, tw, tf, r = g("h", "b", "tw", "tf", "r")
        r2, m = s.get("r2", 0.0), math.tan(math.radians(s["slope"])) if t == "ct" else 0.0
        yt = s.get("y_tf", b)                                      # tf is measured at this distance from the web back
        te, ti = tf - m * (b - yt), tf + m * (yt - tw)
        return [[(0, 0, 0), (b, 0, 0), (b, te, r2), (tw, ti, r), (tw, h - ti, r), (b, h - te, r2), (b, h, 0), (0, h, 0)]]
    if t == "l":
        h, b, e, r, r2 = g("h", "b", "t", "r", "r2")
        return [[(0, 0, 0), (b, 0, 0), (b, e, r2), (e, e, r), (e, h, r2), (0, h, 0)]]
    if t in ("lc", "lz", "la"):
        h, b, c, e, ri = g("h", "b", "c", "t", "ri")
        ro = ri + e
        if t == "lc":
            return [[(b, h - c, 0), (b, h, ro), (0, h, ro), (0, 0, ro), (b, 0, ro), (b, c, 0), (b - e, c, 0), (b - e, e, ri), (e, e, ri), (e, h - e, ri), (b - e, h - e, ri), (b - e, h - c, 0)]]
        if t == "lz":
            return [[(b, h - c, 0), (b, h, ro), (0, h, ro), (0, e, ri), (2 * e - b, e, ri), (2 * e - b, c, 0), (e - b, c, 0), (e - b, 0, ro), (e, 0, ro), (e, h - e, ri), (b - e, h - e, ri), (b - e, h - c, 0)]]
        return [[(0, 0, ro), (b, 0, ro), (b, c, 0), (b - e, c, 0), (b - e, e, ri), (e, e, ri), (e, h - e, ri), (c, h - e, 0), (c, h, 0), (0, h, ro)]]
    if t == "outline":
        return s["loops"]
    raise ValueError(t)


def _corners(loop):
    """[(start of fillet, centre or None, end of fillet)] per vertex."""
    out, n = [], len(loop)
    for i, (y, z, r) in enumerate(loop):
        if r <= 0:
            out.append(((y, z), None, (y, z)))
            continue
        a, b = loop[i - 1], loop[(i + 1) % n]
        u, v = (a[0] - y, a[1] - z), (b[0] - y, b[1] - z)
        lu, lv = math.hypot(*u), math.hypot(*v)
        u, v = (u[0] / lu, u[1] / lu), (v[0] / lv, v[1] / lv)
        half = math.acos(max(-1.0, min(1.0, u[0] * v[0] + u[1] * v[1]))) / 2
        d = r / math.tan(half)
        if d > min(lu, lv) + 1e-9:
            raise ValueError(f"radius {r} does not fit at ({y:.2f}, {z:.2f})")
        w = (u[0] + v[0], u[1] + v[1])
        lw, q = math.hypot(*w), r / math.sin(half)
        out.append(((y + u[0] * d, z + u[1] * d), (y + w[0] / lw * q, z + w[1] / lw * q), (y + v[0] * d, z + v[1] * d)))
    return out


def polygon(loop, n=48):
    if loop[0] == "circle":
        _, R, y, z = loop
        return [(y + R * math.cos(2 * math.pi * k / (12 * n)), z + R * math.sin(2 * math.pi * k / (12 * n))) for k in range(12 * n)]
    pts = []
    for s, c, e in _corners(loop):
        if c is None:
            pts.append(s)
            continue
        R, a0, a1 = math.hypot(s[0] - c[0], s[1] - c[1]), math.atan2(s[1] - c[1], s[0] - c[0]), math.atan2(e[1] - c[1], e[0] - c[0])
        da = (a1 - a0 + math.pi) % (2 * math.pi) - math.pi
        pts += [(c[0] + R * math.cos(a0 + da * k / n), c[1] + R * math.sin(a0 + da * k / n)) for k in range(n + 1)]
    return pts


def properties(s):
    """Of the drawn outline: A cm2, Ix (about the horizontal axis) and Iy cm4, Ixy, centroid cy cz (mm)."""
    tot = [0.0] * 6
    for k, lp in enumerate(loops(s)):
        p, q = polygon(lp), [0.0] * 6
        for (a, b), (c, d) in zip(p, p[1:] + p[:1]):
            x = a * d - c * b
            q = [q[0] + x / 2, q[1] + x * (a + c) / 6, q[2] + x * (b + d) / 6, q[3] + x * (b * b + b * d + d * d) / 12, q[4] + x * (a * a + a * c + c * c) / 12,
                 q[5] + x * (a * d + 2 * a * b + 2 * c * d + c * b) / 24]
        f = (1 if q[0] > 0 else -1) * (1 if k == 0 else -1)
        tot = [u + f * v for u, v in zip(tot, q)]
    A, Sy, Sz, Jz, Jy, Jyz = tot
    cy, cz = Sy / A, Sz / A
    return {"A": A / 100, "Ix": (Jz - A * cz * cz) / 1e4, "Iy": (Jy - A * cy * cy) / 1e4, "Ixy": (Jyz - A * cy * cz) / 1e4, "cy": cy, "cz": cz}


def check(rec):
    """Drawn outline against the published A, Ix, Iy: percent difference."""
    s = TABLE[rec] if isinstance(rec, str) else rec
    p = properties(s)
    return {k: 100 * (p[k] / s[k] - 1) for k in ("A", "Ix", "Iy") if s.get(k)}


def check_all(tol=TOL):
    out = []
    for n, s in TABLE.items():
        half = {"A": 0.0, "Ix": 0.051, "Iy": 0.051}  # half of the last printed figure (cm4), matters for the smallest sections
        bad = {k: round(v, 2) for k, v in check(n).items() if abs(v) > max(tol, 100 * half[k] / s[k])}
        if bad:
            out.append((n, bad))
    return out


def find(*words):
    return [n for n, s in TABLE.items() if all(w.lower() in (n + " " + s["family"]).lower() for w in words)]


def add(name, type_, dims, published, source, tol=TOL):
    """Add a section found for the job. Refused unless the drawn profile agrees with the published properties (or published is empty: then say so)."""
    s = dict(type=type_, family="added", source=source, **dims, **published)
    d = check(s)
    if any(abs(v) > tol for v in d.values()):
        raise ValueError(f"{name}: drawn profile differs from the published values: { {k: round(v, 2) for k, v in d.items()} } % - check the dimensions and radii")
    TABLE[name] = s
    return s


def tee(name, depth=None):
    """Tee cut from an I or H section (half depth if not given); no published values, so it is not table-checked."""
    s = TABLE[name]
    return dict(type="tee", family="cut tee", h=depth or s["h"] / 2, b=s["b"], tw=s["tw"], tf=s["tf"], r=s["r"], source="cut from " + name)


def face(occ, rec):
    """Plane surface in the y-z plane at x = 0; top of the section at z = 0, going down."""
    s = TABLE[rec] if isinstance(rec, str) else rec
    ls = loops(s)
    top = max(z for _, z in polygon(ls[0]))
    P = lambda y, z: occ.addPoint(0.0, y, z - top)  # noqa: E731
    out = []
    for lp in ls:
        if lp[0] == "circle":
            _, R, y, z = lp
            c, q = P(y, z), [P(y + R, z), P(y, z + R), P(y - R, z), P(y, z - R)]
            out.append(occ.addCurveLoop([occ.addCircleArc(q[i], c, q[(i + 1) % 4]) for i in range(4)]))
            continue
        cr = _corners(lp)
        pts = []
        for a, c, b in cr:
            pa = P(*a)
            pts.append((pa, None, pa, a, b) if c is None else (pa, P(*c), P(*b), a, b))
        curves = []
        for i, (a, c, b, _, xb) in enumerate(pts):
            if c is not None:
                curves.append(occ.addCircleArc(a, c, b))
            nx = pts[(i + 1) % len(pts)]
            if math.hypot(nx[3][0] - xb[0], nx[3][1] - xb[1]) > 1e-9:
                curves.append(occ.addLine(b, nx[0]))
        out.append(occ.addCurveLoop(curves))
    return occ.addPlaneSurface(out)


def beam(occ, rec, half):
    f = face(occ, rec)
    occ.translate([(2, f)], -half, 0, 0)
    return [e for e in occ.extrude([(2, f)], 2 * half, 0, 0) if e[0] == 3]