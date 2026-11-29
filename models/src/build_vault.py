"""The vault under the Starry Wisdom church: the room after the twisting stairs, rendered (the render method).

A windowless seven-sided stone chamber under a ribbed vault. In the middle a seven-sided pillar; on it the open box
(models/box_cd.glb, the same model as everywhere) holding the Shining Trapezohedron (models/stone.glb). Seven high-backed
Gothic chairs face the pillar; seven black statues stand before the seven walls. In the back right corner the skeleton
of Edwin Lillibridge, reporter, missing since 1893: a rotted suit, a bowler, a press card, his notebook on him.

Built in Blender's metres (Z up), origin at the pillar's foot. One camera (vault), a few light states:
  base  the room by the stairway's spill and the stone's usual yellowish-white glow
  red   the same, the stone's glow red
Each state is also rendered without the box and stone (<k>_nobox) for the live box on the page.

Run:  blender -b -P models/src/build_vault.py      env: STAGE=clay|tex  SAMPLES=64  RES=50  STATES=base,red  GLB=1
Writes models/preview/vault/beauty/<state>[_nobox].png, vault_camera.json; models/vault_room.glb (GLB=1).
"""
import json
import math
import os
import random
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector, Euler

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
OUT = ROOT / "preview" / "vault" / "beauty"
OUT.mkdir(parents=True, exist_ok=True)
STAGE = os.environ.get("STAGE", "clay")
STATES = os.environ.get("STATES", "base").split(",")
NOBOX = os.environ.get("NOBOX", "1") == "1"
R = random.Random(1893)

N = 7
RW = 4.4            # centre to the middle of each wall
WALL_H = 3.6        # the walls' height to the springing of the vault
VAULT_H = 5.6       # the boss at the vault's crown
PIL_R, PIL_H = .34, 1.12
TAU = math.tau
A0 = math.radians(270)              # the first wall's middle faces -Y (the stairway's door, behind the camera)
FACE = [A0 + k * TAU / N for k in range(N)]
CORNER = [a + TAU / (2 * N) for a in FACE]
RC = RW / math.cos(math.pi / N)     # centre to a corner

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
COL = sc.collection


# ------------------------------------------------------------------ helpers
def link(ob, tag=None):
    COL.objects.link(ob)
    if tag:
        ob["tag"] = tag
    return ob


def mesh_from(name, verts, faces, tag=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.update()
    return link(bpy.data.objects.new(name, me), tag)


def bm_obj(name, bm, tag=None):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me), tag)


def cube(name, size, loc, rot=(0, 0, 0), bevel=.01, segs=2, tag=None):
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    ob = bm_obj(name, bm, tag)
    ob.location, ob.rotation_euler = loc, rot
    if bevel:
        m = ob.modifiers.new("bv", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, segs, "ANGLE"
    return ob


def prism(name, r, h, n, z0=0.0, loc=(0, 0, 0), rot0=0.0, r_top=None, tag=None, bevel=.008):
    r_top = r if r_top is None else r_top
    bm = bmesh.new()
    bot = [bm.verts.new((r * math.cos(rot0 + i * TAU / n), r * math.sin(rot0 + i * TAU / n), z0)) for i in range(n)]
    top = [bm.verts.new((r_top * math.cos(rot0 + i * TAU / n), r_top * math.sin(rot0 + i * TAU / n), z0 + h)) for i in range(n)]
    bm.faces.new(bot[::-1])
    bm.faces.new(top)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((bot[i], bot[j], top[j], top[i]))
    ob = bm_obj(name, bm, tag)
    ob.location = loc
    if bevel:
        m = ob.modifiers.new("bv", "BEVEL")
        m.width, m.segments, m.limit_method = bevel, 2, "ANGLE"
    return ob


def cyl(name, r, h, loc, rot=(0, 0, 0), n=16, r2=None, tag=None):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=n, radius1=r, radius2=r if r2 is None else r2, depth=h)
    ob = bm_obj(name, bm, tag)
    ob.location, ob.rotation_euler = loc, rot
    return ob


def sphere(name, r, loc, scale=(1, 1, 1), tag=None, seg=16):
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=seg, v_segments=seg // 2 + 2, radius=r)
    ob = bm_obj(name, bm, tag)
    ob.location, ob.scale = loc, scale
    return ob


def apply_mods(ob):
    bpy.context.view_layer.objects.active = ob
    for o in bpy.context.selected_objects:
        o.select_set(False)
    ob.select_set(True)
    for m in list(ob.modifiers):
        bpy.ops.object.modifier_apply(modifier=m.name)


def polar(a, r, z=0.0):
    return Vector((r * math.cos(a), r * math.sin(a), z))


def look_at_rot(src, dst):
    return (dst - src).to_track_quat("-Z", "Y").to_euler()


def face_toward(ob, target):
    d = (target - ob.location)
    ob.rotation_euler = (0, 0, math.atan2(d.y, d.x) - math.pi / 2)


# ------------------------------------------------------------------ materials (vault_mats.py)
import sys as _s0
_s0.path.insert(0, str(HERE))
import vault_mats as VMAT  # noqa: E402
VMAT.STAGE = STAGE
M, mat, flat = VMAT.M, VMAT.mat, VMAT.flat


def setm(ob, key):
    ob.data.materials.clear()
    ob.data.materials.append(M(key))
    return ob


# ------------------------------------------------------------------ the chamber, modelled stone by stone
import sys as _sys
_sys.path.insert(0, str(HERE))
import vault_models as VM  # noqa: E402

PART_MAT = {"wood": "wood", "velvet": "velvet", "brass": "brass", "bone": "bone", "tweed": "tweed", "leather": "leather",
            "felt": "felt", "paper": "paper", "linen": "paper", "pillar": "pillar", "statue": "statue", "iron": "iron",
            "wax": "wax", "web": "web", "rubble": "rubble", "block": "wall", "slab": "floor", "rib": "rib"}


def dress(root, tag, keep_own=False):
    """Give every mesh under root its material by its part, and the tag the page model and the box hiding use."""
    for o in [root] + list(root.children_recursive):
        o["tag"] = tag
        if o.type not in ("MESH", "CURVE"):
            continue
        if keep_own and STAGE != "clay" and o.data.materials and o.data.materials[0] is not None:
            continue
        key = PART_MAT.get(o.get("part", ""), "pillar")
        o.data.materials.clear()
        o.data.materials.append(M(key))


def stone_block(name, L, h, d, loc, frame, rnd, tag="room"):
    """One dressed stone: bevelled, a little out of true, its face proud or sunk by a few millimetres."""
    t, n = frame
    ob = cube(name, (L, d, h), (0, 0, 0), bevel=rnd.uniform(.008, .018), segs=2, tag=tag)
    face_off = rnd.uniform(-.006, .008)
    ob.location = loc - n * (d / 2 - face_off)
    ob.rotation_euler = (rnd.uniform(-.012, .012), rnd.uniform(-.01, .01), math.atan2(t.y, t.x) + rnd.uniform(-.008, .008))
    ob["part"] = "block"
    ob.data.materials.append(M("wall"))
    return ob


NICHE_W, NICHE_Z = .5, 2.45


def niche_half(zz):
    """The niche's half width at a height: straight jambs, then an equilateral pointed arch."""
    if zz < .34:
        return 0
    if zz <= NICHE_Z:
        return NICHE_W
    y = zz - NICHE_Z
    R_ = 2 * NICHE_W
    if y >= R_ * math.sin(math.radians(60)):
        return 0
    return max(0, math.sqrt(R_ * R_ - y * y) - NICHE_W)


def walls():
    rnd = random.Random(31)
    half = RW * math.tan(math.pi / N)
    for k, a in enumerate(FACE):
        n = Vector((-math.cos(a), -math.sin(a), 0))          # pointing into the room
        t = Vector((-math.sin(a), math.cos(a), 0))
        c = polar(a, RW)
        z = .34                                              # over the plinth course
        row = 0
        while z < WALL_H - .17:
            h = rnd.uniform(.26, .34)
            if z + h > WALL_H - .17:
                h = WALL_H - .17 - z
            u = -half + (rnd.uniform(.1, .35) if row % 2 else 0)
            segs = []
            if u > -half:
                segs.append((-half, u))
            while u < half - .02:
                L = min(rnd.uniform(.42, .78), half - u)
                segs.append((u, u + L))
                u += L
            hw = niche_half(z + h / 2) if k != 0 else 0
            for u0, u1 in segs:
                for a0, a1 in ((u0, min(u1, -hw)), (max(u0, hw), u1)) if hw > 0 else ((u0, u1),):
                    if a1 - a0 > .05:
                        stone_block(f"wb_{k}", a1 - a0 - .012, h - .012, .26, c + t * ((a0 + a1) / 2) + Vector((0, 0, z + h / 2)), (t, n), rnd)
            z += h
            row += 1
        # the backing wall behind the stones (the mortar seen in the joints), and the plinth and string courses
        b = cube(f"vault_wall_back_{k}", (2 * half + .4, .3, WALL_H + .4), c - n * .4 + Vector((0, 0, WALL_H / 2)), (0, 0, a + math.pi / 2), 0, tag="room")
        b["part"] = "block"
        b.data.materials.append(M("wall"))
        if k != 0:
            # the niche's surround: a moulded pointed arch on jambs, framing the statue
            pts = [(-NICHE_W, .34), (-NICHE_W, NICHE_Z)]
            for i in range(1, 9):
                th = math.radians(180 - 60 * i / 8)
                pts.append((NICHE_W + 2 * NICHE_W * math.cos(th), NICHE_Z + 2 * NICHE_W * math.sin(th)))
            pts += [(-x, z_) for x, z_ in reversed(pts[:-1])]
            vs = [c + t * x + n * .012 + Vector((0, 0, z_)) for x, z_ in pts]
            sur = VM.tube(f"vault_niche_{k}", [tuple(v) for v in vs], [1] * len(vs), .05)
            sur["part"], sur["tag"] = "rib", "room"
            sur.data.materials.append(M("rib"))
            # a low glow in the niche's head, as from the candles either side, so the hood and shoulders keep their shape
            ld = bpy.data.lights.new(f"niche_light_{k}", "AREA")
            ld.shape, ld.size, ld.size_y = "RECTANGLE", .6, .25
            ld.energy, ld.color = float(os.environ.get("NICHE_W", 10)), (1.0, .66, .38)
            lo = link(bpy.data.objects.new(f"niche_light_{k}", ld))
            lo.location = c + n * .55 + Vector((0, 0, NICHE_Z + .35))
            lo.rotation_euler = (c + n * .75 + Vector((0, 0, 1.2)) - lo.location).to_track_quat("-Z", "Y").to_euler()
        for zz, hh, proud in ((.17, .32, .07), (WALL_H - .085, .17, .09)):
            for s0 in (-1, 1):
                L = half
                o = cube(f"vault_course_{k}", (L - .01, .3, hh), c + t * (s0 * L / 2) + n * (proud - .15) + Vector((0, 0, zz)), (0, 0, a + math.pi / 2), .02, 3, tag="room")
                o["part"] = "rib"
                o.data.materials.append(M("rib"))
        # two iron sconces with dead candles on each wall
        for side in (-1, 1):
            p = c + t * side * 1.35 + n * .0 + Vector((0, 0, 2.05))
            sconce(f"sconce_{k}_{side}", p, n, t, rnd)


def sconce(name, p, n, t, rnd):
    root = bpy.data.objects.new(name, None)
    link(root, "props")
    # a wrought bracket: a wall plate, an S scroll out from the wall, a drip pan, a pricket and a burnt-down candle
    plate = VM.box(name + "_plate", (.06, .012, .14), tuple(p - n * .0), (0, 0, math.atan2(t.y, t.x)), .003)
    pts = [p + n * .01, p + n * .06 + Vector((0, 0, -.04)), p + n * .12 + Vector((0, 0, -.02)), p + n * .16 + Vector((0, 0, .03)), p + n * .18 + Vector((0, 0, .06))]
    arm = VM.tube(name + "_arm", [tuple(v) for v in pts], [1, 1, 1, .9, .8], .007)
    curl = [p + n * .06 + Vector((0, 0, -.04)) + Vector((0, 0, -.025)) + n * .02 * math.cos(i / 8 * TAU * .8) + Vector((0, 0, .02 * math.sin(i / 8 * TAU * .8))) for i in range(9)]
    sc_ = VM.tube(name + "_curl", [tuple(v) for v in curl], [.8] * 9, .005)
    top = p + n * .18 + Vector((0, 0, .06))
    pan = VM.lathe(name + "_pan", [(0, 0), (.04, .0), (.05, .012), (.053, .016), (.05, .017), (.04, .006), (0, .006)], 20, tuple(top))
    h = rnd.uniform(.02, .11)
    prof = [(0, 0), (.019, 0)] + [(.019 + .002 * math.sin(i * 1.7), h * i / 6) for i in range(1, 7)] + [(.014, h + .004), (.003, h + .006), (0, h + .006)]
    cnd = VM.lathe(name + "_candle", prof, 16, tuple(top + Vector((0, 0, .012))))
    parts = [(plate, "iron"), (arm, "iron"), (sc_, "iron"), (pan, "iron"), (cnd, "wax")]
    if os.environ.get("CANDLES", "1") == "1":
        tip = top + Vector((0, 0, .012 + h + .006))
        fl = VM.lathe(name + "_flame", [(0, 0), (.006, .006), (.008, .016), (.005, .028), (0, .04)], 10, tuple(tip))
        fl["part"] = "flame"
        parts.append((fl, "flame"))
        ld = bpy.data.lights.new(name + "_light", "POINT")
        ld.energy, ld.color, ld.shadow_soft_size = float(os.environ.get("CANDLE_W", 3)), (1.0, .62, .3), .02
        lo = link(bpy.data.objects.new(name + "_light", ld))
        lo.location = tip + Vector((0, 0, .02))
    # wax run down over the pan's lip
    for i in range(rnd.randint(1, 3)):
        an = rnd.uniform(0, TAU)
        d = VM.tube(name + "_drip", [tuple(top + Vector((math.cos(an) * .048, math.sin(an) * .048, .016))), tuple(top + Vector((math.cos(an) * .054, math.sin(an) * .054, .0))),
                                     tuple(top + Vector((math.cos(an) * .054, math.sin(an) * .054, -rnd.uniform(.01, .04))))], [1, .9, .6], .004)
        parts.append((d, "wax"))
    for o, m in parts:
        o.parent = root
        o["part"] = m
    dress(root, "props")
    for o, m in parts:
        if m == "flame":
            o.data.materials.clear()
            o.data.materials.append(M("flame"))


def corner_shafts():
    for k, a in enumerate(CORNER):
        p = polar(a, RC - .13, 0)
        prof = [(.16, 0), (.16, .12), (.15, .13), (.135, .16)] + [(.12 + .02 * math.sin(math.pi * i / 6), .16 + .06 * i / 6) for i in range(7)]
        prof += [(.11, .24), (.105, WALL_H - .35), (.11, WALL_H - .34)]
        prof += [(.11 + .07 * (i / 8) ** 1.6, WALL_H - .34 + .2 * i / 8) for i in range(1, 9)]
        prof += [(.2, WALL_H - .12), (.2, WALL_H - .02), (.19, WALL_H)]
        o = VM.lathe(f"vault_shaft_{k}", prof, 20, tuple(p))
        VM.wear(o, .006, .003, .06)
        o["part"] = "rib"
        o["tag"] = "room"
        o.data.materials.append(M("rib"))


def rib_profile():
    """The ribs' section: a chamfered band with a roll moulding down its face, 200 wide, 240 deep."""
    cu = bpy.data.curves.new("rib_profile", "CURVE")
    cu.dimensions = "2D"
    sp = cu.splines.new("POLY")
    pts = [(-.1, 0), (-.1, .12), (-.06, .2), (-.03, .21)]
    pts += [(.03 * math.cos(math.pi - i * math.pi / 8), .21 + .03 * math.sin(math.pi - i * math.pi / 8) + .0) for i in range(9)]
    pts += [(.03, .21), (.06, .2), (.1, .12), (.1, 0)]
    sp.points.add(len(pts) - 1)
    for q, (x, y) in zip(sp.points, pts):
        q.co = (x, -y + .1, 0, 1)
    sp.use_cyclic_u = True
    ob = bpy.data.objects.new("rib_profile", cu)
    link(ob)
    ob.hide_render = True
    return ob


def vault():
    # the cells: seven curved webs between the ribs, from the springing to the boss
    bm = bmesh.new()
    RINGS, SEG = 14, 8
    grid = []
    for i in range(RINGS + 1):
        tt = i / RINGS
        ang = tt * math.pi / 2
        r = RC * math.cos(ang) * 1.0
        z = WALL_H + (VAULT_H - WALL_H) * math.sin(ang)
        row = []
        for k in range(N * SEG):
            a = CORNER[0] + k * TAU / (N * SEG)
            u = (k % SEG) / SEG
            local = ((a - CORNER[0]) % (TAU / N)) - math.pi / N
            rp = r * math.cos(math.pi / N) / math.cos(local)
            dip = math.sin(math.pi * u) * .22 * math.sin(math.pi * tt)
            row.append(bm.verts.new((rp * math.cos(a), rp * math.sin(a), z + dip)))
        grid.append(row)
    for i in range(RINGS):
        for k in range(N * SEG):
            j = (k + 1) % (N * SEG)
            bm.faces.new((grid[i][k], grid[i + 1][k], grid[i + 1][j], grid[i][j]))
    top = bm.verts.new((0, 0, VAULT_H + .25))
    for k in range(N * SEG):
        bm.faces.new((grid[RINGS][k], top, grid[RINGS][(k + 1) % (N * SEG)]))
    vo = bm_obj("vault_ceiling", bm, "room")
    so = vo.modifiers.new("solid", "SOLIDIFY")
    so.thickness, so.offset = .3, 1
    VM.wear(vo, .02, .012, .2)
    vo["part"] = "block"
    vo.data.materials.append(M("wall"))
    prof = rib_profile()
    for k, a in enumerate(CORNER):
        pts = []
        for i in range(17):
            tt = i / 16
            ang = tt * math.pi / 2
            r = (RC - .14) * math.cos(ang)
            z = WALL_H + (VAULT_H - WALL_H) * math.sin(ang) - .05
            pts.append(polar(a, r, z))
        cu = bpy.data.curves.new(f"rib_{k}", "CURVE")
        cu.dimensions = "3D"
        cu.bevel_mode, cu.bevel_object = "OBJECT", prof
        sp = cu.splines.new("POLY")
        sp.points.add(len(pts) - 1)
        for p, q in zip(sp.points, pts):
            p.co = (*q, 1)
        rb = link(bpy.data.objects.new(f"vault_rib_{k}", cu), "room")
        rb["part"] = "rib"
        rb.data.materials.append(M("rib"))
    boss = VM.lathe("vault_boss", [(0, -.18), (.12, -.17), (.2, -.12), (.24, -.05), (.25, 0), (.18, .06), (0, .08)], 28, (0, 0, VAULT_H + .02))
    boss["part"], boss["tag"] = "rib", "room"
    boss.data.materials.append(M("rib"))
    # the boss carved as a seven-petalled rose
    for k in range(7):
        a = k * TAU / 7
        pet = VM.ellipsoid(f"vault_boss_petal_{k}", (.09, .045, .03), (math.cos(a) * .12, math.sin(a) * .12, VAULT_H - .14), (0, 0, a))
        pet["part"], pet["tag"] = "rib", "room"
        pet.data.materials.append(M("rib"))


def floor():
    """Worn flagstones in courses, clipped to the room, each a slab out of level, some cracked across."""
    rnd = random.Random(1844)
    lim = RW + .3
    y = -lim
    row = 0
    while y < lim:
        hgt = rnd.uniform(.5, .72)
        x = -lim - (rnd.uniform(0, .4) if row % 2 else 0)
        while x < lim:
            w = rnd.uniform(.6, 1.05)
            cx, cy = x + w / 2, y + hgt / 2
            ang = math.atan2(cy, cx)
            local = ((ang - FACE[0]) + math.pi / N) % (TAU / N) - math.pi / N
            if math.hypot(cx, cy) * math.cos(local) < RW + .25:
                poly = [(x + .006, y + .006), (x + w - .006, y + .006), (x + w - .006, y + hgt - .006), (x + .006, y + hgt - .006)]
                polys = [poly]
                if rnd.random() < .22:   # cracked across
                    t0, t1 = rnd.uniform(.2, .8), rnd.uniform(.2, .8)
                    a0 = (x + w * t0, y + .006)
                    a1 = (x + w * t1, y + hgt - .006)
                    polys = [[(x + .006, y + .006), (a0[0] - .003, a0[1]), (a1[0] - .003, a1[1]), (x + .006, y + hgt - .006)],
                             [(a0[0] + .003, a0[1]), (x + w - .006, y + .006), (x + w - .006, y + hgt - .006), (a1[0] + .003, a1[1])]]
                for pg in polys:
                    bm = bmesh.new()
                    top = [bm.verts.new((px, py, 0)) for px, py in pg]
                    f = bm.faces.new(top)
                    r = bmesh.ops.extrude_face_region(bm, geom=[f])
                    for v in [e for e in r["geom"] if isinstance(e, bmesh.types.BMVert)]:
                        v.co.z -= .09
                    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
                    sl = bm_obj("vault_flag", bm, "room")
                    sl.location.z = rnd.uniform(-.006, .004)
                    sl.rotation_euler = (rnd.uniform(-.006, .006), rnd.uniform(-.006, .006), 0)
                    m = sl.modifiers.new("bv", "BEVEL")
                    m.width, m.segments = rnd.uniform(.01, .02), 2
                    sl["part"] = "slab"
                    sl.data.materials.append(M("floor"))
            x += w
        y += hgt
        row += 1
    # the bed under the flags (grit in the joints)
    bed = cube("vault_floor_bed", (2 * lim + 1, 2 * lim + 1, .1), (0, 0, -.055), bevel=0, tag="room")
    bed["part"] = "rubble"
    bed.data.materials.append(M("rubble"))


def rubble_stone(name, size, loc, rnd):
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=2, radius=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2])) * (1 + rnd.uniform(-.18, .18))
    ob = bm_obj(name, bm, "props")
    ob.location = loc
    ob.rotation_euler = (rnd.random() * 6, rnd.random() * 6, rnd.random() * 6)
    ob["part"] = "rubble"
    ob.data.materials.append(M("rubble"))
    return ob


def litter():
    rnd = random.Random(1893)
    for i in range(140):
        k = rnd.randrange(N)
        a = FACE[k] + rnd.uniform(-.38, .38)
        r = RW - .08 - rnd.uniform(0, .55) ** 1.6
        s = rnd.uniform(.015, .07) * (1.8 if rnd.random() < .07 else 1)
        rubble_stone(f"vault_rubble_{i}", (s, s * rnd.uniform(.7, 1.2), s * rnd.uniform(.4, .7)), polar(a, r, s * .25), rnd)
    # pages torn and dropped, curling
    for i in range(12):
        a, r = rnd.uniform(0, TAU), rnd.uniform(.8, 3.4)
        bm = bmesh.new()
        bmesh.ops.create_grid(bm, x_segments=8, y_segments=10, size=.5)
        w, h = rnd.uniform(.13, .2), rnd.uniform(.18, .26)
        curl = rnd.uniform(.004, .02)
        for v in bm.verts:
            v.co = Vector((v.co.x * w, v.co.y * h, curl * (2 * v.co.x) ** 2 + rnd.uniform(0, .001)))
        pg = bm_obj(f"vault_paper_{i}", bm, "props")
        pg.location = polar(a, r, .004)
        pg.rotation_euler = (0, 0, rnd.uniform(0, TAU))
        pg["part"] = "paper"
        pg.data.materials.append(M("paper"))
    # candle stubs on the floor round the pillar, each in its own pool of wax
    for i in range(11):
        a, r = rnd.uniform(0, TAU), rnd.uniform(.5, .82)
        h = rnd.uniform(.02, .12)
        p = polar(a, r, 0)
        pool = VM.lathe(f"vault_waxpool_{i}", [(0, 0), (rnd.uniform(.05, .1), 0), (.04, .006), (0, .008)], 18, tuple(p), sx=1, sy=rnd.uniform(.7, 1))
        prof = [(0, .004), (.026, .004)] + [(.026 + .003 * math.sin(j * 2.1), .004 + h * j / 6) for j in range(1, 7)] + [(.02, h + .008), (.004, h + .01), (0, h + .01)]
        cnd = VM.lathe(f"vault_floorcandle_{i}", prof, 16, tuple(p))
        for o in (pool, cnd):
            o["part"], o["tag"] = "wax", "props"
            o.data.materials.append(M("wax"))
    # cobwebs in the upper corners: radial threads and a spiral between the corner shaft and the walls
    for k, a in enumerate(CORNER):
        c = polar(a, RC - .3, WALL_H - .25)
        n = -polar(a, 1)
        t = Vector((-math.sin(a), math.cos(a), 0))
        spokes = [c + (t * math.cos(th) + Vector((0, 0, math.sin(th)))) * .45 + n * .05 for th in [i * TAU / 9 + .2 for i in range(9)]]
        for i, s in enumerate(spokes):
            w = VM.tube(f"vault_web_{k}_{i}", [tuple(c), tuple(c.lerp(s, .5) + Vector((0, 0, -.02))), tuple(s)], [1, 1, 1], .0007)
            w["part"], w["tag"] = "web", "props"
            w.data.materials.append(M("web"))
        sp = []
        for i in range(60):
            th = i / 60 * TAU * 5
            rr = .06 + .37 * i / 60
            sp.append(c + (t * math.cos(th) + Vector((0, 0, math.sin(th)))) * rr + n * .05 + Vector((0, 0, -.015 * math.sin(i / 60 * math.pi))))
        w = VM.tube(f"vault_web_spiral_{k}", [tuple(v) for v in sp], [1] * 60, .0005)
        w["part"], w["tag"] = "web", "props"
        w.data.materials.append(M("web"))


# ------------------------------------------------------------------ the pillar, chairs, statues and Lillibridge
def furniture():
    root, _ = VM.build_pillar("vault_pillar", FACE[0])
    dress(root, "pillar")
    rnd = random.Random(7)
    for k, a in enumerate(CORNER):
        c, _ = VM.build_chair(f"vault_chair_{k}")
        r = 2.15 + (.3 if k == 3 else rnd.uniform(-.05, .05))
        c.location = polar(a, r, 0)
        # its front (-Y) toward the pillar, a little off true; one pushed back and turned
        c.rotation_euler = (0, 0, a - math.pi / 2 + rnd.uniform(-.1, .1) + (.35 if k == 3 else 0))
        dress(c, "chairs")
    for k, a in enumerate(FACE):
        st, _ = statue_model(f"vault_statue_{k}")
        st.location = polar(a, RW - .55, 0)
        st.rotation_euler = (0, 0, a - math.pi / 2)
        dress(st, "statues")
    sk, _ = VM.build_skeleton_sculpt("skeleton")
    sk.location = SKEL_P
    sk.rotation_euler = (0, 0, SKEL_A - math.pi / 2)
    dress(sk, "skeleton", keep_own=True)
    # his notebook in his lap and its brass clasp, what shines on the beat
    nb = VM.box("skel_notebook", (.08, .13, .014), (0, 0, 0), (0, 0, 0), .003)
    nb.parent = sk
    nb.location = Vector(SKEL_NOTEBOOK)
    nb.rotation_euler = (math.radians(12), 0, math.radians(20))
    nb["part"] = "leather"
    clasp = VM.box("skel_shine", (.012, .03, .004), (.034, 0, .008), (0, 0, 0), .001, parent=nb)
    clasp["part"] = "brass"
    sp = VM.empty("notes_spot", nb, (.034, 0, .01))
    for o in (nb, clasp):
        o["tag"] = "skeleton"
        o.data.materials.clear()
        o.data.materials.append(M(PART_MAT[o["part"]]))


STATUE_SCULPT = ROOT / "preview" / "vault" / "statue_raw.glb"
_statue_src = {}


def statue_model(name):
    """The statue: a sculpted hooded figure (model3d, from Codex's reference) 2000 high on a moulded plinth, or the
    Blender build if the sculpt is missing. The first is built, the rest are linked copies of its meshes."""
    if "root" not in _statue_src:
        root, d = VM.build_statue_sculpt(name) if STATUE_SCULPT.exists() else VM.build_statue(name)
        _statue_src["root"] = root
        return root, d
    src = _statue_src["root"]
    root = VM.empty(name)
    bpy.context.view_layer.update()
    inv = src.matrix_world.inverted()
    for o in src.children_recursive:
        if o.type == "MESH" and not o.get("cutter"):
            c = o.copy()                       # shares the mesh: a linked copy
            c.modifiers.clear() if False else None
            bpy.context.scene.collection.objects.link(c)
            c.parent = root
            c.matrix_parent_inverse = Matrix.Identity(4)
            c.matrix_basis = inv @ o.matrix_world
    return root, None


# ------------------------------------------------------------------ the box and the stone, as the page has them
def box_and_stone():
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / "box_cd.glb"))
    box = [o for o in bpy.data.objects if o not in before]
    root = next(o for o in box if o.name.startswith("box_cd"))
    root.location = (0, 0, PIL_H)
    root.rotation_euler = (0, 0, 0)
    for o in box:
        if o.name.startswith("hinge_"):
            o.rotation_mode = "XYZ"
            o.rotation_euler.x += math.radians(110)
    bpy.context.view_layer.update()
    seat = next((o for o in box if o.name == "gem_seat"), root)
    b2 = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(ROOT / "stone.glb"))
    stone = [o for o in bpy.data.objects if o not in b2]
    for o in stone:
        if o.parent is None:
            o.parent = seat
            sc_ = seat.matrix_world.to_scale()
            o.matrix_parent_inverse = Matrix.Diagonal((1 / sc_.x, 1 / sc_.y, 1 / sc_.z, 1))
    for o in box + stone:
        o["tag"] = "box"
    return box + stone


# ------------------------------------------------------------------ build
PIL_H = 1.15
SKEL_A = CORNER[2]
SKEL_P = polar(SKEL_A, RC - .78, 0)
SKEL_NOTEBOOK = (-.05, -.28, .36)
walls()
corner_shafts()
vault()
floor()
furniture()
litter()
BOX = box_and_stone()
GLOW = next((o for o in BOX if o.name == "gem_glow"), None)
VM.realize_all = None
if STAGE == "clay":
    for o in bpy.data.objects:
        if o.type in ("MESH", "CURVE") and o.get("tag") != "box":
            o.data.materials.clear()
            o.data.materials.append(M("_any"))


# ------------------------------------------------------------------ light
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
bgn = world.node_tree.nodes["Background"]
bgn.inputs["Color"].default_value = (0, 0, 0, 1)
bgn.inputs["Strength"].default_value = 0


def area(name, loc, target, size, energy, color, shape="RECTANGLE", sy=None):
    ld = bpy.data.lights.new(name, "AREA")
    ld.shape = shape
    ld.size = size
    if sy:
        ld.size_y = sy
    ld.energy, ld.color = energy, color
    ob = link(bpy.data.objects.new(name, ld))
    ob.location = loc
    ob.rotation_euler = look_at_rot(Vector(loc), Vector(target))
    return ob


def point(name, loc, energy, color, radius=.05):
    ld = bpy.data.lights.new(name, "POINT")
    ld.energy, ld.color, ld.shadow_soft_size = energy, color, radius
    ob = link(bpy.data.objects.new(name, ld))
    ob.location = loc
    return ob


# the stairway's spill: a cold dim light through the door behind the camera, wide and soft
L_DOOR = area("light_door", tuple(polar(FACE[0], RW - .3, 1.6)), (0, 0, 1.0), 1.4, float(os.environ.get("DOOR", 40)), (.55, .65, .85), sy=2.4)
# a faint fill from above so the vault and statues keep their shape
L_FILL = area("light_fill", (0, 0, VAULT_H - .4), (0, 0, 0), 3.0, float(os.environ.get("FILL", 3)), (.6, .65, .8))
# the stone's glow from inside the box
glow_at = GLOW.matrix_world.translation.copy() if GLOW else Vector((0, 0, PIL_H + .18))
L_STONE = point("light_stone", tuple(glow_at + Vector((0, 0, .06))), 60, (1.0, .9, .72), .06)
# its glow up the room: a wider soft source above the box
L_STONE2 = point("light_stone_wide", tuple(glow_at + Vector((0, 0, .5))), 120, (1.0, .9, .72), .4)
STATE_LIGHT = {
    "base": {"stone": (1.0, .9, .72), "k": 1.0},
    "red": {"stone": (1.0, .12, .06), "k": 1.6},
}

# ------------------------------------------------------------------ camera
CAM_POS = Vector((float(os.environ.get("CX", .5)), float(os.environ.get("CY", -2.15)), float(os.environ.get("CZ", 1.8))))
CAM_AIM = Vector((float(os.environ.get("AX", .6)), float(os.environ.get("AY", .9)), float(os.environ.get("AZ", 1.05))))
FOV = float(os.environ.get("FOV", 46.0))


def make_cam():
    cd = bpy.data.cameras.new("vault")
    cd.sensor_fit, cd.angle_y = "VERTICAL", math.radians(FOV)
    cd.clip_start, cd.clip_end = .05, 60
    cam = link(bpy.data.objects.new("vault_cam", cd))
    cam.location = CAM_POS
    cam.rotation_euler = look_at_rot(CAM_POS, CAM_AIM)
    sc.camera = cam
    return cam


cam = make_cam()

# ------------------------------------------------------------------ render settings
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"
prefs.get_devices()
for d in prefs.devices:
    d.use = d.type == "OPTIX"
sc.cycles.device = "GPU"
sc.cycles.samples = int(os.environ.get("SAMPLES", 64))
sc.cycles.adaptive_threshold = .005
sc.cycles.use_denoising = True
sc.cycles.denoiser = "OPENIMAGEDENOISE"
sc.cycles.denoising_input_passes = "RGB_ALBEDO_NORMAL"
sc.cycles.denoising_prefilter = "ACCURATE"
sc.cycles.max_bounces, sc.cycles.diffuse_bounces = 8, 4
sc.view_settings.view_transform = "AgX"
sc.view_settings.look = os.environ.get("LOOK", "AgX - Medium High Contrast")
sc.view_settings.exposure = float(os.environ.get("EXPO", -0.3))
sc.render.resolution_x, sc.render.resolution_y = 2560, 1440
sc.render.resolution_percentage = int(os.environ.get("RES", 50))
sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "8"

CVI = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # Blender (Z up) -> three (Y up)


def b2t(v):
    return [v.x, v.z, -v.y]


def camera_json():
    bpy.context.view_layer.update()
    mt = CVI @ cam.matrix_world
    q = mt.to_quaternion()
    near, far = .3, 14.0
    f = 1 / math.tan(math.radians(FOV) / 2)
    P = [f / (16 / 9), 0, 0, 0, 0, f, 0, 0, 0, 0, -(far + near) / (far - near), -1, 0, 0, -2 * far * near / (far - near), 0]
    marks = {}
    for n in ("box_spot", "notes_spot"):
        o = bpy.data.objects.get(n)
        if o:
            marks[n] = b2t(o.matrix_world.translation)
    marks["stone"] = b2t(glow_at)
    j = {"position": list(mt.translation), "quaternion": [q.x, q.y, q.z, q.w], "fov": FOV, "aspect": 16 / 9, "near": near, "far": far,
         "projectionMatrix": P, "matrixWorld": [mt[r][c] for c in range(4) for r in range(4)], "width": 2560, "height": 1440,
         "focus": [1280, 720], "core": [0, 0, 2560, 1440], "shiftSign": "three", "nobox": NOBOX, "marks": marks,
         "note": "vault: the room after the twisting stairs, rendered from Blender (build_vault.py); states base and red differ only in the stone's light"}
    (OUT / "vault_camera.json").write_text(json.dumps(j, indent=1))


def set_state(k):
    s = STATE_LIGHT[k]
    for L, e in ((L_STONE, float(os.environ.get("SK", 90))), (L_STONE2, float(os.environ.get("SW", 200)))):
        L.data.color = s["stone"]
        L.data.energy = e * s["k"]


def render(path):
    sc.render.filepath = str(path)
    bpy.ops.render.render(write_still=True)


camera_json()
if os.environ.get("GLB", "0") == "1":
    # the page's projection model: the room's big surfaces and the furniture, decimated (the render carries the detail;
    # the model only has to hold it in place), no small props, not the box and stone. Unquantized; gltfpack -vpf after
    import subprocess
    sel = []
    dg = bpy.context.evaluated_depsgraph_get()
    for o in bpy.data.objects:
        o.select_set(False)
        if o.type not in ("MESH", "CURVE") or o.get("tag") in ("box", "props") or o.get("cutter") or o.hide_render:
            continue
        if o.get("part") in ("block", "slab") or o.name.startswith(("vault_course", "vault_wall_back", "vault_floor_bed")):
            continue                     # the walls and floor go in as their plain planes (below)
        nf = len(o.evaluated_get(dg).to_mesh().polygons) if o.type == "MESH" else 600
        cap = 2500 if o.get("tag") in ("statues", "skeleton") else 3000 if o.get("tag") == "pillar" else 120
        if nf > cap:
            d = o.modifiers.new("web_dec", "DECIMATE")
            d.ratio = max(.005, cap / nf)
        if o.type == "CURVE":
            o.data.resolution_u, o.data.bevel_resolution = 2, 0
        o.select_set(True)
        sel.append(o)
    # the plain planes: each wall's face (the stones stand proud of it by up to 8 mm), the floor at the flags' tops
    proxies = []
    half = RW * math.tan(math.pi / N)
    for k, a in enumerate(FACE):
        n = Vector((-math.cos(a), -math.sin(a), 0))
        t = Vector((-math.sin(a), math.cos(a), 0))
        c = polar(a, RW)
        vs = [c - t * (half + .05), c + t * (half + .05), c + t * (half + .05) + Vector((0, 0, WALL_H + .1)), c - t * (half + .05) + Vector((0, 0, WALL_H + .1))]
        proxies.append(mesh_from(f"web_wall_{k}", [tuple(v) for v in vs], [(0, 1, 2, 3)]))
    fv = [tuple(polar(a, RC + .4, 0)) for a in CORNER]
    proxies.append(mesh_from("web_floor", fv, [tuple(range(N))[::-1]]))
    for o in proxies:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT / "vault_room.glb"), use_selection=True, export_apply=True, export_materials="NONE",
                              export_yup=True, export_normals=False, export_texcoords=False)
    for o in proxies:
        bpy.data.objects.remove(o, do_unlink=True)
    for o in sel:
        if "web_dec" in o.modifiers:
            o.modifiers.remove(o.modifiers["web_dec"])
    web = ROOT / "web" / "vault"
    web.mkdir(parents=True, exist_ok=True)
    subprocess.run(["npx", "-y", "gltfpack@0.24.0", "-i", str(ROOT / "vault_room.glb"), "-o", str(web / "vault.glb"), "-cc", "-kn", "-km", "-vpf", "-noq"], shell=True)
    print("GLB", (web / "vault.glb").stat().st_size if (web / "vault.glb").exists() else "missing")
if os.environ.get("SAVE", "1") == "1":
    bpy.ops.wm.save_as_mainfile(filepath=str(OUT / "_vault.blend"))
for k in STATES:
    if k not in STATE_LIGHT:
        continue
    set_state(k)
    for o in BOX:
        o.hide_render = False
    render(OUT / f"{STAGE}_{k}.png")
    if NOBOX and STAGE != "clay":
        # without the box: unseen by the camera only, so its shadows and the light through its piercings stay in the
        # room exactly as with it, and the live box on the page stands in its place
        for o in BOX:
            o.visible_camera = False
        render(OUT / f"{STAGE}_{k}_nobox.png")
        for o in BOX:
            o.visible_camera = True
print("VAULT DONE", STAGE, STATES)
