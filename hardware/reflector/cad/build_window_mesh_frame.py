"""Window mesh reflector: fixed 45 mm stand-off, 280 x 400 mm mesh opening, snap-together, no supports.

Copyright (C) 2026 Keven Crick. SPDX-License-Identifier: GPL-3.0-only. Needs build123d and shapely. Millimetres.

x = across the window, y = up the window, z = into the room. z = 0 is the printed foot face the tape sticks to.
  glass surface            z = -1.0   (1.0 mm tape)
  FPC sticker face         z = -0.5   (about 0.5 mm sticker)
  mesh ledge               z = 44.5   -> 45.0 mm from sticker to mesh
Parts below are drawn with the mesh ledge at 0 and shifted up by `stand` in the assembly.

    python build_window_mesh_frame.py OUT_DIR      writes stl/ step/ and cad/geometry.json
"""
import json, math, pathlib, sys
from build123d import *
from shapely.geometry import Polygon, box as sbox
from shapely.ops import unary_union

# ---------------- parameters -------------------------------------------------
stand = 44.5                        # foot face to mesh ledge
AX, AY = 140.0, 200.0               # half opening: 280 x 400
OX, OY = 155.0, 215.0               # half outside: 310 x 430
foot_w, foot_t = 25.4, 1.26         # the only glass contact, one strip per side
fit = 0.22                          # clearance per side on every dovetail

# side pieces (C-shaped, printed lying on their outer face)
web_t, ledge_t = 1.6, 2.4
strut = 3.2                         # width of the truss members
split_y = 3.5                       # the side splits here, 3.5 mm off centre, so both halves stay under 220 mm
block = 8.0                         # depth of the splice blocks
gus_t = 1.6

# top and bottom bars, printed mesh face down
fr_t = 3.6
bar_in, bar_out0, bar_out1 = 2.1, 7.6, 11.2      # offsets from the opening: inner bar 0..2.1, outer bar 7.6..11.2
rib = 1.26
boss_c, boss_r = 11.4, 3.6          # screw centre, offset from the opening
bore_d, bore_h, bore_floor, cham = 3.2, 5.0, 1.2, 0.5
long_y  = (42.28, 126.84)           # screws on the long sides (both signs)
short_x = (30.28, 90.84)            # screws on the short sides (both signs)
CX, CY = AX+boss_c, AY+boss_c       # corner screws
dv_neck, dv_head, dv_len = 2.3, 3.5, 6.5         # half widths and length of the dovetails
dv_off = 5.6                        # dovetail centre, offset from the opening

# edge-guard trim (room side of the mesh)
tr_t = 2.8                          # thickness under a washer
pocket, pocket_off = 0.6, 10.4      # mesh pocket: accepts a sheet up to 300 x 420
lip_off = 12.6                      # outer edge of the edge-guard lip
cover_t = 1.6                       # cover over the cut edges, between screws
pinch_w, pinch_h = 1.2, 0.4         # ridge that squeezes the mesh onto the inner edge of the frame
tr_clear = 2.4
jx, jy = 44.0, 100.0                # trim joints
relief, relief_h = 0.25, 0.4        # extra room for first-layer squish
snap, snap_h = 0.35, 0.6            # click ridge on dovetail flanks
# -----------------------------------------------------------------------------

def bx(x0, x1, y0, y1, z0, z1):
    return Pos((x0+x1)/2, (y0+y1)/2, (z0+z1)/2) * Box(abs(x1-x0), abs(y1-y0), abs(z1-z0))
# flat outlines are drawn with shapely, then turned into exact faces
def rect(x0, x1, y0, y1): return sbox(min(x0, x1), min(y0, y1), max(x0, x1), max(y0, y1))
def frame_box(a): return sbox(-AX-a, -AY-a, AX+a, AY+a)
def ring(a, b):
    """square ring between offsets a and b outside the aperture"""
    return frame_box(b).difference(frame_box(a))
def solidify(g, z0, z1):
    """extrude a shapely outline (with holes)"""
    g = g.simplify(1e-6); w = lambda c: Wire(Polyline(*list(c.coords)[:-1], close=True).edges())
    out = None
    for q in getattr(g, "geoms", [g]):
        s = Part() + extrude(Pos(0, 0, z0) * Face(w(q.exterior), [w(h) for h in q.interiors]), z1-z0, dir=(0, 0, 1))
        out = s if out is None else out+s
    return out
def poly(pts): return make_face(Polyline(*[tuple(p) for p in pts], close=True))
def ext(sk, z0, z1): return extrude(Pos(0, 0, z0) * sk, z1-z0)
def cyl(x, y, r, z0, z1): return Pos(x, y, (z0+z1)/2) * Cylinder(r, z1-z0)
def one(p, name):
    p = p.clean() if hasattr(p, "clean") else p
    s = p.solids(); assert len(s) == 1, (name, [round(q.volume, 2) for q in s])
    s = s[0]; assert s.is_valid and s.volume > 0, name
    return s

SCREWS = [(sx*CX, sy*CY) for sx in (1, -1) for sy in (1, -1)] \
       + [(sx*CX, s*y) for sx in (1, -1) for y in long_y for s in (1, -1)] \
       + [(s*x, sy*CY) for sy in (1, -1) for x in short_x for s in (1, -1)]

# ---------------- dovetails ---------------------------------------------------
class Tail:
    """Dovetail tongue drawn in plan. at = middle of the neck, d = unit direction it points."""
    def __init__(s, at, d, neck, head, length):
        n = (-d[1], d[0]); s.d, s.n = d, n
        P = lambda u, v: (at[0]+u*d[0]+v*n[0], at[1]+u*d[1]+v*n[1])
        s.P, s.neck, s.head, s.length = P, neck, head, length
        s.core = [P(0, -neck), P(length, -head), P(length, head), P(0, neck)]
        s.root = [P(-1.5, -neck), P(0, -neck), P(length, -head), P(length, head), P(0, neck), P(-1.5, neck)]
    def tongue(s, z0, z1): return ext(poly(s.root), z0, z1)
    def socket(s, z0, z1, bed):
        """cutter: tongue grown by the fit, with first-layer relief on the bed side (bed = z of the bed, +-1 = into the part)"""
        k = (s.head-s.neck)/s.length
        big = [s.P(-1.5, -s.neck+1.5*k), s.P(s.length, -s.head), s.P(s.length, s.head), s.P(-1.5, s.neck-1.5*k)]
        def grown(c): return poly(list(Polygon(big).buffer(c, join_style=2).exterior.coords)[:-1])
        zb, up = bed
        c = ext(grown(fit), z0-1, z1+1)
        return c + ext(grown(fit+relief), min(zb-up, zb+up*relief_h), max(zb-up, zb+up*relief_h))
    def ridge(s, zc, grow=0.0):
        """click ridge along the middle of both flanks; grow > 0 gives the matching groove"""
        r = None
        for e in (1, -1):
            a, b = s.P(s.length*.25, e*(s.neck+(s.head-s.neck)*.25)), s.P(s.length*.8, e*(s.neck+(s.head-s.neck)*.8))
            L = math.dist(a, b); t = ((b[0]-a[0])/L, (b[1]-a[1])/L)
            o = (t[1], -t[0])
            if (o[0]*s.n[0]+o[1]*s.n[1])*e < 0: o = (-o[0], -o[1])
            pr, h, g = snap+grow, snap_h+grow, grow
            pl = Plane(origin=(a[0]-g*t[0], a[1]-g*t[1], zc), x_dir=(o[0], o[1], 0), z_dir=(t[0], t[1], 0))
            q = extrude(pl * poly([(-.3, -h), (0, -h), (pr, 0), (0, h), (-.3, h)]), L+2*g)
            r = q if r is None else r+q
        return r

def shoulder_box(t, z0, z1):
    """everything beyond the socket part's shoulder: half-plane u < fit"""
    pts = [t.P(-600, -600), t.P(fit, -600), t.P(fit, 600), t.P(-600, 600)]
    return ext(poly(pts), z0, z1)
def beyond(t, z0, z1):
    """everything past the tongue part's shoulder: half-plane u > 0"""
    pts = [t.P(0, -600), t.P(600, -600), t.P(600, 600), t.P(0, 600)]
    return ext(poly(pts), z0, z1)

def lacing(o0, o1, pitch, w=rib):
    """zigzag between the bars, all four sides, in plan"""
    sk = []
    def zig(half, place):
        n = max(2, 2*round(half/pitch)); step = 2*half/n
        for i in range(n):
            u0, u1 = -half+i*step, -half+(i+1)*step
            a, b = ((o0-.4, o1+.4) if i % 2 else (o1+.4, o0-.4))
            sk.append(place(u0, a, u1, b))
    def strip(p, q):
        L = math.dist(p, q); nx, ny = -(q[1]-p[1])/L*w/2, (q[0]-p[0])/L*w/2
        return Polygon([(p[0]+nx, p[1]+ny), (q[0]+nx, q[1]+ny), (q[0]-nx, q[1]-ny), (p[0]-nx, p[1]-ny)])
    for s in (1, -1):
        zig(AY-2, lambda u0, a, u1, b: strip((s*(AX+a), u0), (s*(AX+b), u1)))
        zig(AX-2, lambda u0, a, u1, b: strip((u0, s*(AY+a)), (u1, s*(AY+b))))
    return sk

def split(whole, keep, tongues, sockets, name, z0, z1, bed, zsnap):
    """cut one piece out of a ring: keep box, own tongues, neighbours' sockets"""
    p = whole & keep
    for t in tongues:
        p -= beyond(t, z0-5, z1+5) & bx(*lim(t))
        p += (t.tongue(z0, z1) + (t.ridge(zsnap) if zsnap is not None else Part())) if zsnap is not None else t.tongue(z0, z1)
    for t in sockets:
        p -= shoulder_box(t, z0-5, z1+5) & bx(*lim(t))
        p -= t.socket(z0, z1, bed)
        if zsnap is not None: p -= t.ridge(zsnap, grow=.12)
    return one(p, name)
def lim(t):
    (x, y) = t.P(0, 0); e = 9.9
    a = 30 if abs(t.d[0]) > .5 else 11; b = 30 if abs(t.d[1]) > .5 else 11
    return (x-a, x+a, y-b, y+b, -10, 90)

# ---------------- top and bottom bars ------------------------------------------
T_MID  = Tail((0, AY+dv_off), (-1, 0), dv_neck, dv_head, dv_len)            # top bar: right half -> left half
T_END  = Tail((AX, AY+dv_off), (1, 0), dv_neck, dv_head, dv_len)            # top bar -> right side
T_END2 = Tail((-AX, AY+dv_off), (-1, 0), dv_neck, dv_head, dv_len)

def bars():
    """top bar, mesh ledge at 0; the bottom bar is the same two parts turned half a turn"""
    strip = rect(-AX, AX, AY, AY+bar_out1)
    sk = [ring(0, bar_in), ring(bar_out0, bar_out1), rect(-8.5, 8.5, AY, AY+bar_out1)] + lacing(bar_in, bar_out0, 9.0)
    sk += [rect(s*(AX-7), s*AX, AY, AY+bar_out1) for s in (1, -1)]
    f = solidify(unary_union(sk).intersection(strip), -fr_t, 0)
    top = [(s*x, CY) for x in short_x for s in (1, -1)]
    for x, y in top: f += cyl(x, y, boss_r, -bore_h-bore_floor, 0)
    for x, y in top: f -= bore(x, y)
    bed, z0, z1, zs = (0, -1), -fr_t, 0, -fr_t/2
    A = split(f, bx(0, AX, AY, OY+1, -20, 9), [T_MID, T_END], [], "bar_A", z0, z1, bed, zs)
    B = split(f, bx(-AX, 0, AY, OY+1, -20, 9), [T_END2], [T_MID], "bar_B", z0, z1, bed, zs)
    return A, B

def bore(x, y):
    return cyl(x, y, bore_d/2, -bore_h, 1) + Pos(x, y, -cham/2) * Cone(bore_d/2, bore_d/2+cham, cham)

# ---------------- sides ----------------------------------------------------------
def sides():
    """right side, upper (A) and lower (B) half. Drawn as printed: u = -y, v = z (0..stand), w = OX - x up from the bed."""
    def slab(g, w0, w1): return solidify(g, w0, w1)                        # outline in (u, v)
    def ledge_plate(g, v_top, t):                                           # outline in (u, w), hanging down from v_top
        pl = Plane(origin=(0, v_top, 0), x_dir=(1, 0, 0), z_dir=(0, -1, 0)); out = None
        for q in getattr(g, "geoms", [g]):
            w = lambda c: Wire(Polyline(*list(c.coords)[:-1], close=True).edges())
            s = Part() + extrude(pl * Face(w(q.exterior), [w(h) for h in q.interiors]), t, dir=(0, -1, 0))
            out = s if out is None else out+s
        return out
    us = -split_y
    marks = sorted([s*y for y in long_y for s in (1, -1)])                   # screws on the side
    ends = [-OY+3.6, OY-3.6]
    # web: two chords and a zigzag that lands under the screws
    nodes = sorted(marks + ends + [us]); mem = [rect(-OY, OY, 0, 4.2), rect(-OY, OY, stand-6.2, stand)]
    def bar(p, q, w=strut):
        L = math.dist(p, q); n = (-(q[1]-p[1])/L*w/2, (q[0]-p[0])/L*w/2)
        return Polygon([(p[0]+n[0], p[1]+n[1]), (q[0]+n[0], q[1]+n[1]), (q[0]-n[0], q[1]-n[1]), (p[0]-n[0], p[1]-n[1])])
    lo, hi = 2.0, stand-3.0
    for a, b in zip(nodes, nodes[1:]):
        m = (a+b)/2; mem += [bar((a, hi), (m, lo)), bar((m, lo), (b, hi))]
    mem += [rect(e-3.6, e+3.6, 0, stand) for e in ends]
    s = slab(unary_union(mem).intersection(rect(-OY, OY, 0, stand)), 0, web_t)
    # foot: the 25.4 mm glass contact
    s += bx(-OY, OY, 0, foot_t, 0, foot_w)
    # mesh ledge with pointed windows (45 degree roofs, so they print without bridges)
    keepouts = [(m-5, m+5) for m in marks] + [(us-9.5, us+9.5), (-OY, -AY+3), (AY-3, OY)]
    g = rect(-OY, OY, 0, OX-AX); w0 = OX-AX-bar_out0; h = bar_out0-bar_in; pw = 8.0; u = -AY+4
    while u+pw < AY-3:
        hit = [k for k in keepouts if u < k[1] and u+pw > k[0]]
        if hit: u = max(k[1] for k in hit)+.1; continue
        g = g.difference(Polygon([(u, w0), (u+pw, w0), (u+pw, w0+h-pw/2), (u+pw/2, w0+h), (u, w0+h-pw/2)])); u += pw+rib+.2
    s += ledge_plate(g, stand, ledge_t)
    for e in (1, -1): s += bx(e*(AY-3), e*OY, stand-fr_t, stand, 0, OX-AX)  # corner blocks
    # screw bosses reach down to the bed
    for m in marks+[-CY, CY]:
        s += Pos(m, stand-(bore_h+bore_floor)/2, OX-CX) * Rot(90, 0, 0) * Cylinder(boss_r, bore_h+bore_floor)
        s += bx(m-boss_r, m+boss_r, stand-bore_h-bore_floor, stand, 0, OX-CX)
    # gussets stiffen foot and ledge against the web
    def tri3(pts, m): return extrude(Plane(origin=(m-gus_t/2, 0, 0), x_dir=(0, 1, 0), z_dir=(1, 0, 0)) * poly(pts), gus_t)
    mids = [(a+b)/2 for a, b in zip(nodes, nodes[1:])]
    for m in mids + [-OY+gus_t/2, OY-gus_t/2]:
        s += tri3([(0, 0), (0, foot_w-3), (foot_t, foot_w-3), (20, web_t), (20, 0)], m)
    for m in mids:
        s += tri3([(stand, 0), (stand, 11.5), (stand-ledge_t, 11.5), (stand-ledge_t-9.5, web_t), (stand-ledge_t-9.5, 0)], m)
    # splice blocks: two dovetails that slide together sideways
    s += bx(us-8.5, us+8.5, 0, 11, 0, block) + bx(us-8.5, us+8.5, stand-11, stand, 0, block)
    tails = [Tail((us, v), (1, 0), dv_neck, dv_head, dv_len) for v in (5.5, stand-5.5)]
    def half(keep, tongue, name):
        p = s & keep
        if tongue:
            for t in tails: p += t.tongue(0, block) + t.ridge(block/2)
        else:
            p -= bx(us-1, us+fit, -1, 90, -1, 90)
            for t in tails: p -= t.socket(0, block, (0, 1)) + t.ridge(block/2, grow=.12)
        return one(p, name)
    A = half(bx(-OY-1, us, -1, 90, -1, 90), True, "side_A")                  # u < us  is the upper half (y > split_y)
    B = half(bx(us, OY+1, -1, 90, -1, 90), False, "side_B")
    # to assembly pose (mesh ledge at 0), then bores and the sockets for the top / bottom bars
    M = Location(Plane(origin=(OX, 0, -stand), x_dir=(0, -1, 0), z_dir=(-1, 0, 0)))
    out = []
    for p, sy, name in ((A, 1, "side_A"), (B, -1, "side_B")):
        p = M * p
        for m in long_y+(CY,): p -= bore(CX, sy*m)
        t = Tail((AX, sy*(AY+dv_off)), (1, 0), dv_neck, dv_head, dv_len)
        p -= bx(AX-1, AX+fit, sy*(AY-fit), sy*(OY+1), -20, 9)
        p -= t.socket(-fr_t, 0, (0, -1)); p -= t.ridge(-fr_t/2, grow=.12)
        out.append(one(p, name))
    return out

# ---------------- edge-guard trim ----------------------------------------------
T_TRIM_LONG  = Tail((AX+6.3, jy), (0, 1), dv_neck, dv_head, dv_len)          # strip -> corner, right side, upper
T_TRIM_LONG2 = Tail((AX+6.3, -jy), (0, -1), dv_neck, dv_head, dv_len)
T_TRIM_SHORT = Tail((jx, AY+6.3), (1, 0), dv_neck, dv_head, dv_len)
T_TRIM_SHORT2 = Tail((-jx, AY+6.3), (-1, 0), dv_neck, dv_head, dv_len)

def trim_ring():
    joint = []
    for sx in (1, -1):
        for sy in (1, -1):
            joint += [rect(sx*AX, sx*(AX+lip_off), sy*jy-8.5, sy*jy+8.5), rect(sx*jx-8.5, sx*jx+8.5, sy*AY, sy*(AY+lip_off))]
    joint = unary_union(joint)
    ties = [Polygon([(sx*(AX+a), sy*(AY+b)) for a, b in ((1.4, 2.6), (2.6, 1.4), (8.1, 6.9), (6.9, 8.1))]) for sx in (1, -1) for sy in (1, -1)]
    sk = unary_union([ring(0, 2.4), ring(6.8, lip_off), joint] + lacing(2.4, 6.8, 11.0) + ties)
    t = solidify(sk, pocket, tr_t)
    thin = solidify(ring(2.4, pocket_off).difference(joint), pocket-.1, tr_t-cover_t)      # thinner cover between screws
    for x, y in SCREWS:
        t += cyl(x, y, boss_r, pocket, tr_t); thin -= cyl(x, y, boss_r, pocket-1, tr_t)
    t -= thin
    lip = solidify(ring(pocket_off, lip_off), 0, pocket+.2)
    inside = solidify(frame_box(pocket_off), -1, tr_t+1)
    for x, y in SCREWS: lip += cyl(x, y, boss_r, 0, pocket+.2) - inside
    t += lip
    t += solidify(ring(.4, .4+pinch_w), pocket-pinch_h, pocket+.2)
    for x, y in SCREWS: t -= cyl(x, y, tr_clear/2, -1, tr_t+1)
    return t

def trim_parts():
    """corner (upper right), long strip (right), short strip (top)"""
    T = trim_ring(); z0, z1 = pocket, tr_t; bed = (tr_t, -1); b = 40
    corner = split(T, bx(0, AX+b, 0, AY+b, -5, 9) - bx(0, AX-1, 0, AY-1, -5, 9) - bx(0, jx, AY-2, AY+b, -5, 9) - bx(AX-2, AX+b, 0, jy, -5, 9),
                   [], [T_TRIM_LONG, T_TRIM_SHORT], "trim_corner", z0, z1, bed, None)
    lng = split(T, bx(AX-1, AX+b, -jy, jy, -5, 9), [T_TRIM_LONG, T_TRIM_LONG2], [], "trim_long", z0, z1, bed, None)
    sht = split(T, bx(-jx, jx, AY-1, AY+b, -5, 9), [T_TRIM_SHORT, T_TRIM_SHORT2], [], "trim_short", z0, z1, bed, None)
    return corner, lng, sht

# ---------------- library ------------------------------------------------------------
NAMES = ["S1_side_A", "S2_side_B", "B1_bar_A", "B2_bar_B", "T1_trim_corner_A", "T2_trim_corner_B", "T3_trim_long", "T4_trim_short"]
QTY = {n: 2 for n in NAMES}         # every part is used twice: as drawn, and turned half a turn about z

def build():
    """every part in its assembly pose, mesh ledge at z = 0"""
    co, lo, sh = trim_parts()
    return dict(zip(NAMES, [*sides(), *bars(), co, one(mirror(co, Plane.YZ), "corner_B"), lo, sh]))

def print_pose(name, s):
    s = {"S": Plane(origin=(0, 0, 0), x_dir=(0, -1, 0), z_dir=(-1, 0, 0)).location.inverse(), "B": Rot(180, 0, 0), "T": Rot(180, 0, 0)}[name[0]] * s
    b = s.bounding_box()
    return Pos(-b.center().X, -b.center().Y, -b.min.Z) * s

if __name__ == "__main__":
    out = pathlib.Path(sys.argv[1] if len(sys.argv) > 1 else "..")
    for d in ("stl", "step", "cad"): (out/d).mkdir(parents=True, exist_ok=True)
    info = {}
    for n, s in build().items():
        p = print_pose(n, s); b = p.bounding_box().size
        assert max(b.X, b.Y, b.Z) <= 220, (n, b)
        export_stl(p, str(out/"stl"/f"{n}.stl"), tolerance=.0008, angular_tolerance=.1)
        export_step(p, str(out/"step"/f"{n}.step"))
        info[n] = dict(qty=QTY[n], size_mm=[round(v, 2) for v in (b.X, b.Y, b.Z)], solid_cm3=round(p.volume/1000, 3))
        print(f"{n:20s} x{QTY[n]}  {b.X:6.1f} x {b.Y:6.1f} x {b.Z:5.1f}  {p.volume/1000:6.2f} cm3", flush=True)
    tot = sum(v["solid_cm3"]*v["qty"] for v in info.values())
    print(f"one set: {tot:.1f} cm3 solid = {tot*1.27:.0f} g PETG / {tot*1.24:.0f} g PLA at 100 % fill")
    (out/"cad"/"geometry.json").write_text(json.dumps(info, indent=1))
