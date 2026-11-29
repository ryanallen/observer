"""Blake's house outside, for the far and wide views (exec'd by build_study.py after the clay outside is built):
two snowy streets meeting at the corner north-east of the garden (wheel ruts, ploughed banks, sidewalks, gas lamps),
the neighbours' clapboard houses across them with eaves, corner boards, foundations and brick chimneys, full bare
winter trees (one mesh each, finely branched), a drifted snowfield over the garden (drifts against the walls and
fences, the path to the porch shovelled), the house's own outside in clapboard with shutters, and the lower rooms'
lamplight spilling out on the snow.
"""
import math
import random

import bmesh
import bpy
from mathutils import Vector, noise

ro = random.Random(1937)
G0 = GROUND                                                            # noqa: F821
FAR_P, WIDE_P = Vector((15.669, 16.424, 16.322)), Vector((7.174, 8.072, 9.03))
CENTRE = Vector((0, 0, 1.0))
HXW, HYW = HX1 + WT, HY1 + WT                                          # noqa: F821  the house's outer north and east faces
FE_X, FN_Y = HX1 + 13.5, HY1 + 10.5                                    # noqa: F821  the garden's picket fences
SE0, SE1 = HX1 + 15.5, HX1 + 23.5                                      # noqa: F821  the street along the east (the front)
SN0, SN1 = HY1 + 12.5, HY1 + 20.5                                      # noqa: F821  the street along the north


def light(name, kind, loc, energy, color, size=.1):
    d = bpy.data.lights.new(name, kind)
    d.energy, d.color = energy, color
    if kind == "AREA":
        d.size = size
    else:
        d.shadow_soft_size = size
    ob = bpy.data.objects.new(name, d)
    sc.collection.objects.link(ob)                                     # noqa: F821
    ob.location = loc
    return ob


def in_sightline(p, r=5.0):
    rel = p - EYE                                                      # noqa: F821
    t_ = rel.x * LOOK.x + rel.y * LOOK.y                               # noqa: F821
    return t_ > 0 and abs(rel.x * LOOK.y - rel.y * LOOK.x) < r         # noqa: F821


def mk(name, x0, y0, z0, x1, y1, z1):
    return cube(name, x0, y0, z0, x1, y1, z1, "ext")                   # noqa: F821


def blocks_view(p, r=2.5, h=12.0):
    """True if something at ground point p (radius r, height h) would stand between the far or wide camera and the room."""
    for cam_ in (FAR_P, WIDE_P):
        d = CENTRE - cam_
        for k in range(1, 40):
            q = cam_ + d * (k / 40)
            if q.z < G0 + h and (Vector((q.x, q.y)) - Vector((p.x, p.y))).length < r:
                return True
    return False


for nm_ in [o.name for o in bpy.data.objects if o.name.startswith("garden_shrub_")]:
    bpy.data.objects.remove(bpy.data.objects[nm_], do_unlink=True)    # the clay shrubs read as snowballs
# ------------------------------------------------------------------ the streets, sidewalks and gas lamps
mk("out_street_e", SE0, -70, G0, SE1, 70, G0 + .04)
mk("out_street_n", -40, SN0, G0, 80, SN1, G0 + .04)
mk("out_walk_e0", FE_X + .1, -70, G0, SE0, 70, G0 + .07)
mk("out_walk_e1", SE1, -70, G0, SE1 + 2.2, 70, G0 + .07)
mk("out_walk_n0", -40, FN_Y + .1, G0, 80, SN0, G0 + .07)
mk("out_walk_n1", -40, SN1, G0, 80, SN1 + 2.2, G0 + .07)
for nm_, (x0, y0, x1, y1) in {"out_curb_e0": (SE0 - .15, -70, SE0, 70), "out_curb_e1": (SE1, -70, SE1 + .15, 70),
                              "out_curb_n0": (-40, SN0 - .15, 80, SN0), "out_curb_n1": (-40, SN1, 80, SN1 + .15)}.items():
    mk(nm_, x0, y0, G0, x1, y1, G0 + .14)
LAMPS = []


def gas_lamp(name, x, y):
    if blocks_view(Vector((x, y, 0)), 1.2, 4.2):
        return
    base = Vector((x, y, G0 + .07))
    lathe(f"{name}_post", [(.0, 0), (.17, 0), (.17, .12), (.11, .2), (.09, .45), (.11, .5), (.065, .62), (.05, 3.1), (.075, 3.2),   # noqa: F821
                           (.075, 3.28), (0, 3.28)], base, base + Vector((0, 0, 1)), 12, "ext")
    for k in range(2):                                                 # the ladder bar
        a = k * math.pi
        cyl(f"{name}_bar_{k}", .012, base + Vector((0, 0, 3.0)), base + Vector((.32 * math.cos(a), .32 * math.sin(a), 3.0)), 6, "ext")   # noqa: F821
    mk(f"{name}_lantern", x - .16, y - .16, G0 + 3.35, x + .16, y + .16, G0 + 3.8)
    lathe(f"{name}_cap", [(0, 0), (.24, 0), (.22, .03), (.05, .22), (.03, .3), (0, .3)], base + Vector((0, 0, 3.8 - .07)),   # noqa: F821
          base + Vector((0, 0, 4.8 - .07)), 4, "ext")
    LAMPS.append(Vector((x, y, G0 + 3.58)))


k_ = 0
for y_ in range(-50, 61, 22):
    gas_lamp(f"out_lamp_e{k_}", FE_X + .7, y_ + 3)
    gas_lamp(f"out_lamp_e{k_}b", SE1 + 1.3, y_ + 14)
    k_ += 1
for x_ in range(-30, 71, 22):
    gas_lamp(f"out_lamp_n{k_}", x_ + 6, FN_Y + .7)
    gas_lamp(f"out_lamp_n{k_}b", x_ + 17, SN1 + 1.3)
    k_ += 1
gas_lamp("out_lamp_corner", FE_X + .7, FN_Y + .7)


# ------------------------------------------------------------------ the neighbours: clapboard houses with eaves, corner boards, foundations, chimneys
def dress_house(e):
    walls = next((c for c in e.children if c.name.endswith("_walls")), None)
    if walls is None:
        return
    bb = [Vector(c) for c in walls.bound_box]
    w_, d_ = max(v.x for v in bb) - min(v.x for v in bb), max(v.y for v in bb) - min(v.y for v in bb)
    h_ = max(v.z for v in bb)
    nm = e.name
    for s in (-1, 1):                                                  # the eave boards along the long sides, the rake boards
        lbox(f"{nm}_eave_{s}", e, -w_ / 2 - .25, s * (d_ / 2 + .02) - .12, h_ - .3, w_ / 2 + .25, s * (d_ / 2 + .02) + .12, h_ + .02, "ext")   # noqa: F821
    for i, (sx, sy) in enumerate(((-1, -1), (1, -1), (1, 1), (-1, 1))):   # corner boards
        lbox(f"{nm}_corner_{i}", e, sx * w_ / 2 - .09, sy * d_ / 2 - .09, 0, sx * w_ / 2 + .09, sy * d_ / 2 + .09, h_ - .3, "ext")   # noqa: F821
    lbox(f"{nm}_found", e, -w_ / 2 - .08, -d_ / 2 - .08, -.4, w_ / 2 + .08, d_ / 2 + .08, .55, "ext")   # noqa: F821
    lbox(f"{nm}_band", e, -w_ / 2 - .04, -d_ / 2 - .04, 3.1, w_ / 2 + .04, d_ / 2 + .04, 3.25, "ext")   # noqa: F821  the floor band
    ch = next((c for c in e.children if c.name.endswith("_chimney")), None)
    if ch is not None:                                                 # a square brick chimney with a corbelled cap
        cx_ = w_ * .3
        bpy.data.objects.remove(ch, do_unlink=True)
        lbox(f"{nm}_chimney", e, cx_ - .35, -.45, h_ - .5, cx_ + .35, .45, h_ + d_ * .38 + 1.2, "ext")   # noqa: F821
        lbox(f"{nm}_chimney_cap", e, cx_ - .43, -.53, h_ + d_ * .38 + 1.2, cx_ + .43, .53, h_ + d_ * .38 + 1.35, "ext")   # noqa: F821
    # a front porch with steps on the side towards the street
    lbox(f"{nm}_porch_floor", e, -1.4, -d_ / 2 - 1.9, 0, 1.4, -d_ / 2, .5, "ext")   # noqa: F821
    lbox(f"{nm}_porch_roof", e, -1.6, -d_ / 2 - 2.1, 2.9, 1.6, -d_ / 2, 3.05, "ext")   # noqa: F821
    for s in (-1, 1):
        lbox(f"{nm}_porch_post_{s}", e, s * 1.3 - .07, -d_ / 2 - 1.87, .5, s * 1.3 + .07, -d_ / 2 - 1.73, 2.9, "ext")   # noqa: F821
    for k in range(3):
        lbox(f"{nm}_porch_step_{k}", e, -.7, -d_ / 2 - 1.9 - .3 * (3 - k), 0, .7, -d_ / 2 - 1.9, .17 * (k + 1), "ext")   # noqa: F821


for nm_ in [o.name for o in bpy.data.objects if o.type == "EMPTY" and (o.name.startswith(("neighbour_", "brow_house_")) or
            (o.name.startswith("town_house_") and o.matrix_world.translation.length < 40))]:
    dress_house(bpy.data.objects[nm_])
_rs = random.Random(11)
for nm_ in [o.name for o in bpy.data.objects if o.name.endswith("_chimney_cap")]:
    if os.environ.get("SMOKE_ON") == "1" and _rs.random() < .6:      # off: no chimney is in a frame, and it costs the far render 4x
        cc = bpy.data.objects[nm_]
        bb = [cc.matrix_world @ Vector(c) for c in cc.bound_box]
        cx_, cy_, top_ = sum(p.x for p in bb) / 8, sum(p.y for p in bb) / 8, max(p.z for p in bb)
        sm = cyl(nm_.replace("_chimney_cap", "_smoke").replace("neighbour", "out_smoke_n").replace("brow_house", "out_smoke_b").replace("town_house", "out_smoke_t"),   # noqa: F821
                 2.4, (cx_ + .8, cy_ + .5, top_ + .05), (cx_ + 3.0, cy_ + 1.5, top_ + 8.0), 12, "ext")
        if not sm.name.startswith("out_smoke"):
            sm.name = "out_smoke_" + sm.name
        sm.visible_shadow = False

# ------------------------------------------------------------------ trees: full bare winter trees, one mesh each
TREE_SPOTS = []
for o in list(bpy.data.objects):
    if o.name.startswith(("tree_trunk_", "garden_tree_trunk_")):
        TREE_SPOTS.append(o.matrix_world.translation.copy())
for nm_ in [o.name for o in bpy.data.objects if o.name.startswith(("tree_trunk_", "tree_limb_", "garden_tree_"))]:
    if nm_ in bpy.data.objects:
        bpy.data.objects.remove(bpy.data.objects[nm_], do_unlink=True)


def tree(name, base, height, rr_):
    """A bare winter tree (elm or maple), after the College Hill references: the trunk flaring into buttress roots, every
    limb a bent, continuously tapering tube (its rings carried along by parallel transport, so nothing twists), forking
    finer and finer down to thin twigs; one mesh."""
    bm = bmesh.new()

    def ring(p, d, u, r, n):
        v = d.cross(u).normalized()
        return [bm.verts.new(p + (u * math.cos(2 * math.pi * i / n) + v * math.sin(2 * math.pi * i / n)) * r) for i in range(n)]

    def skin(rings):
        for a, b in zip(rings, rings[1:]):
            n = len(a)
            for i in range(n):
                j = (i + 1) % n
                bm.faces.new((a[i], a[j], b[j], b[i]))
        last = rings[-1]
        if len(last) >= 3:
            bm.faces.new(last)

    def sides(r):
        return 10 if r > .12 else 8 if r > .05 else 6 if r > .02 else 4 if r > .008 else 3

    def limb(p, d, ln, r0, r1, depth, flare=False):
        nseg = max(3, min(10, int(ln / .22)))
        n = sides(r0)
        u = d.orthogonal().normalized()
        pts, rads, dirs = [p.copy()], [r0], [d.copy()]
        q, dd = p.copy(), d.copy()
        bend = .16 + .1 * (depth < 3)
        for k in range(1, nseg + 1):
            t = k / nseg
            dd = (dd + Vector((rr_.uniform(-bend, bend), rr_.uniform(-bend, bend), rr_.uniform(-bend * .5, bend * .5) + .04))).normalized()
            q = q + dd * (ln / nseg)
            pts.append(q.copy())
            rads.append(r0 + (r1 - r0) * t ** .8)
            dirs.append(dd.copy())
        rings = []
        for k, (pp, rr, dk) in enumerate(zip(pts, rads, dirs)):
            u = (u - dk * u.dot(dk)).normalized()                     # parallel transport: the rings never twist
            if flare and k <= 2:
                rr *= (1.9, 1.35, 1.12)[k]
            rings.append(ring(pp, dk, u, rr, n))
        skin(rings)
        if flare:                                                      # buttress roots running out and down into the snow
            for i in range(5):
                a = 2 * math.pi * i / 5 + rr_.uniform(-.3, .3)
                rd = Vector((math.cos(a), math.sin(a), -.9)).normalized()
                limb(p + Vector((0, 0, .18)) + rd * r0 * .5, rd, r0 * 2.2, r0 * .6, r0 * .2, -1)
        if depth < 0:
            return
        if depth == 0 or r1 < .006:                                    # the twigs: thin, short, many
            for _ in range(rr_.randint(4, 7)):
                k = rr_.randint(nseg // 3, nseg)
                side = Vector((rr_.uniform(-1, 1), rr_.uniform(-1, 1), rr_.uniform(-.2, .8))).normalized()
                td = (dirs[k] * .6 + side).normalized()
                limb(pts[k], td, ln * rr_.uniform(.25, .45), max(.0025, rads[k] * .6), .0012, -1)
            return
        kids = rr_.randint(2, 3) if depth >= 3 else 2
        for _ in range(kids):
            k = rr_.randint(max(1, nseg // 3), nseg - 1)
            side = Vector((rr_.uniform(-1, 1), rr_.uniform(-1, 1), 0)).normalized()
            cd = (dirs[k] * rr_.uniform(.3, .6) + side * rr_.uniform(.8, 1.3) + Vector((0, 0, rr_.uniform(.15, .55)))).normalized()   # the elm's vase: limbs spreading as they climb
            cr = rads[k] * rr_.uniform(.55, .75)
            limb(pts[k], cd, ln * rr_.uniform(.55, .72), cr, cr * .45, depth - 1)
        # the leader carries on from the tip
        limb(pts[-1], (dirs[-1] + Vector((0, 0, .25))).normalized(), ln * .62, r1, r1 * .5, depth - 1)

    trunk_r = height * .03
    limb(base, Vector((rr_.uniform(-.05, .05), rr_.uniform(-.05, .05), 1)).normalized(), height * .36, trunk_r, trunk_r * .72, 5, flare=True)
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    link(ob, "ext")                                                    # noqa: F821
    ob.visible_shadow = True
    return ob


nt_ = 0
for p in TREE_SPOTS:
    if not blocks_view(p, 3.0) and not in_sightline(p):
        tree(f"out_tree_{nt_}", Vector((p.x, p.y, G0)), ro.uniform(7, 10), random.Random(nt_ * 7 + 1))
        nt_ += 1
for y_ in range(-48, 61, 13):                                          # street trees: big old elms along the far sidewalks
    for (x_, yy) in ((SE1 + 1.6, y_ + 6), (FE_X + 1.2, y_)):
        p = Vector((x_, yy, G0))
        if not blocks_view(p, 3.5):
            tree(f"out_tree_{nt_}", p, ro.uniform(10, 14), random.Random(nt_ * 7 + 1))
            nt_ += 1
for x_ in range(-28, 71, 13):
    for (xx, y_) in ((x_ + 4, SN1 + 1.6), (x_, FN_Y + 1.2)):
        p = Vector((xx, y_, G0))
        if not blocks_view(p, 3.5):
            tree(f"out_tree_{nt_}", p, ro.uniform(10, 14), random.Random(nt_ * 7 + 1))
            nt_ += 1
print("OUTSIDE trees", nt_, "lamps", len(LAMPS), "tree verts", sum(len(o.data.vertices) for o in bpy.data.objects if o.name.startswith("out_tree_")))

# ------------------------------------------------------------------ the snowfield: drifts against the house, the fences and the walls; the path shovelled
GX0, GX1, GY0, GY1, CELL = -7.4, 60.0, -7.9, 62.0, .45
HB = (X0 - WT, HXW, Y0 - WT, HYW)                                      # noqa: F821


def box_d(x, y, b):
    dx = max(b[0] - x, 0, x - b[1])
    dy = max(b[2] - y, 0, y - b[3])
    return math.hypot(dx, dy)


def snow_h(x, y):
    if SE0 - .2 < x < SE1 + .2 or SN0 - .2 < y < SN1 + .2:
        return .0                                                      # the streets are their own
    h = .06 + .1 * (noise.noise(Vector((x * .18, y * .18, 1.3))) * .5 + .5) + .04 * noise.noise(Vector((x * .9, y * .9, 7.1)))
    dh = box_d(x, y, HB)
    h += .5 * math.exp(-dh / 1.1) if dh > 0 else .5
    for line_d in (abs(x - FE_X) if y < FN_Y else 99, abs(y - FN_Y) if x < FE_X else 99, abs(x - (X0 - WT - 4.4)), abs(y - (Y0 - WT - 5.4))):   # noqa: F821
        h += .32 * math.exp(-line_d / .8)
    for e_ in (SE0, SE1):                                              # ploughed banks along the streets
        h += .45 * math.exp(-((x - e_) ** 2) / .5) * (x < e_ - .2 if e_ == SE0 else x > e_ + .2)
    for e_ in (SN0, SN1):
        h += .45 * math.exp(-((y - e_) ** 2) / .5) * (y < e_ - .2 if e_ == SN0 else y > e_ + .2)
    if FE_X + .1 < x < SE0 or SE1 < x < SE1 + 2.2 or FN_Y + .1 < y < SN0 or SN1 < y < SN1 + 2.2:
        h = min(h, .09)                                                # the sidewalks, shovelled
    if HXW < x < FE_X + .2 and -1.05 < y < .65:
        h = .015                                                       # the path from the porch to the gate
    elif HXW < x < FE_X + .2 and (-1.6 < y < -1.05 or .65 < y < 1.2):
        h += .45 * math.exp(-min(abs(y + 1.05), abs(y - .65)) / .3)    # the shovelled snow heaped high beside it
    return h


nx, ny = int((GX1 - GX0) / CELL), int((GY1 - GY0) / CELL)
bm = bmesh.new()
vs = [[bm.verts.new((GX0 + i * CELL, GY0 + j * CELL, G0 + .006 + snow_h(GX0 + i * CELL, GY0 + j * CELL))) for j in range(ny + 1)] for i in range(nx + 1)]
for i in range(nx):
    for j in range(ny):
        bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
me = bpy.data.meshes.new("out_snowfield")
bm.normal_update()
bm.to_mesh(me)
bm.free()
for p in me.polygons:
    p.use_smooth = True
sf = bpy.data.objects.new("out_snowfield", me)
link(sf, "ext")                                                        # noqa: F821
sf.visible_shadow = True

# footprints: from the porch steps round the house to the north gate, and along the sidewalk
def prints(name, pts, step=.36, rr_=random.Random(3)):
    path = []
    for a_, b_ in zip(pts, pts[1:]):
        n_ = max(1, int((b_ - a_).length / step))
        path += [a_.lerp(b_, k / n_) for k in range(n_)]
    for i, p in enumerate(path):
        nxt = path[min(i + 1, len(path) - 1)] - path[max(i - 1, 0)]
        side = Vector((-nxt.y, nxt.x, 0)).normalized() * (.1 if i % 2 else -.1)
        q = p + side + Vector((rr_.uniform(-.03, .03), rr_.uniform(-.03, .03), 0))
        ob = ball(f"{name}_{i}", 1.0, (q.x, q.y, G0 + snow_h(q.x, q.y) - .006), (.14, .06, .012), "ext", 10)   # noqa: F821
        ob.rotation_euler = (0, 0, math.atan2(nxt.y, nxt.x))
        ob.visible_shadow = False


prints("out_print_a", [Vector((HXW + 1.6, .9, 0)), Vector((HXW + 3.5, 2.6, 0)), Vector((HXW + 6.5, 5.5, 0)), Vector((FE_X - 1.0, FN_Y - 1.2, 0))])
prints("out_print_b", [Vector((HXW + 2.0, -1.4, 0)), Vector((HXW + 5.0, -3.5, 0)), Vector((HXW + 9.0, -6.5, 0))])

# ------------------------------------------------------------------ the house's own outside: clapboard skins on the cut walls, shutters, snow on the porch roof, lamplight on the snow
mk("house_skin_north", X0 - WT, HYW, -.3, HXW + .012, HYW + .012, CUT_H)          # noqa: F821
mk("house_skin_east", HXW, Y0 - WT, -.3, HXW + .012, HYW + .012, CUT_H)          # noqa: F821
for o in [o for o in bpy.data.objects if o.name.startswith("house_low_window_")]:
    if not (o.name.startswith("house_low_window_") and o.type == "MESH" and len(o.name.split("_")) == 5):
        continue
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    x0, x1 = min(p.x for p in bb), max(p.x for p in bb)
    y0, y1 = min(p.y for p in bb), max(p.y for p in bb)
    z0, z1 = min(p.z for p in bb), max(p.z for p in bb)
    if (x1 - x0) > (y1 - y0):                                          # on the north face
        for s, (a, b) in enumerate(((x0 - .5, x0 - .06), (x1 + .06, x1 + .5))):
            mk(f"out_shutter_{o.name}_{s}", a, y1, z0, b, y1 + .05, z1)
        lo = light(f"spill_{o.name}", "AREA", ((x0 + x1) / 2, y1 + .3, (z0 + z1) / 2), 25, (1, .6, .3), .9)
        lo.rotation_euler = Vector((0, 1, -.35)).to_track_quat("-Z", "Y").to_euler()
    else:
        for s, (a, b) in enumerate(((y0 - .5, y0 - .06), (y1 + .06, y1 + .5))):
            mk(f"out_shutter_{o.name}_{s}", x1, a, z0, x1 + .05, b, z1)
        lo = light(f"spill_{o.name}", "AREA", (x1 + .3, (y0 + y1) / 2, (z0 + z1) / 2), 25, (1, .6, .3), .9)
        lo.rotation_euler = Vector((1, 0, -.35)).to_track_quat("-Z", "Y").to_euler()
    lo.visible_camera = lo.visible_glossy = False
pr_ = bpy.data.objects.get("house_porch_roof")
if pr_:
    bb = [pr_.matrix_world @ Vector(c) for c in pr_.bound_box]
    s_ = mk("out_snow_porch_roof", min(p.x for p in bb) + .03, min(p.y for p in bb) + .03, max(p.z for p in bb),
            max(p.x for p in bb) - .03, max(p.y for p in bb) - .03, max(p.z for p in bb) + .12)
    bv = s_.modifiers.new("b", "BEVEL")
    bv.width, bv.segments = .05, 4
for i_, p in enumerate(LAMPS):
    lo = light(f"gaslamp_{i_}", "POINT", p, 30, (1, .62, .32), .08)    # noqa: F821
    lo.visible_camera = False
print("OUTSIDE done")
