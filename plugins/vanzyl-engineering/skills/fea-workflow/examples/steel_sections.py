"""Accurate rolled-steel profiles (never plain rectangles). Dimensions from published tables, checked against A, Ix, Iy.

Source of UB data: British Steel "Universal beams (UB) - dimensions and properties to BS EN 10365:2017", CUBD:ENG:072026
https://www.britishsteel.co.uk/wp-content/uploads/2026/07/UB-datasheet-21.07.26.pdf  (read 2026-11-24)
UBs have parallel flanges; the table gives one radius only, the web-flange root radius r (no toe radius is published).
"""
import math

# name: h, b, tw, tf, r [mm]; published A [cm2], Ix, Iy [cm4], kg/m
UB = {
    "305x165x40": dict(h=303.4, b=165.0, tw=6.0, tf=10.2, r=8.9, A=51.3, Ix=8503.0, Iy=764.0, kg_m=40.3),
    # South African sizes: SAISC "Database of structural steel sections", I-sections (parallel flange), read 2026-11-24
    # https://www.saisc.co.za/wp-content/uploads/2022/08/section-properties-steel-profiles.pdf
    # (the same sizes are in Macsteel's S355JR UB sheet https://shop.macsteel.co.za/specsheets/UB_S355RA_0016.pdf)
    "203x133x25": dict(h=203.2, b=133.4, tw=5.8, tf=7.8, r=7.6, A=32.2, Ix=2350.0, Iy=309.0, kg_m=25.3),
    "203x133x30": dict(h=206.8, b=133.8, tw=6.3, tf=9.6, r=7.6, A=38.0, Ix=2890.0, Iy=384.0, kg_m=29.8),
    "254x146x31": dict(h=251.5, b=146.1, tw=6.1, tf=8.6, r=7.6, A=39.9, Ix=4430.0, Iy=448.0, kg_m=31.3),
    "254x146x43": dict(h=259.6, b=147.3, tw=7.3, tf=12.7, r=7.6, A=55.0, Ix=6550.0, Iy=677.0, kg_m=43.2),
    "305x165x41": dict(h=303.8, b=165.1, tw=6.1, tf=10.2, r=8.9, A=51.6, Ix=8550.0, Iy=766.0, kg_m=40.5),
    "305x165x54": dict(h=310.9, b=166.8, tw=7.7, tf=13.7, r=8.9, A=68.2, Ix=11700.0, Iy=1060.0, kg_m=53.5),
}


def ub_face(occ, name):
    """Plane surface of the profile in the y-z plane at x = 0, outer face of the top flange at z = 0, depth to z = -h.
    8 flat sides + 4 root arcs (true circular arcs tangent to web and flange)."""
    s = UB[name]
    h, b, tw, tf, r = s["h"], s["b"], s["tw"], s["tf"], s["r"]
    P = lambda y, z: occ.addPoint(0.0, y, z)  # noqa: E731
    B, w = b / 2, tw / 2
    zt, zb = -tf, -(h - tf)
    tl, tr = P(-B, 0), P(B, 0)
    tr2 = P(B, zt)
    a1, c1, b1 = P(w + r, zt), P(w + r, zt - r), P(w, zt - r)
    a2, c2, b2 = P(w, zb + r), P(w + r, zb + r), P(w + r, zb)
    br2, br, bl = P(B, zb), P(B, -h), P(-B, -h)
    bl2 = P(-B, zb)
    a3, c3, b3 = P(-w - r, zb), P(-w - r, zb + r), P(-w, zb + r)
    a4, c4, b4 = P(-w, zt - r), P(-w - r, zt - r), P(-w - r, zt)
    tl2 = P(-B, zt)
    L, C = occ.addLine, occ.addCircleArc
    loop = [L(tl, tr), L(tr, tr2), L(tr2, a1), C(a1, c1, b1), L(b1, a2), C(a2, c2, b2), L(b2, br2), L(br2, br),
            L(br, bl), L(bl, bl2), L(bl2, a3), C(a3, c3, b3), L(b3, a4), C(a4, c4, b4), L(b4, tl2), L(tl2, tl)]
    return occ.addPlaneSurface([occ.addCurveLoop(loop)])


def ub_beam(occ, name, half):
    """Solid beam along x from -half to +half, outer flange face on z = 0 (the dry face of the flange plate)."""
    s = ub_face(occ, name)
    occ.translate([(2, s)], -half, 0, 0)
    return [e for e in occ.extrude([(2, s)], 2 * half, 0, 0) if e[0] == 3]


# improved end of the 305x165x40 stiffener beams (x = distance from the flange centre, mm)
END = dict(x_end=960.0, nose_half=20.0,          # nose on the plate: 40 wide, passes between the M36 nuts, R20 round end
           top=(740.0, 895.0),                   # plate-side flange narrows 165 -> 40 (smooth S curve)
           bot=(700.0, 860.0), bot_half=14.0,    # outer flange narrows 165 -> 28 (web + root radii), smooth S curve
           side=(870.0, 955.0), depth_end=60.0)  # depth 303.4 -> 60 beyond the gasket line (r 855.5), smooth S curve


def _s(u):
    u = min(max(u, 0.0), 1.0)
    return u * u * (3 - 2 * u)


def _loop(occ, parts):
    """parts: list of point lists; 2 points = line, more = spline through them. Consecutive parts share end points."""
    first = prev = None
    curves = []
    for k, pts in enumerate(parts):
        tags = []
        for i, q in enumerate(pts):
            if i == 0 and prev is not None:
                tags.append(prev)
            elif k == len(parts) - 1 and i == len(pts) - 1:
                tags.append(first)
            else:
                tags.append(occ.addPoint(*q))
        if first is None:
            first = tags[0]
        curves.append(occ.addLine(*tags) if len(tags) == 2 else occ.addSpline(tags))
        prev = tags[-1]
    return occ.addPlaneSurface([occ.addCurveLoop(curves)])


def _plan(occ, half, x0, x1, hw, x_end, nose, z0, z1):
    """Plan outline (both ends tapered) extruded from z0 to z1."""
    n = 10
    sc = [(x0 + (x1 - x0) * i / n, half + (hw - half) * _s(i / n)) for i in range(n + 1)]
    q = sc[:]
    if nose:
        a = [(x_end - hw + hw * math.sin(math.radians(t)), hw * math.cos(math.radians(t))) for t in range(0, 181, 15)]
    P3 = lambda pts: [(x, y, z0) for x, y in pts]  # noqa: E731
    up = P3(q)
    dn = P3([(x, -y) for x, y in reversed(q)])
    neg = lambda pts: [(-x, y, z) for x, y, z in reversed(pts)]  # noqa: E731
    if nose:
        end = [up, [up[-1], P3(a)[0]], P3(a), [P3(a)[-1], dn[0]], dn]
    else:
        end = [up, [up[-1], (x_end, hw, z0)], [(x_end, hw, z0), (x_end, -hw, z0)], [(x_end, -hw, z0), dn[0]], dn]
    left = [neg(p) for p in reversed(end)]
    # going round: right end (top -> bottom), bottom line, left end (bottom -> top), top line
    parts = end + [[dn[-1], left[0][0]]] + left + [[left[-1][-1], up[0]]]
    f = _loop(occ, parts)
    return [e for e in occ.extrude([(2, f)], 0, 0, z1 - z0) if e[0] == 3]


END_F = dict(END, depth_end=120.0)  # final: deeper nose (less curvature at the foot of the slope)
CROSS_R = 80.0                      # final cross: radius of the corner plates between the crossing outer flanges


def flange_corner_plates(occ, name, R=CROSS_R):
    """4 corner plates (outer flange thickness) that round the sharp inside corners where two outer flanges cross."""
    s = UB[name]
    a, z = s["b"] / 2, -s["h"]
    out = []
    for k in range(4):
        o = 2.0  # overlap into the flanges
        p = [occ.addPoint(a - o, a - o, z), occ.addPoint(a + R, a - o, z), occ.addPoint(a + R, a, z),
             occ.addPoint(a + R, a + R, z), occ.addPoint(a, a + R, z), occ.addPoint(a - o, a + R, z)]
        c = [occ.addLine(p[0], p[1]), occ.addLine(p[1], p[2]), occ.addCircleArc(p[2], p[3], p[4]),
             occ.addLine(p[4], p[5]), occ.addLine(p[5], p[0])]
        f = occ.addPlaneSurface([occ.addCurveLoop(c)])
        v = [e for e in occ.extrude([(2, f)], 0, 0, s["tf"]) if e[0] == 3]
        occ.rotate(v, 0, 0, 0, 0, 0, 1, k * math.pi / 2)
        out += v
    return out


def ub_beam_smooth(occ, name, end=None, doubler=0.0):
    """UB stiffener with the improved ends (END): real profile, smooth tapers, no square-cut end.
    doubler > 0: web doubler plates (thickness doubler, each side) from the start of the flange taper to the end."""
    s, e = UB[name], end or END
    h, b, tf, r = s["h"], s["b"], s["tf"], s["r"]
    zi = -(tf + r + 5.0)  # below the top root radii only the web is left, so the two plan outlines can differ here
    top = occ.intersect(ub_beam(occ, name, e["x_end"]),
                        _plan(occ, b / 2, *e["top"], e["nose_half"], e["x_end"], True, zi, 2.0))[0]
    bot = occ.intersect(ub_beam(occ, name, e["x_end"]),
                        _plan(occ, b / 2, *e["bot"], e["bot_half"], e["x_end"], False, -h - 2.0, zi))[0]
    beam = occ.fuse(top, bot)[0]
    if doubler:
        xd, t = e["bot"][0], s["tw"] / 2 + doubler
        pl = [(3, occ.addBox(sx, -t, -(h - tf), e["x_end"] - xd, 2 * t, h - 2 * tf)) for sx in (xd, -e["x_end"])]
        beam = occ.fuse(beam, pl)[0]
    n, (x0, x1), d1 = 10, e["side"], e["depth_end"]
    sc = [(x0 + (x1 - x0) * i / n, 0.0, -(h + 1 + (d1 - h - 1) * _s(i / n))) for i in range(n + 1)]
    right = [sc, [sc[-1], (e["x_end"] + 5, 0.0, -d1)], [(e["x_end"] + 5, 0.0, -d1), (e["x_end"] + 5, 0.0, 5.0)]]
    neg = lambda pts: [(-x, y, z) for x, y, z in reversed(pts)]  # noqa: E731
    left = [neg(p) for p in reversed(right)]
    parts = right + [[right[-1][-1], left[0][0]]] + left + [[left[-1][-1], sc[0]]]
    f = _loop(occ, parts)
    occ.translate([(2, f)], 0, -b, 0)
    side = [v for v in occ.extrude([(2, f)], 0, 2 * b, 0) if v[0] == 3]
    return [v for v in occ.intersect(beam, side)[0] if v[0] == 3]


PCD, RN, RW = 1860.55, 855.5, 33.0  # bolt circle, gasket reaction radius, washer radius


def end_offset(name, off, depth_end=120.0):
    """Smooth end for a beam along x with its centre line at y = off: wide flange stops inside the washers, 40 mm nose
    passes between the nuts to r = 960, depth kept up to the gasket line. Washer clearance is checked (>= 3 mm)."""
    s = UB[name]
    x_end = math.sqrt(960.0 ** 2 - off ** 2)
    xg = math.sqrt(RN ** 2 - off ** 2)
    holes = [(PCD / 2 * math.cos(math.radians(4.5 + 9 * k)), PCD / 2 * math.sin(math.radians(4.5 + 9 * k)))
             for k in range(40)]
    x1 = math.floor(xg + 60.0)
    while True:
        x0 = x1 - 190.0
        e = dict(x_end=x_end, nose_half=20.0, top=(x0, x1), bot=(x0 - 40.0, x1 - 35.0), bot_half=14.0,
                 side=(xg - 5.0, x_end - 5.0), depth_end=depth_end)
        cl = 1e9
        for i in range(400):
            x = x0 + (x_end - x0) * i / 399
            hw = s["b"] / 2 + (20.0 - s["b"] / 2) * _s((x - x0) / (x1 - x0))
            for sg in (1, -1):
                cl = min(cl, min(math.hypot(x - hx, off + sg * hw - hy) for hx, hy in holes) - RW)
        if cl >= 3.0:
            e["clearance"] = cl
            return e
        x1 -= 5.0


def ub_parallel(occ, name, offsets, doubler=10.0, depth_end=120.0):
    """Parallel UBs along x at y = offsets, smooth ends, web doubler plates (thickness 'doubler' each side) at both ends."""
    s = UB[name]
    out = []
    for off in offsets:
        e = end_offset(name, abs(off), depth_end)
        b = ub_beam_smooth(occ, name, e, doubler)
        occ.translate(b, 0, off, 0)
        out += b
    return out


def ub_grid(occ, name, a, doubler=10.0, depth_end=120.0):
    """# grid of 4 UBs at x = +/-a and y = +/-a (crossings modelled fused, no corner plates)."""
    v = ub_parallel(occ, name, (a, -a), doubler, depth_end)
    w = ub_parallel(occ, name, (a, -a), doubler, depth_end)
    occ.rotate(w, 0, 0, 0, 0, 0, 1, math.pi / 2)
    return occ.fuse(v[:1], v[1:] + w)[0]


def check(name="305x165x40"):
    """Area, Ix, Iy of the real CAD face (gmsh/OpenCASCADE) against the published values."""
    import gmsh
    gmsh.initialize()
    gmsh.option.setNumber("General.Terminal", 0)
    occ = gmsh.model.occ
    f = ub_face(occ, name)
    occ.synchronize()
    A = occ.getMass(2, f) / 100
    I = occ.getMatrixOfInertia(2, f)  # about the centroid, axes x y z
    Iyy, Izz = I[4] / 1e4, I[8] / 1e4  # about y (major, in this orientation) and z (minor)
    gmsh.finalize()
    s = UB[name]
    out = {"A_cm2": (A, s["A"]), "Ix_cm4": (Iyy, s["Ix"]), "Iy_cm4": (Izz, s["Iy"]), "kg_m": (A * 0.785, s["kg_m"])}
    for k, (m, p) in out.items():
        print(f"{k:8s} model {m:10.2f}  published {p:10.2f}  {100 * (m - p) / p:+.2f} %")
    return out


if __name__ == "__main__":
    check()
