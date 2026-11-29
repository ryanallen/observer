"""The outside, second pass (lead, from the owner's "outside still looks terrible in blakes"): the snow is no longer a blank
sheet (the trees' long sunset shadows fall on it, trodden grit and slush where people walk and by the streets, dead
grass and weeds poking through), the garden walls carry lumpy uneven snow caps, the porch roof a heaped snow load with
icicles, and the neighbours gutters and downspouts. Exec'd by build_study.py right after study_outside.py.
Materials come from study_beauty's name rules: out_snow_* snow, out_icicle_* ice, out_weeds weed, *_gutter/_downspout gutter.
"""
import math
import random

import bmesh
import bpy
from mathutils import Matrix, Vector, noise

r2 = random.Random(1938)

# ---- the bare trees cast their long sunset shadows across the snow
for o in bpy.data.objects:
    if o.name.startswith("out_tree_"):
        o.visible_shadow = True


def lumpy_cap(name, x0, y0, x1, y1, z, h=.1, over=.035, step=.09, seed=0.0):
    """A heaped snow cap over the rectangle (x0..x1, y0..y1) at height z: rounded across, lumpy along, a little overhang."""
    along_x = (x1 - x0) >= (y1 - y0)
    L = (x1 - x0) if along_x else (y1 - y0)
    Wd = (y1 - y0) if along_x else (x1 - x0)
    n_l, n_w = max(2, int(L / step)), 8
    bm = bmesh.new()
    rows = []
    for i in range(n_l + 1):
        t = i / n_l
        s_ = t * L
        hh = h * (.55 + .45 * (noise.noise(Vector((s_ * 1.7, seed, 0))) * .5 + .5)) + h * .25 * noise.noise(Vector((s_ * 6.0, seed, 3)))
        hh = max(.012, hh)
        row = []
        for j in range(n_w + 1):
            u = j / n_w * 2 - 1                                       # -1..1 across
            w_ = u * (Wd / 2 + over)
            prof = max(0.0, 1 - u * u) ** .6
            zz = z + hh * prof - (over * .6 if abs(u) > .95 else 0)
            if along_x:
                p = Vector((x0 + s_, (y0 + y1) / 2 + w_, zz))
            else:
                p = Vector(((x0 + x1) / 2 + w_, y0 + s_, zz))
            row.append(bm.verts.new(p))
        rows.append(row)
    for i in range(n_l):
        for j in range(n_w):
            bm.faces.new((rows[i][j], rows[i + 1][j], rows[i + 1][j + 1], rows[i][j + 1]))
    me = bpy.data.meshes.new(name)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    ob = bpy.data.objects.new(name, me)
    link(ob, "ext")                                                    # noqa: F821
    return ob


# ---- snow caps on the garden walls, the brow wall and the fence rails: lumpy and uneven, never a clean CG edge
for o in [o for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(("garden_wall_", "brow_retaining_wall", "picket_rail_"))]:
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    x0, x1 = min(p.x for p in bb), max(p.x for p in bb)
    y0, y1 = min(p.y for p in bb), max(p.y for p in bb)
    top = max(p.z for p in bb)
    rail = o.name.startswith("picket_rail_")
    lumpy_cap(f"out_snow_cap_{o.name}", x0, y0, x1, y1, top - .005, h=.05 if rail else .13, over=.012 if rail else .04,
              step=.07, seed=r2.uniform(0, 100))

# ---- the porch roof: a heaped snow load over its slates, icicles off its edges and off the eaves of the low roof
ps_ = bpy.data.objects.get("out_snow_porch_roof")
pr_ = bpy.data.objects.get("house_porch_roof")
ICE = []
if pr_:
    if ps_:
        bpy.data.objects.remove(ps_, do_unlink=True)
    bb = [pr_.matrix_world @ Vector(c) for c in pr_.bound_box]
    x0, x1 = min(p.x for p in bb), max(p.x for p in bb)
    y0, y1 = min(p.y for p in bb), max(p.y for p in bb)
    top = max(p.z for p in bb)
    lumpy_cap("out_snow_porch_roof", x0 + .02, y0 + .02, x1 - .02, y1 - .02, top - .004, h=.2, over=.06, step=.06, seed=7.0)
    ICE += [(Vector((x1 + .03, y0 + (y1 - y0) * t, top - .03)), "x") for t in [k / 26 for k in range(1, 26)]]
    ICE += [(Vector((x0 + (x1 - x0) * t, y, top - .03)), "y") for y in (y0 - .03, y1 + .03) for t in [k / 10 for k in range(1, 10)]]
_ice_bm = bmesh.new()
for p, _ in ICE:
    if r2.random() < .3:
        continue
    ln = r2.uniform(.04, .1) if r2.random() < .6 else r2.uniform(.15, .38)
    rr = .006 + ln * .05
    bmesh.ops.create_cone(_ice_bm, cap_ends=True, cap_tris=True, segments=6, radius1=rr, radius2=.0005, depth=ln,
                          matrix=Matrix.Translation(p - Vector((0, 0, ln / 2))) @ Matrix.Rotation(math.pi, 4, "X"))
if ICE:
    me = bpy.data.meshes.new("out_icicle_porch")
    _ice_bm.to_mesh(me)
    ob = bpy.data.objects.new("out_icicle_porch", me)
    link(ob, "ext")                                                    # noqa: F821
_ice_bm.free()

# ---- the field itself: deeper drifts banked on the house and the walls, wind-cut ridges between (the footprints ride up
# with it); then more of the garden walked
def extra_h(x, y):
    if SE0 - .2 < x < SE1 + .2 or SN0 - .2 < y < SN1 + .2:            # noqa: F821
        return 0.0
    if HXW < x < FE_X + .2 and -1.05 < y < .65:                         # noqa: F821
        return 0.0
    if FE_X + .1 < x or FN_Y + .1 < y:                                  # noqa: F821  the sidewalks stay shovelled
        return 0.0
    dh = box_d(x, y, HB)                                               # noqa: F821
    bank = .35 * math.exp(-dh / 1.6) if dh > 0 else 0.0
    for line_d in (abs(x - (X0 - WT - 4.4)), abs(y - (Y0 - WT - 5.4)), abs(x - FE_X) if y < FN_Y else 99, abs(y - FN_Y) if x < FE_X else 99):   # noqa: F821
        bank += .25 * math.exp(-line_d / 1.3)
    ridge = .14 * max(0.0, noise.noise(Vector((x * .5, y * .12, 5.5)))) + .06 * max(0.0, noise.noise(Vector((x * 1.6, y * .35, 8.1))))
    return bank + ridge                                                # wind-cut ridges and their smaller ripples


sf = bpy.data.objects.get("out_snowfield")
if sf:
    for v in sf.data.vertices:
        v.co.z += extra_h(v.co.x, v.co.y)
    sf.data.update()
for o in bpy.data.objects:
    if o.name.startswith("out_print_"):
        o.location.z += extra_h(o.location.x, o.location.y)
_snow_h0 = snow_h                                                      # noqa: F821


def snow_h(x, y):                                                      # noqa: F811  prints() and the weeds use the raised field
    return _snow_h0(x, y) + extra_h(x, y)


prints("out_print_c", [Vector((HXW + .4, HYW + 1.2, 0)), Vector((2.0, HYW + 3.5, 0)), Vector((-2.5, HYW + 5.0, 0)), Vector((-5.5, HYW + 6.5, 0))], rr_=random.Random(5))   # noqa: F821
prints("out_print_d", [Vector((HXW + 1.0, HYW + .8, 0)), Vector((HXW + 4.0, HYW + 2.5, 0)), Vector((FE_X - 2.5, HYW + 5.5, 0)), Vector((FE_X - .8, FN_Y - .9, 0))], rr_=random.Random(6))   # noqa: F821
# the path from the porch steps to the gate is walked every day: two lanes of prints down it, and trails off it across
# the snow in front of the house
for lane, yl in enumerate((-.45, .1)):
    prints(f"out_print_path{lane}", [Vector((HXW + .3, yl, 0)), Vector((FE_X - .2, yl + .05, 0))], step=.3, rr_=random.Random(20 + lane))   # noqa: F821
prints("out_print_f", [Vector((HXW + 2.5, -1.2, 0)), Vector((HXW + 4.5, -3.2, 0)), Vector((HXW + 5.5, -6.5, 0)), Vector((HXW + 8.5, -9.0, 0))], rr_=random.Random(9))   # noqa: F821
prints("out_print_g", [Vector((HXW + 6.0, .7, 0)), Vector((HXW + 7.5, -2.0, 0)), Vector((HXW + 7.0, -5.0, 0))], rr_=random.Random(11))   # noqa: F821
prints("out_print_e", [Vector((X0 - WT - 1.0, -2.0, 0)), Vector((X0 - WT - 2.8, -6.0, 0)), Vector((X0 - WT - 3.6, -11.0, 0))], rr_=random.Random(7))   # noqa: F821

# ---- dead grass and weeds through the snow: thin tapered blades in clumps, thickest along the walls, the fence and the
# house, none on the path or the sidewalks; one mesh
SH = snow_h                                                            # noqa: F821  study_outside's snow height
wb = bmesh.new()
n_cl = 0
for _ in range(26000):
    x, y = r2.uniform(GX0, min(GX1, SE0 - .3)), r2.uniform(GY0, min(GY1, SN0 - .3))   # noqa: F821
    if box_d(x, y, HB) <= 0:                                           # noqa: F821
        continue
    if HXW < x < FE_X + .3 and -1.7 < y < 1.3:                         # noqa: F821  the path and its heaps
        continue
    if x > FE_X or y > FN_Y:                                           # noqa: F821  past the fences: the sidewalks
        continue
    edge = min(box_d(x, y, HB), abs(x - FE_X), abs(y - FN_Y), abs(x - (X0 - WT - 4.4)), abs(y - (Y0 - WT - 5.4)))   # noqa: F821
    dens = .25 + .75 * math.exp(-edge / 1.2)
    patch = noise.noise(Vector((x * .35, y * .35, 4.2))) * .5 + .5
    if r2.random() > dens * (patch ** 2) * 1.6:
        continue
    z = G0 + .006 + SH(x, y) - .02                                     # noqa: F821
    for _b in range(r2.randint(3, 7)):
        a = r2.uniform(0, 2 * math.pi)
        ln = r2.uniform(.08, .28) * (.6 + dens)
        lean = r2.uniform(.1, .6)
        base = Vector((x + r2.uniform(-.06, .06), y + r2.uniform(-.06, .06), z))
        d = Vector((math.cos(a) * lean, math.sin(a) * lean, 1)).normalized()
        side = Vector((-math.sin(a), math.cos(a), 0)) * r2.uniform(.003, .007)
        mid = base + d * ln * .55 + Vector((math.cos(a), math.sin(a), 0)) * ln * lean * .25
        tip = base + d * ln + Vector((math.cos(a), math.sin(a), -.3)) * ln * lean * .5
        v = [wb.verts.new(base - side), wb.verts.new(base + side), wb.verts.new(mid + side * .6), wb.verts.new(mid - side * .6), wb.verts.new(tip)]
        wb.faces.new((v[0], v[1], v[2], v[3]))
        wb.faces.new((v[3], v[2], v[4]))
    n_cl += 1
me = bpy.data.meshes.new("out_weeds")
wb.to_mesh(me)
wb.free()
wo = bpy.data.objects.new("out_weeds", me)
link(wo, "ext")                                                        # noqa: F821
wo.visible_shadow = True

# ---- the snowfield's own grit: a colour attribute where it is trodden (the path, the sidewalks, round the porch, a track
# along the walls), slushy by the streets, and in the hollows; the snow material mixes Codex's street slush in by it
if sf:
    me = sf.data
    at = me.color_attributes.new("trod", "FLOAT_COLOR", "POINT")
    for i, v in enumerate(me.vertices):
        x, y = v.co.x, v.co.y
        t = 0.0
        if HXW < x < FE_X + .2 and -1.05 < y < .65:                     # noqa: F821  the shovelled path: trodden to grit
            t = 1.0
        if FE_X + .1 < x < SE0 or SE1 < x < SE1 + 2.2 or FN_Y + .1 < y < SN0 or SN1 < y < SN1 + 2.2:   # noqa: F821
            t = max(t, .75)                                            # the sidewalks
        for e_ in (SE0, SE1):                                          # noqa: F821  slush thrown up by the street
            t = max(t, .8 * math.exp(-abs(x - e_) / 1.2))
        for e_ in (SN0, SN1):                                          # noqa: F821
            t = max(t, .8 * math.exp(-abs(y - e_) / 1.2))
        dh = box_d(x, y, HB)                                           # noqa: F821
        t = max(t, .5 * math.exp(-dh / .5) * (noise.noise(Vector((x * 2, y * 2, 9))) * .5 + .5))   # drips and dirt off the house
        nn = noise.noise(Vector((x * .6, y * .6, 2.7))) * .5 + .5      # windblown dirt in patches
        t = max(t, .35 * max(0.0, nn - .55) / .45)
        at.data[i].color = (t, t, t, 1)

# ---- gutters and downspouts on the neighbours and the house
for e in [o for o in bpy.data.objects if o.type == "EMPTY" and any(c.name.endswith("_eave_1") for c in o.children)]:
    walls = next((c for c in e.children if c.name.endswith("_walls")), None)
    if walls is None:
        continue
    bbw = [Vector(c) for c in walls.bound_box]
    w_, d_ = max(v.x for v in bbw) - min(v.x for v in bbw), max(v.y for v in bbw) - min(v.y for v in bbw)
    h_ = max(v.z for v in bbw)
    for s in (-1, 1):
        lbox(f"{e.name}_gutter_{s}", e, -w_ / 2 - .3, s * (d_ / 2 + .14) - .06, h_ - .38, w_ / 2 + .3, s * (d_ / 2 + .14) + .06, h_ - .28, "ext")   # noqa: F821
        for sx in (-1, 1):
            lbox(f"{e.name}_downspout_{s}_{sx}", e, sx * (w_ / 2 + .2) - .04, s * (d_ / 2 + .1) - .04, 0, sx * (w_ / 2 + .2) + .04,   # noqa: F821
                 s * (d_ / 2 + .1) + .04, h_ - .3, "ext")
print("OUTSIDE2 weeds clumps", n_cl, "icicles", len(ICE))
