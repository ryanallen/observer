"""A deep-sea anglerfish (a female Melanocetus, the humpback angler) for the bay's dive: built, textured, rigged and
keyed by script. Swims across the screen as the lamp descends (bay.js, console 3).

Run: blender -b -P models/src/build_anglerfish.py -- [clay|all]
  clay: the grey clay and its renders only
  all : clay, textures (Cycles bake), rig, weights, actions, renders, export models/anglerfish.glb (unquantized),
        then node models/src/anglerfish_glb_tracks.js and gltfpack to models/web/anglerfish.glb
Units: metres, Blender Z up. The fish faces -X (glTF -X too); its back is +Z; origin at the head bone's root.

Anatomy (Melanocetus johnsonii): a big round head and a short body tapering to a narrow peduncle; an enormous oblique
mouth, the lower jaw a separate hinged scoop that juts past the snout, both jaws set with long fang-like needle teeth
(the lower ones stand up outside the upper lip when it is shut); small eyes high above the gape; the illicium (the
first dorsal spine) rising from the snout and arching forward, the esca (the glowing bulb) hanging in front of the
mouth; small round pectoral fans behind the head; a short soft dorsal and anal fin far back; a rounded caudal fan.
Skin: velvety black-brown, loose and wrinkled.
"""
import json
import math
import random
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Quaternion, Vector

V = Vector
ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "preview" / "anglerfish"
OUT.mkdir(parents=True, exist_ok=True)
STAGE = (sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else "all")
FPS = 30
lines = []
random.seed(7)


def say(s):
    print("ANGLER:", s)
    lines.append(s)


bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
sc.render.fps = FPS

# ----------------------------------------------------------------- profiles
# x (head -X to tail +X): top of the back, the widest level (the lip line in front of the hinge), the underside
# (in front of the hinge: the palate, arching UP into the head - the roof of the mouth), the half-width.
BODY = [
    (-0.165, 0.030, 0.022, 0.026, 0.012),
    (-0.150, 0.060, 0.012, 0.030, 0.040),
    (-0.125, 0.086, -0.004, 0.030, 0.062),
    (-0.100, 0.101, -0.021, 0.024, 0.075),
    (-0.075, 0.107, -0.039, 0.010, 0.083),
    (-0.058, 0.107, -0.049, -0.050, 0.086),
    (-0.045, 0.105, -0.042, -0.094, 0.086),
    (-0.020, 0.098, -0.022, -0.096, 0.081),
    (0.010, 0.085, -0.010, -0.086, 0.068),
    (0.040, 0.067, -0.004, -0.065, 0.051),
    (0.070, 0.047, 0.000, -0.044, 0.035),
    (0.100, 0.031, 0.002, -0.027, 0.021),
    (0.125, 0.021, 0.002, -0.017, 0.012),
    (0.137, 0.017, 0.002, -0.013, 0.008),
]
# the lower jaw: x, rim height (meets the upper lip), the chin's underside, half-width of the rim
JAW = [
    (-0.192, 0.044, 0.026, 0.006),
    (-0.182, 0.036, 0.006, 0.015),
    (-0.167, 0.025, -0.022, 0.029),
    (-0.150, 0.012, -0.048, 0.046),
    (-0.125, -0.005, -0.075, 0.066),
    (-0.100, -0.022, -0.090, 0.078),
    (-0.075, -0.040, -0.098, 0.086),
    (-0.057, -0.050, -0.100, 0.089),
    (-0.044, -0.046, -0.097, 0.088),
]
HINGE = V((-0.050, 0.0, -0.044))   # the jaw joint (quadrate), behind and below the eye


def hermite(rows, x, col):
    xs = [r[0] for r in rows]
    if x <= xs[0]:
        return rows[0][col]
    if x >= xs[-1]:
        return rows[-1][col]
    i = max(j for j in range(len(xs) - 1) if xs[j] <= x)
    x0, x1 = xs[i], xs[i + 1]
    p0, p1 = rows[i][col], rows[i + 1][col]

    def tan(k):
        a, b = max(0, k - 1), min(len(xs) - 1, k + 1)
        return (rows[b][col] - rows[a][col]) / (xs[b] - xs[a])

    h = x1 - x0
    t = (x - x0) / h
    m0, m1 = tan(i) * h, tan(i + 1) * h
    t2, t3 = t * t, t * t * t
    return (2 * t3 - 3 * t2 + 1) * p0 + (t3 - 2 * t2 + t) * m0 + (-2 * t3 + 3 * t2) * p1 + (t3 - t2) * m1


def prof(x):
    return tuple(hermite(BODY, x, c) for c in (1, 2, 3, 4))


def spow(v, e):
    return math.copysign(abs(v) ** e, v)


NR = 72          # ring points round the body


def body_ring(x):
    top, mid, low, w = prof(x)
    pts = []
    for k in range(NR):
        th = 2 * math.pi * k / NR
        c, s = math.cos(th), math.sin(th)
        y = w * spow(c, 2 / 2.3)
        if s >= 0:
            z = mid + (top - mid) * abs(s) ** (2 / 2.2)
        else:
            z = mid + (low - mid) * abs(s) ** (2 / 2.1)
        pts.append((x, y, z))
    return pts


def surf_y(x, z):
    """the body's half-width at height z, on its upper half"""
    top, mid, low, w = prof(x)
    if z <= mid:
        return w
    s = min(1, (z - mid) / (top - mid)) ** (2.2 / 2)
    c = math.sqrt(max(0, 1 - s * s))
    return w * c ** (2 / 2.3)


def mk(name, verts, faces, part, mats=None, smooth=True):
    me = bpy.data.meshes.new(name)
    me.from_pydata([V(v) for v in verts], [], faces)
    me.update()
    ob = bpy.data.objects.new(name, me)
    sc.collection.objects.link(ob)
    for p in me.polygons:
        p.use_smooth = smooth
    for m_ in CLAY:
        me.materials.append(m_)
    if mats:
        for i, m in enumerate(mats):
            me.polygons[i].material_index = m
    at = me.attributes.new("part", "INT", "POINT")
    for i in range(len(me.vertices)):
        at.data[i].value = part
    return ob


# ----------------------------------------------------------------- materials
def mat(name, col, rough=0.5, emit=None, strength=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    p = m.node_tree.nodes["Principled BSDF"]
    p.inputs["Base Color"].default_value = (*col, 1)
    p.inputs["Roughness"].default_value = rough
    if emit:
        p.inputs["Emission Color"].default_value = (*emit, 1)
        p.inputs["Emission Strength"].default_value = strength
    return m


CLAY = [mat("skin", (.55, .55, .55), .6), mat("mouth", (.30, .22, .22), .6), mat("teeth", (.85, .85, .80), .4),
        mat("eye", (.08, .08, .09), .2), mat("esca", (.6, .95, .85), .4, (.35, 1.0, .85), 4.0)]


PART = {"body": 0, "jaw": 1, "tooth_up": 2, "tooth_low": 3, "eye": 4, "illicium": 5, "esca": 6, "pec_L": 7, "pec_R": 8,
        "dorsal": 9, "anal": 10, "caudal": 11}
M_SKIN, M_MOUTH, M_TEETH, M_EYE, M_ESCA = 0, 1, 2, 3, 4


def loft(rings, cap0, cap1, mat_of=None):
    """rings: list of equal-length closed point loops; caps: points closing the ends (None to leave open)"""
    n = len(rings[0])
    verts = [p for r in rings for p in r]
    faces, mats = [], []
    for i in range(len(rings) - 1):
        for k in range(n):
            a, b = i * n + k, i * n + (k + 1) % n
            faces.append((a, b, b + n, a + n))
            mats.append(mat_of(i, k) if mat_of else M_SKIN)
    if cap0 is not None:
        c = len(verts)
        verts.append(cap0)
        for k in range(n):
            faces.append((c, (k + 1) % n, k))
            mats.append(M_SKIN)
    if cap1 is not None:
        c = len(verts)
        verts.append(cap1)
        o = (len(rings) - 1) * n
        for k in range(n):
            faces.append((c, o + k, o + (k + 1) % n))
            mats.append(M_SKIN)
    return verts, faces, mats


# ----------------------------------------------------------------- body
X0, X1 = BODY[0][0], BODY[-1][0]
NS = 66
xs = [X0 + (X1 - X0) * (0.5 - 0.5 * math.cos(math.pi * i / (NS - 1))) ** 0.9 for i in range(NS)]
rings = [body_ring(x) for x in xs]


def body_mat(i, k):
    x = (xs[i] + xs[i + 1]) / 2
    top, mid, low, w = prof(x)
    th = 2 * math.pi * (k + .5) / NR
    return M_MOUTH if (math.sin(th) < 0 and low > mid + 0.004) else M_SKIN


v, f, m = loft(rings, (X0 - 0.004, 0, 0.026), (X1 + 0.004, 0, 0.002), body_mat)
body = mk("body", v, f, PART["body"], m)

# ----------------------------------------------------------------- lower jaw: a thick U-shaped scoop
NJ = 30
TJ = 0.006


def jaw_ring(x):
    rim, bot, w = (hermite(JAW, x, c) for c in (1, 2, 3))
    out, inn = [], []
    for k in range(NJ + 1):
        ph = math.pi * k / NJ
        c, s = math.cos(ph), math.sin(ph)
        out.append((x, w * spow(c, 2 / 2.4), rim - (rim - bot) * s ** (2 / 2.2)))
        wi, bi = max(0.001, w - TJ), min(rim - 0.002, bot + TJ)
        inn.append((x, wi * spow(c, 2 / 2.4), rim - (rim - bi) * s ** (2 / 2.2)))
    return out + inn[::-1]


JX0, JX1 = JAW[0][0], JAW[-1][0]
NSJ = 40
jxs = [JX0 + (JX1 - JX0) * (0.5 - 0.5 * math.cos(math.pi * i / (NSJ - 1))) for i in range(NSJ)]
jr = [jaw_ring(x) for x in jxs]
NJR = len(jr[0])


def jaw_mat(i, k):
    return M_MOUTH if NJ + 1 <= k < 2 * NJ + 1 else M_SKIN


v, f, m = loft(jr, (JX0 - 0.003, 0, 0.040), (JX1 + 0.002, 0, -0.070), jaw_mat)
jaw = mk("jaw", v, f, PART["jaw"], m)

# ----------------------------------------------------------------- teeth: long curved needles


def tooth(base, d, length, r0, curl, sides=6, segs=5):
    """a needle from base along unit d, curving by curl (a vector added along its length)"""
    pts = []
    for j in range(segs + 1):
        t = j / segs
        p = V(base) + V(d) * length * t + V(curl) * length * t * t
        pts.append((p, r0 * (1 - t) ** 1.1 + 0.00015))
    verts, faces = [], []
    for j, (p, r) in enumerate(pts):
        dd = (pts[min(j + 1, segs)][0] - pts[max(j - 1, 0)][0]).normalized()
        a = dd.orthogonal().normalized()
        b = dd.cross(a)
        for k in range(sides):
            th = 2 * math.pi * k / sides
            verts.append(p + (a * math.cos(th) + b * math.sin(th)) * r)
    for j in range(segs):
        for k in range(sides):
            a0, a1 = j * sides + k, j * sides + (k + 1) % sides
            faces.append((a0, a1, a1 + sides, a0 + sides))
    tip = len(verts)
    verts.append(pts[-1][0] + (pts[-1][0] - pts[-2][0]).normalized() * 0.0008)
    for k in range(sides):
        faces.append((tip, (segs) * sides + (k + 1) % sides, segs * sides + k)[::-1])
    cap = len(verts)
    verts.append(pts[0][0] - V(d) * 0.001)
    for k in range(sides):
        faces.append((cap, (k + 1) % sides, k))
    return verts, faces


def gather(parts):
    V_, F_ = [], []
    for vv, ff in parts:
        o = len(V_)
        V_ += vv
        F_ += [tuple(i + o for i in fc) for fc in ff]
    return V_, F_


up = []
UPX = [-0.161, -0.154, -0.146, -0.138, -0.129, -0.120, -0.111, -0.102, -0.093, -0.084, -0.075, -0.067]
UPL = [0.022, 0.012, 0.026, 0.014, 0.024, 0.011, 0.019, 0.010, 0.015, 0.009, 0.010, 0.006]
for sd in (1, -1):
    for x, L in zip(UPX, UPL):
        top, mid, low, w = prof(x)
        y = sd * w * 0.93
        z = mid + 0.0015
        d = V((-0.25, -sd * 0.30, -1)).normalized()
        L *= random.uniform(.85, 1.15)
        up.append(tooth((x, y, z), d, L, 0.0010 + L * 0.035, V((0.35, -sd * 0.15, 0))))
for y in (0.004, -0.004):
    up.append(tooth((-0.164, y, 0.022), V((-0.35, 0, -1)).normalized(), 0.013, 0.0012, V((0.4, 0, 0))))
v, f = gather(up)
teeth_up = mk("teeth_up", v, f, PART["tooth_up"], [M_TEETH] * len(f))

low = []
LOX = [-0.186, -0.179, -0.171, -0.162, -0.152, -0.141, -0.130, -0.118, -0.106, -0.094, -0.082, -0.070]
LOL = [0.034, 0.020, 0.031, 0.016, 0.028, 0.013, 0.022, 0.011, 0.016, 0.009, 0.010, 0.006]
for sd in (1, -1):
    for x, L in zip(LOX, LOL):
        rim, bot, w = (hermite(JAW, x, c) for c in (1, 2, 3))
        y = sd * (w - TJ * 0.45)
        d = V((-0.22, sd * 0.30, 1)).normalized()
        L *= random.uniform(.85, 1.15)
        low.append(tooth((x, y, rim - 0.001), d, L, 0.0012 + L * 0.03, V((0.45, -sd * 0.30, 0))))
v, f = gather(low)
teeth_low = mk("teeth_low", v, f, PART["tooth_low"], [M_TEETH] * len(f))

# ----------------------------------------------------------------- eyes: small, high above the gape
EYE_X, EYE_Z, EYE_R = -0.106, 0.036, 0.0062
eyes = []
for sd in (1, -1):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=16, v_segments=10, radius=EYE_R)
    y = sd * (surf_y(EYE_X, EYE_Z) - EYE_R * 0.45)
    bmesh.ops.translate(bm, verts=bm.verts, vec=(EYE_X, y, EYE_Z))
    eyes.append(([v.co.copy() for v in bm.verts], [tuple(v.index for v in fc.verts) for fc in bm.faces]))
    bm.free()
v, f = gather(eyes)
eye = mk("eyes", v, f, PART["eye"], [M_EYE] * len(f))

# ----------------------------------------------------------------- the illicium (the rod) and the esca (the lure)
ROD = [V((-0.138, 0, 0.070)), V((-0.142, 0, 0.105)), V((-0.152, 0, 0.135)), V((-0.170, 0, 0.152)),
       V((-0.192, 0, 0.152)), V((-0.206, 0, 0.140))]


def bez(pts, t):
    p = list(pts)
    while len(p) > 1:
        p = [a.lerp(b, t) for a, b in zip(p, p[1:])]
    return p[0]


ROD_N = 24
rod_pts = [bez(ROD, i / ROD_N) for i in range(ROD_N + 1)]
rverts, rfaces, SIDES = [], [], 8
for j, p in enumerate(rod_pts):
    t = j / ROD_N
    r = 0.0026 * (1 - t) + 0.0012 * t
    dd = (rod_pts[min(j + 1, ROD_N)] - rod_pts[max(j - 1, 0)]).normalized()
    a = V((0, 1, 0))
    b = dd.cross(a).normalized()
    for k in range(SIDES):
        th = 2 * math.pi * k / SIDES
        rverts.append(p + (a * math.cos(th) + b * math.sin(th)) * r)
for j in range(ROD_N):
    for k in range(SIDES):
        a0, a1 = j * SIDES + k, j * SIDES + (k + 1) % SIDES
        rfaces.append((a0, a1, a1 + SIDES, a0 + SIDES))
c = len(rverts)
rverts.append(rod_pts[0] + V((0, 0, -0.004)))
for k in range(SIDES):
    rfaces.append((c, (k + 1) % SIDES, k))
illicium = mk("illicium", rverts, rfaces, PART["illicium"], [M_SKIN] * len(rfaces))
ESCA_C = rod_pts[-1] + (rod_pts[-1] - rod_pts[-2]).normalized() * 0.008
bm = bmesh.new()
bmesh.ops.create_uvsphere(bm, u_segments=18, v_segments=12, radius=0.0085)
for vt in bm.verts:                                   # a pear-shaped bulb, with a darker stalk collar
    vt.co.z *= 1.15
    vt.co.x *= 0.95
bmesh.ops.translate(bm, verts=bm.verts, vec=ESCA_C)
ev = [vt.co.copy() for vt in bm.verts]
ef = [tuple(vt.index for vt in fc.verts) for fc in bm.faces]
bm.free()
# filaments trailing from the bulb
fil = []
for k in range(5):
    a = 2 * math.pi * k / 5 + 0.4
    base = ESCA_C + V((math.cos(a) * 0.005, math.sin(a) * 0.005, -0.008))
    d = V((math.cos(a) * 0.3, math.sin(a) * 0.3, -1)).normalized()
    fil.append(tooth(base, d, random.uniform(0.008, 0.016), 0.0007, V((0.3, 0, 0.2)), sides=4, segs=4))
fv, ff = gather([(ev, ef)] + fil)
esca = mk("esca", fv, ff, PART["esca"], [M_ESCA] * len(ef) + [M_SKIN] * (len(ff) - len(ef)))

# ----------------------------------------------------------------- fins: soft rays, ragged membranes


def fin(name, part, base_a, base_b, tip_of, rays, nv=7, nu=None, corr=0.0007, tears=0.10, normal=None):
    nu = nu or rays * 4 + 1
    verts, faces = [], []
    for i in range(nu):
        s = i / (nu - 1)
        b = base_a.lerp(base_b, s)
        tip = tip_of(s)
        rs = s * (rays - 1)
        between = abs(math.sin(math.pi * rs))          # 0 on a ray, 1 midway between rays
        rag = 1 - tears * between ** 0.8 * random.uniform(0.5, 1.0)
        t_end = b.lerp(tip, rag)
        for j in range(nv):
            t = j / (nv - 1)
            p = b.lerp(t_end, t)
            if normal is not None:
                p = p + normal * corr * math.cos(2 * math.pi * rs) * t
            verts.append(p)
    for i in range(nu - 1):
        for j in range(nv - 1):
            a = i * nv + j
            faces.append((a, a + nv, a + nv + 1, a + 1))
    ob = mk(name, verts, faces, part, [M_SKIN] * len(faces))
    ray = ob.data.attributes.new("ray", "FLOAT", "POINT")
    for i in range(nu):
        rs = i / (nu - 1) * (rays - 1)
        for j in range(nv):
            ray.data[i * nv + j].value = math.cos(2 * math.pi * rs) * 0.5 + 0.5
    return ob


fins = []
PEC_X, PEC_Z = -0.012, -0.036
for sd, nm in ((1, "pec_L"), (-1, "pec_R")):
    y0 = sd * (prof(PEC_X)[3] * 0.93)
    ba = V((PEC_X - 0.004, y0, PEC_Z + 0.012))
    bb = V((PEC_X + 0.004, y0, PEC_Z - 0.012))
    cen = (ba + bb) / 2

    def tip_of(s, cen=cen, sd=sd):
        a = math.radians(-70 + 140 * s)              # a rounded fan, spread up-back to down-back
        d = V((math.cos(a) * 0.80 + 0.35, sd * 0.45, math.sin(a) * 0.9)).normalized()
        return cen + d * 0.036 * (0.85 + 0.15 * math.sin(math.pi * s))

    fins.append(fin(nm, PART[nm], ba, bb, tip_of, rays=14, normal=V((0, sd, 0))))
# dorsal: soft rays far back on the top of the back
da, db = V((0.055, 0, prof(0.055)[0] - 0.002)), V((0.112, 0, prof(0.112)[0] - 0.002))
fins.append(fin("dorsal", PART["dorsal"], da, db,
                lambda s: da.lerp(db, s) + V((0.020, 0, 0.026 - 0.010 * s)), rays=13, normal=V((0, 1, 0))))
aa, ab = V((0.070, 0, prof(0.070)[2] + 0.002)), V((0.114, 0, prof(0.114)[2] + 0.002))
fins.append(fin("anal", PART["anal"], aa, ab,
                lambda s: aa.lerp(ab, s) + V((0.018, 0, -0.020 + 0.006 * s)), rays=4, nu=21, normal=V((0, 1, 0))))
ca, cb = V((0.128, 0, 0.022)), V((0.128, 0, -0.018))


def caudal_tip(s):
    a = math.radians(48 - 96 * s)
    return V((0.133, 0, 0.002)) + V((math.cos(a), 0, math.sin(a) * 1.05)) * 0.070


fins.append(fin("caudal", PART["caudal"], ca, cb, caudal_tip, rays=9, nv=9, tears=0.12, normal=V((0, 1, 0))))

# ----------------------------------------------------------------- join into one mesh
parts = [body, jaw, teeth_up, teeth_low, eye, illicium, esca] + fins
bpy.ops.object.select_all(action="DESELECT")
for o in parts:
    o.select_set(True)
bpy.context.view_layer.objects.active = body
bpy.ops.object.join()
fish = body
fish.name = fish.data.name = "anglerfish"
me = fish.data
tris = sum(len(p.vertices) - 2 for p in me.polygons)
bb = [min(v.co[i] for v in me.vertices) for i in range(3)], [max(v.co[i] for v in me.vertices) for i in range(3)]
DIMS = {"min": list(bb[0]), "max": list(bb[1]), "hinge": list(HINGE), "eye": [EYE_X, EYE_Z], "esca": list(ESCA_C),
        "rod_base": list(ROD[0])}
L_ = bb[1][0] - bb[0][0]
say(f"clay: {len(me.vertices)} verts, {tris} tris; length {L_ * 1000:.0f} mm (chin tip to tail fan), "
    f"height {(bb[1][2] - bb[0][2]) * 1000:.0f} mm (chin to lure top), width {(bb[1][1] - bb[0][1]) * 1000:.0f} mm "
    f"(pectoral tips)")
say(f"body {(X1 - X0) * 1000:.0f} mm snout to peduncle, head depth {(prof(-0.07)[0] - hermite(JAW, -0.07, 2)) * 1000:.0f} mm, "
    f"gape {(HINGE.x - JAW[0][0]) * 1000:.0f} mm chin to hinge; {len(UPX) * 2 + 2} upper and {len(LOX) * 2} lower teeth "
    f"up to {max(LOL) * 1000:.0f} mm; eyes {EYE_R * 2000:.0f} mm; rod {sum((b - a).length for a, b in zip(rod_pts, rod_pts[1:])) * 1000:.0f} mm, "
    f"bulb {0.0085 * 2000:.0f} mm")



# ----------------------------------------------------------------- render helpers
def setup_render():
    sc.render.engine = "BLENDER_EEVEE"
    sc.view_settings.view_transform = "Standard"
    sc.render.resolution_x, sc.render.resolution_y = 1200, 800
    sc.render.film_transparent = False
    w = bpy.data.worlds.new("w")
    w.use_nodes = True
    w.node_tree.nodes["Background"].inputs[0].default_value = (.20, .21, .22, 1)
    w.node_tree.nodes["Background"].inputs[1].default_value = 0.35
    sc.world = w
    for nm, loc, en in (("key", (-.5, -.7, .6), 7), ("fill", (.6, -.4, .1), 2.5), ("rim", (.3, .8, .5), 5),
                        ("under", (0, -.2, -.6), 1.2)):
        ld = bpy.data.lights.new(nm, "AREA")
        ld.energy, ld.size = en, .6
        lo = bpy.data.objects.new(nm, ld)
        sc.collection.objects.link(lo)
        lo.location = loc
        lo.rotation_euler = (V((0, 0, 0)) - V(loc)).to_track_quat("-Z", "Y").to_euler()
    cd = bpy.data.cameras.new("cam")
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    sc.camera = cam
    return cam


cam = setup_render()
CEN = V((-0.01, 0, 0.03))


def shot(name, d, dist=0.75, cen=CEN, lens=50, ortho=None):
    cam.data.type = "ORTHO" if ortho else "PERSP"
    if ortho:
        cam.data.ortho_scale = ortho
    cam.data.lens = lens
    cam.location = V(cen) + V(d).normalized() * dist
    cam.rotation_euler = (V(cen) - cam.location).to_track_quat("-Z", "Y").to_euler()
    sc.render.filepath = str(OUT / f"{name}.png")
    bpy.ops.render.render(write_still=True)


VIEWS = {"quarter": (-.8, -.75, .45), "side": (0, -1, 0.0001), "front": (-1, -.12, .1), "top": (0.0001, 0, 1),
         "under": (-.5, -.6, -.6), "back": (.8, .7, .35)}


def clay_shots(prefix):
    for vn, d in VIEWS.items():
        shot(f"{prefix}_{vn}", d)
    # measured: orthographic side and top, 0.5 m across
    shot(f"{prefix}_dim_side", (0, -1, 0.0001), 1.0, V((0.0, 0, 0.03)), ortho=0.5)
    shot(f"{prefix}_dim_top", (0.0001, 0, 1), 1.0, V((0.0, 0, 0.03)), ortho=0.5)
    shot(f"{prefix}_mouth", (-1, -.35, -.05), 0.45, V((-0.13, 0, 0.0)))


if STAGE == "clay":
    # a 135 mm pen below the fish for scale
    bpy.ops.mesh.primitive_cylinder_add(radius=.0065, depth=.135, vertices=16, location=(0.0, 0, -0.14),
                                        rotation=(0, math.radians(90), 0))
    pen = bpy.context.object
    pen.data.materials.append(mat("pen", (.03, .03, .04), .3))
    clay_shots("clay")
    json.dump({"lines": lines, "dims": DIMS}, open(OUT / "clay_stats.json", "w"), indent=1)
    bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "src" / "anglerfish_clay.blend"))
    sys.exit(0)

# ================================================================= textures: a procedural skin, baked (Cycles)
bpy.context.view_layer.objects.active = fish
fish.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
bpy.ops.mesh.select_all(action="SELECT")
bpy.ops.uv.smart_project(angle_limit=math.radians(60), island_margin=0.006, area_weight=0.0, scale_to_bounds=True)
bpy.ops.object.mode_set(mode="OBJECT")
TEX = 1024
img_c = bpy.data.images.new("anglerfish_color", TEX, TEX)
img_n = bpy.data.images.new("anglerfish_normal", TEX, TEX, is_data=True)
img_n.colorspace_settings.name = "Non-Color"

skin = me.materials[M_SKIN]
nt = skin.node_tree
N = nt.nodes
Lk = nt.links.new
P = N["Principled BSDF"]
tc = N.new("ShaderNodeTexCoord")


def noise(scale, detail=4, rough=.55, dist=0.0):
    n = N.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value = scale
    n.inputs["Detail"].default_value = detail
    n.inputs["Roughness"].default_value = rough
    n.inputs["Distortion"].default_value = dist
    Lk(tc.outputs["Object"], n.inputs["Vector"])
    return n


def math_(op, a, b=None, clamp=False):
    m = N.new("ShaderNodeMath")
    m.operation = op
    m.use_clamp = clamp
    for i, x in enumerate((a, b)):
        if x is None:
            continue
        if isinstance(x, (int, float)):
            m.inputs[i].default_value = x
        else:
            Lk(x, m.inputs[i])
    return m.outputs[0]


mott = noise(16, 6, .6)
wave = N.new("ShaderNodeTexWave")
wave.wave_type = "BANDS"
wave.bands_direction = "Z"
wave.inputs["Scale"].default_value = 18
wave.inputs["Distortion"].default_value = 14
wave.inputs["Detail"].default_value = 5
wave.inputs["Detail Scale"].default_value = 1.6
Lk(tc.outputs["Object"], wave.inputs["Vector"])
vor = N.new("ShaderNodeTexVoronoi")
vor.feature = "DISTANCE_TO_EDGE"
vor.inputs["Scale"].default_value = 55
Lk(tc.outputs["Object"], vor.inputs["Vector"])
fine = noise(520, 3, .5)
crease = math_("MINIMUM", math_("MULTIPLY", vor.outputs["Distance"], 9.0), 1.0)      # 0 in a crease, 1 off it
fold = math_("POWER", wave.outputs["Fac"], 0.7)
fold2 = noise(38, 5, .55, 2.5)
height = math_("ADD", math_("MULTIPLY", fold, 0.50), math_("ADD", math_("MULTIPLY", crease, 0.06), math_("ADD", math_("MULTIPLY", fold2.outputs["Fac"], 0.35), math_("MULTIPLY", fine.outputs["Fac"], 0.10))))
bump = N.new("ShaderNodeBump")
bump.inputs["Strength"].default_value = 0.7
bump.inputs["Distance"].default_value = 0.0012
Lk(height, bump.inputs["Height"])
Lk(bump.outputs["Normal"], P.inputs["Normal"])
ramp = N.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[0].color = 0.30, (0.010, 0.008, 0.007, 1)
ramp.color_ramp.elements[1].position, ramp.color_ramp.elements[1].color = 0.75, (0.050, 0.034, 0.026, 1)
Lk(mott.outputs["Fac"], ramp.inputs["Fac"])
# the folds' ridges catch a little brown, the creases go black
shade = math_("ADD", 0.70, math_("MULTIPLY", math_("MULTIPLY", fold, math_("ADD", 0.6, math_("MULTIPLY", crease, 0.4))), 0.45))
col = N.new("ShaderNodeVectorMath")
col.operation = "SCALE"
Lk(ramp.outputs["Color"], col.inputs[0])
Lk(shade, col.inputs["Scale"])
# fins: the rays a little paler than the membranes between them
ray = N.new("ShaderNodeAttribute")
ray.attribute_name = "ray"
raycol = N.new("ShaderNodeVectorMath")
raycol.operation = "SCALE"
raycol.inputs[0].default_value = (0.05, 0.036, 0.028)
Lk(math_("POWER", ray.outputs["Fac"], 6.0), raycol.inputs["Scale"])
col2 = N.new("ShaderNodeVectorMath")
col2.operation = "ADD"
Lk(col.outputs[0], col2.inputs[0])
Lk(raycol.outputs[0], col2.inputs[1])
Lk(col2.outputs[0], P.inputs["Base Color"])
P.inputs["Roughness"].default_value = 0.5

# the other materials as they will be on the page
mo = me.materials[M_MOUTH].node_tree.nodes["Principled BSDF"]
mo.inputs["Base Color"].default_value = (0.045, 0.012, 0.014, 1)
mo.inputs["Roughness"].default_value = 0.3
te = me.materials[M_TEETH].node_tree.nodes["Principled BSDF"]
te.inputs["Base Color"].default_value = (0.50, 0.48, 0.40, 1)
te.inputs["Roughness"].default_value = 0.25
ey = me.materials[M_EYE].node_tree.nodes["Principled BSDF"]
ey.inputs["Base Color"].default_value = (0.012, 0.014, 0.016, 1)
ey.inputs["Roughness"].default_value = 0.06
es = me.materials[M_ESCA].node_tree.nodes["Principled BSDF"]
es.inputs["Base Color"].default_value = (0.30, 0.62, 0.58, 1)
es.inputs["Emission Color"].default_value = (0.30, 1.0, 0.82, 1)
es.inputs["Emission Strength"].default_value = 1.4

# bake into the atlas (every material gets the target node; only the skin keeps it)
sc.render.engine = "CYCLES"
sc.cycles.device = "CPU"
sc.cycles.samples = 8
targets = []
for m in me.materials:
    t = m.node_tree.nodes.new("ShaderNodeTexImage")
    t.image = img_c
    m.node_tree.nodes.active = t
    targets.append((m, t))
sc.render.bake.margin = 6
bpy.ops.object.select_all(action="DESELECT")
fish.select_set(True)
bpy.context.view_layer.objects.active = fish
bpy.ops.object.bake(type="DIFFUSE", pass_filter={"COLOR"}, margin=6)
for m, t in targets:
    t.image = img_n
bpy.ops.object.bake(type="NORMAL", normal_space="TANGENT", margin=6)
for m, t in targets:
    m.node_tree.nodes.remove(t)
img_c.scale(512, 512)
for img, nm in ((img_c, "anglerfish_color"), (img_n, "anglerfish_normal")):
    img.filepath_raw = str(ROOT / "src" / f"{nm}.png")
    img.file_format = "PNG"
    img.save()
say(f"textures: procedural wrinkled skin (folds, creases, mottling, fin rays) baked by Cycles to a 512 colour and "
    f"{TEX} tangent normal map on smart-projected UVs; roughness 0.5 (velvety, wet)")

# the skin as exported: baked maps into a plain Principled
for n in list(N):
    if n.type not in ("BSDF_PRINCIPLED", "OUTPUT_MATERIAL"):
        N.remove(n)
ti = N.new("ShaderNodeTexImage")
ti.image = img_c
Lk(ti.outputs["Color"], P.inputs["Base Color"])
tn = N.new("ShaderNodeTexImage")
tn.image = img_n
nm_ = N.new("ShaderNodeNormalMap")
Lk(tn.outputs["Color"], nm_.inputs["Color"])
Lk(nm_.outputs["Normal"], P.inputs["Normal"])
skin.use_backface_culling = False

# ================================================================= rig: a scripted fish skeleton
# (the rig skill: Rigify's metarigs are for people and four-legged animals; a fish gets a skeleton built by script)
arm = bpy.data.armatures.new("anglerfish_rig")
rig = bpy.data.objects.new("anglerfish_rig", arm)
sc.collection.objects.link(rig)
bpy.ops.object.select_all(action="DESELECT")
bpy.context.view_layer.objects.active = rig
rig.select_set(True)
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.edit_bones
CHAIN = [("DEF-head", -0.150, -0.040, 0.012), ("DEF-spine.001", -0.040, 0.030, 0.004), ("DEF-spine.002", 0.030, 0.080, 0.001),
         ("DEF-tail.001", 0.080, 0.126, 0.002), ("DEF-tail.002", 0.126, 0.166, 0.002), ("DEF-tail.003", 0.166, 0.205, 0.002)]
prev = None
for n, a, b, z in CHAIN:
    bn = eb.new(n)
    bn.head, bn.tail = V((a, 0, z)), V((b, 0, z))
    bn.roll = 0
    if prev:
        bn.parent = prev
        bn.use_connect = False
    prev = bn
jb = eb.new("DEF-jaw")
jb.head, jb.tail, jb.parent = HINGE, V((-0.170, 0, 0.004)), eb["DEF-head"]
for sd, s in (("L", 1), ("R", -1)):
    pb_ = eb.new(f"DEF-pec.{sd}")
    y0 = s * prof(PEC_X)[3] * 0.93
    pb_.head, pb_.tail = V((PEC_X, y0, PEC_Z)), V((PEC_X + 0.030, y0 + s * 0.016, PEC_Z))
    pb_.parent = eb["DEF-spine.001"]
LURE_T = [0.0, 0.34, 0.67, 1.0]
LURE = []
for i in range(3):
    lb = eb.new(f"DEF-lure.{i + 1:03d}")
    lb.head, lb.tail = bez(ROD, LURE_T[i]), bez(ROD, LURE_T[i + 1])
    lb.parent = eb["DEF-head"] if i == 0 else eb[f"DEF-lure.{i:03d}"]
    LURE.append(lb.name)
bpy.ops.object.mode_set(mode="OBJECT")
BONES = [b.name for b in arm.bones]
say(f"rig: {len(BONES)} deform bones built by script: head > spine.001 > spine.002 > tail.001-003 (the swimming chain, "
    f"head to tail fan), jaw (hinged at the quadrate behind the eye), pec.L/R, lure.001-003 (the rod, base to bulb)")

# ----------------------------------------------------------------- weights, by part
bpy.ops.object.select_all(action="DESELECT")
fish.select_set(True)
rig.select_set(True)
bpy.context.view_layer.objects.active = rig
bpy.ops.object.parent_set(type="ARMATURE_NAME")
part = [d.value for d in me.attributes["part"].data]
co = [v.co.copy() for v in me.vertices]
VG = {n: fish.vertex_groups[n] for n in BONES}


def sstep(t):
    t = max(0.0, min(1.0, t))
    return t * t * (3 - 2 * t)


BLEND = 0.022


def chain_w(x):
    out = {}
    for i, (n, a, b, z) in enumerate(CHAIN):
        lo = 1.0 if i == 0 else sstep((x - a) / BLEND + .5)
        hi = 0.0 if i == len(CHAIN) - 1 else sstep((x - b) / BLEND + .5)
        w = lo - hi
        if w > 1e-4:
            out[n] = w
    return out


rod_samples = [(bez(ROD, i / 200), i / 200) for i in range(201)]


def rod_t(p):
    return min(rod_samples, key=lambda s: (s[0] - p).length_squared)[1]


W = []
for i, (p, pt) in enumerate(zip(co, part)):
    if pt in (PART["jaw"], PART["tooth_low"]):
        w = {"DEF-jaw": 1.0}
    elif pt in (PART["tooth_up"], PART["eye"]):
        w = {"DEF-head": 1.0}
    elif pt == PART["esca"]:
        w = {"DEF-lure.003": 1.0}
    elif pt == PART["illicium"]:
        t = rod_t(p)
        w = {}
        for k in range(3):
            lo = 1.0 if k == 0 else sstep((t - LURE_T[k]) / 0.12 + .5)
            hi = 0.0 if k == 2 else sstep((t - LURE_T[k + 1]) / 0.12 + .5)
            if lo - hi > 1e-4:
                w[LURE[k]] = lo - hi
    elif pt in (PART["pec_L"], PART["pec_R"]):
        sd = "L" if pt == PART["pec_L"] else "R"
        base = arm.bones[f"DEF-pec.{sd}"].head_local
        f_ = sstep((p - base).length / 0.012)
        w = {f"DEF-pec.{sd}": f_}
        for n, x in chain_w(p.x).items():
            w[n] = w.get(n, 0) + x * (1 - f_)
    else:                                     # body, palate, dorsal, anal and caudal fins: along the swimming chain
        w = chain_w(p.x)
    s = sum(w.values())
    w = {k: v / s for k, v in w.items() if v / s > 1e-3}
    W.append(w)
    for n, v in w.items():
        VG[n].add([i], v, "REPLACE")
unweighted = sum(1 for w in W if not w)
maxinf = max(len(w) for w in W)
leak_jaw = sum(w.get("DEF-jaw", 0) for w, pt in zip(W, part) if pt not in (PART["jaw"], PART["tooth_low"]))
leak_head_on_jaw = sum(sum(v for k, v in w.items() if k != "DEF-jaw") for w, pt in zip(W, part) if pt in (PART["jaw"], PART["tooth_low"]))
leak_lure = sum(sum(v for k, v in w.items() if "lure" in k) for w, pt in zip(W, part) if pt not in (PART["illicium"], PART["esca"]))
say(f"weights by part: jaw and lower teeth wholly on the jaw; upper teeth and eyes on the head; rod along lure.001-003 "
    f"by its length, bulb on lure.003; pectorals on their fin bone, blended into the body over 12 mm at the base; body "
    f"and the median fins along the chain, each joint blended over {BLEND * 1000:.0f} mm. Checks: unweighted verts "
    f"{unweighted}, max influences {maxinf}, jaw on non-jaw {leak_jaw:.2f}, non-jaw on jaw {leak_head_on_jaw:.2f}, "
    f"lure on body {leak_lure:.2f}")

# ----------------------------------------------------------------- actions
bpy.context.view_layer.objects.active = rig
bpy.ops.object.mode_set(mode="POSE")
PB = rig.pose.bones
for pb in PB:
    pb.rotation_mode = "QUATERNION"


def rot_world(n, axis, deg):
    """a pose rotation of bone n about a world axis (through its own head)"""
    m = arm.bones[n].matrix_local.to_3x3()
    ax = (m.inverted() @ V(axis)).normalized()
    return Quaternion(ax, math.radians(deg))


def rest():
    for pb in PB:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)


SWIM_F = 60                     # 2 s at 30 fps
AMP = [2.5, 3.5, 6.0, 9.0, 13.0, 15.0]
LAG = 0.85


def swim_pose(k):
    """k in [0,1): one tail-beat cycle, the wave travelling head to tail; pecs sculling; the lure bobbing"""
    rest()
    ph = 2 * math.pi * k
    for i, (n, a, b, z) in enumerate(CHAIN):
        PB[n].rotation_quaternion = rot_world(n, (0, 0, 1), AMP[i] * math.sin(ph - i * LAG) * (1 if i else -1))
    for sd, s in (("L", 1), ("R", -1)):
        n = f"DEF-pec.{sd}"
        PB[n].rotation_quaternion = (rot_world(n, (0, 0, 1), s * (14 + 16 * math.sin(ph * 2 + (0 if s > 0 else math.pi)))) @
                                     rot_world(n, (1, 0, 0), s * 12 * math.sin(ph * 2 + 1.2)))
    for i, n in enumerate(LURE):
        PB[n].rotation_quaternion = rot_world(n, (0, 1, 0), (4 + 3 * i) * math.sin(ph - 1.0 - i * 0.7))


def jaw_pose(open_deg):
    PB["DEF-jaw"].rotation_quaternion = rot_world("DEF-jaw", (0, 1, 0), open_deg)


rig.animation_data_create()


def key(act_name, frames, bones, fn):
    act = bpy.data.actions.new(act_name)
    act.use_fake_user = True
    rig.animation_data.action = act
    prevq = {}
    for f in frames:
        fn(f)
        for n in bones:
            pb = PB[n]
            q = pb.rotation_quaternion
            if n in prevq and prevq[n].dot(q) < 0:
                pb.rotation_quaternion = -q
            prevq[n] = pb.rotation_quaternion.copy()
            pb.keyframe_insert("rotation_quaternion", frame=f)
    rest()
    return act


SWIM_BONES = [c[0] for c in CHAIN] + ["DEF-pec.L", "DEF-pec.R"] + LURE
key("swim", range(0, SWIM_F + 1, 2), SWIM_BONES, lambda f: swim_pose(f / SWIM_F))
JAW_F = 150                     # 5 s: opens slowly, holds, closes


def jaw_curve(f):
    t = f / JAW_F
    if t < 0.4:
        return sstep(t / 0.4)
    if t < 0.55:
        return 1.0
    return 1 - sstep((t - 0.55) / 0.45)


JAW_OPEN = -38.0                # degrees about world +Y: the chin swings down and forward
key("jaw", range(0, JAW_F + 1, 3), ["DEF-jaw"], lambda f: (rest(), jaw_pose(JAW_OPEN * jaw_curve(f))))
say(f"actions (30 fps): swim, {SWIM_F} frames = {SWIM_F / FPS:.1f} s loop: a wave head to tail (yaw {AMP[0]} deg at the "
    f"head rising to {AMP[-1]} at the tail fan, {LAG} rad lag per bone), pectorals sculling twice a beat, the lure "
    f"bobbing (no jaw keys); jaw, {JAW_F} frames = {JAW_F / FPS:.1f} s loop: closed > slowly open to {-JAW_OPEN:.0f} deg > "
    f"hold > slowly closed (jaw bone only, so it plays over swim)")
rig.animation_data.action = None
rest()
bpy.ops.object.mode_set(mode="OBJECT")

# the lure's node: an empty at the bulb's centre, riding the rod's last bone (the page hangs its light here)
lure = bpy.data.objects.new("lure", None)
sc.collection.objects.link(lure)
lure.empty_display_size = 0.01
lure.parent = rig
lure.parent_type = "BONE"
lure.parent_bone = "DEF-lure.003"
lure.matrix_world = Matrix.Translation(ESCA_C)
bpy.context.view_layer.update()
say(f"lure: empty 'lure' at the bulb's centre {tuple(round(c, 3) for c in ESCA_C)} (Blender), parented to DEF-lure.003; "
    f"the bulb's material 'esca' glows (0.30, 1.0, 0.82) x 1.4")

bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "src" / "anglerfish_rig.blend"))

# ================================================================= renders: textured, dark, poses, weights
sc.render.engine = "BLENDER_EEVEE"
rig.hide_render = True
clay_shots("tex")
# in the dark, lit only by its own lure and one faint cold light from above (as the lamp would find it)
saved = {o.name: o.data.energy for o in sc.objects if o.type == "LIGHT"}
for o in sc.objects:
    if o.type == "LIGHT":
        o.data.energy = saved[o.name] * (0.25 if o.name == "key" else 0.0)
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (0.004, 0.018, 0.020, 1)
gl = bpy.data.lights.new("lureglow", "POINT")
gl.energy, gl.color, gl.shadow_soft_size = 0.6, (0.35, 1.0, 0.85), 0.01
glo = bpy.data.objects.new("lureglow", gl)
sc.collection.objects.link(glo)
glo.location = ESCA_C + V((-0.012, 0, 0))
shot("dark_quarter", (-.8, -.75, .3))
shot("dark_side", (0, -1, 0.0001))
bpy.data.objects.remove(glo)
for o in sc.objects:
    if o.type == "LIGHT":
        o.data.energy = saved[o.name]
sc.world.node_tree.nodes["Background"].inputs[0].default_value = (.20, .21, .22, 1)

rig.animation_data.action = bpy.data.actions["swim"]
for f in range(0, 60, 6):
    sc.frame_set(f)
    shot(f"swim_top_{f:02d}", (0.0001, 0, 1), 1.0, V((0.0, 0, 0.03)), ortho=0.5)
    shot(f"swim_high_{f:02d}", (-.25, -.55, 1), 0.8)
sc.frame_set(15)
shot("swim_quarter", (-.8, -.75, .45))
rig.animation_data.action = bpy.data.actions["jaw"]
sc.frame_set(70)
shot("jaw_open_side", (0, -1, 0.0001))
shot("jaw_open_quarter", (-1, -.6, .15), 0.6, V((-0.1, 0, 0.0)))
sc.frame_set(0)
rig.animation_data.action = None
rest_frame = sc.frame_set(0)

wc = me.color_attributes.new("w", "FLOAT_COLOR", "POINT")
wmat = bpy.data.materials.new("weights")
wmat.use_nodes = True
wn = wmat.node_tree
em = wn.nodes.new("ShaderNodeEmission")
at = wn.nodes.new("ShaderNodeAttribute")
at.attribute_name = "w"
wn.links.new(at.outputs["Color"], em.inputs["Color"])
wn.links.new(em.outputs[0], wn.nodes["Material Output"].inputs["Surface"])
keep_mats = list(me.materials)
keep_idx = [p.material_index for p in me.polygons]
me.materials.clear()
me.materials.append(wmat)


def heat(x):
    stops = [(0, (0.05, 0.1, 0.6)), (.35, (0.1, 0.7, 0.9)), (.6, (0.4, 0.9, 0.2)), (.8, (1, .8, 0)), (1, (1, .1, 0))]
    for (a, ca), (b, cb) in zip(stops, stops[1:]):
        if x <= b:
            t = (x - a) / (b - a)
            return tuple(ca[i] + (cb[i] - ca[i]) * t for i in range(3))
    return stops[-1][1]


cells = []
for bn in BONES:
    vals = [w.get(bn, 0.0) for w in W]
    for i, v in enumerate(vals):
        wc.data[i].color = (*heat(v), 1)
    shot(f"w_{bn}", (-.7, .8, .4) if bn.endswith(".L") else (-.7, -.8, .4))
    cells.append({"file": f"w_{bn}.png", "label": bn, "n50": sum(1 for v in vals if v > .5), "peak": max(vals)})
me.materials.clear()
for m in keep_mats:
    me.materials.append(m)
for p, k in zip(me.polygons, keep_idx):
    p.material_index = k
me.color_attributes.remove(me.color_attributes["w"])

# ================================================================= export
for o in list(sc.objects):
    if o.type in ("CAMERA", "LIGHT") or (o.type == "MESH" and o != fish):
        bpy.data.objects.remove(o)
me.attributes.remove(me.attributes["part"])
me.attributes.remove(me.attributes["ray"])
bpy.ops.object.select_all(action="DESELECT")
for o in (fish, rig, lure):
    o.select_set(True)
bpy.context.view_layer.objects.active = rig
glb = ROOT / "anglerfish.glb"
bpy.ops.export_scene.gltf(filepath=str(glb), use_selection=True, export_yup=True, export_skins=True, export_animations=True,
                          export_animation_mode="ACTIONS", export_force_sampling=True, export_frame_step=1,
                          export_reset_pose_bones=True, export_cameras=False, export_lights=False, export_materials="EXPORT",
                          export_image_format="JPEG", export_jpeg_quality=82)
say(f"glb: {glb.name} {glb.stat().st_size / 1024:.0f} KB unquantized")
bpy.ops.wm.save_as_mainfile(filepath=str(ROOT / "src" / "anglerfish_rig.blend"))
json.dump({"lines": lines, "dims": DIMS, "cells": cells}, open(OUT / "stats.json", "w"), indent=1)

# ================================================================= layer the actions, pack for the page
import subprocess
subprocess.run(["node", str(ROOT / "src" / "anglerfish_glb_tracks.js"), str(glb)], check=True)
subprocess.run("npx -y gltfpack@0.24.0 -i anglerfish.glb -o web/anglerfish.glb -cc -kn -km", shell=True, cwd=str(ROOT), check=True)
say(f"web: models/web/anglerfish.glb {(ROOT / 'web' / 'anglerfish.glb').stat().st_size / 1024:.0f} KB (gltfpack -cc -kn -km)")
json.dump({"lines": lines, "dims": DIMS, "cells": cells}, open(OUT / "stats.json", "w"), indent=1)
