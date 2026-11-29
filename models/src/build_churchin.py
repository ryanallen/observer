"""Inside the Starry Wisdom church (P.1.7): the nave buried in dust, an ankh on the altar where the cross should be, the
vestry with its shelves of forbidden books, the record book in cipher on the shelf and the hidden door in the shelving.
One finished Blender scene (the render skill), rendered from two cameras with the same turn: the nave (at a man's eye, standing
in the centre aisle just inside the doors, looking west down the nave to the altar) and the vestry (close on the shelves); the vestry again with the cipher
book gone and the hidden door open (vestry_open). Only the vestry_open plate differs, and only in the book and the door.

Metres, Z up in Blender (Y up in the glTF). X runs east (the doors, x 0) to west (the apse); Y north; the floor z 0.
Nave 10 m wide between the arcades (y +-5), aisles to y +-9.5, 32 m long, the chancel raised at the west end, the apse
beyond. The vestry walls off the north aisle's west end (x -31 to -24); its shelves stand on its west wall, facing east.
The east end, the roofs and the vestry's low screen top never show to the cameras (visible_camera off) but still shade.

Run:  blender -b -P models/src/build_churchin.py     (ONLY=nave,vestry,vestry_open  SAMPLES=64|1024  PCT=50  CLAY=1  GLB=1)
Writes models/preview/churchin/beauty/<k>_render.png and <k>_camera.json; models/churchin_render.glb with GLB=1.
"""
import json
import math
import os
import random
import sys
from pathlib import Path

import bmesh
import bpy
import numpy as np
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT = Path(__file__).resolve().parents[1]
SRC_DIR = ROOT / "src"
OUT = Path(os.environ["OUTDIR"]) if os.environ.get("OUTDIR") else ROOT / "preview" / "churchin" / "beauty"
OUT.mkdir(parents=True, exist_ok=True)
CTEX = SRC_DIR / "churchin_tex"                       # Codex's textures for this scene, when they are there
ONLY = os.environ.get("ONLY", "nave,vestry,vestry_open").split(",")
CLAYMODE = os.environ.get("CLAY", "0") == "1"
R = random.Random(1893)

AW, CW, NL = 5.0, 9.5, 32.0             # half-width of the nave, outer half-width over the aisles, nave length
X_E, X_W = 0.0, -NL                     # the east wall (doors) and the chancel arch line... the apse beyond x -32
CH_X, CH_Z = -22.5, .6                  # the chancel step's front and the chancel floor height
SPRING, ARC_TOP, CLER_TOP = 6.2, 14.0, 17.0     # arcade springers, top of the arcade wall/clerestory sill line, wall top
AISLE_TOP = 8.6
PIERS = [-2.0, -6.0, -10.0, -14.0, -18.0, -22.0]
VX0, VX1, VY0, VY1 = -31.0, -24.0, 5.35, 9.5    # the vestry inside
SHELF_X = VX0 + .38                             # the shelves' front face
DOOR_Y0, DOOR_Y1 = 7.85, 8.85                   # the hidden door: one bookcase bay, hinged at its south edge

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
CLAY = bpy.data.materials.new("clay")
CLAY.use_nodes = True
_b = CLAY.node_tree.nodes["Principled BSDF"]
_b.inputs["Base Color"].default_value = (.46, .46, .46, 1)
_b.inputs["Roughness"].default_value = .65


# ------------------------------------------------------------------ helpers
def link(ob, tag="room", mat=None):
    sc.collection.objects.link(ob)
    ob["tag"] = tag
    if ob.type in ("MESH", "CURVE"):
        ob.data.materials.clear()
        ob.data.materials.append(mat or CLAY)
    return ob


def mesh_ob(name, verts, faces, tag="room", mat=None, smooth=False):
    me = bpy.data.meshes.new(name)
    me.from_pydata(verts, [], faces)
    me.validate()
    for p in me.polygons:
        p.use_smooth = smooth
    return link(bpy.data.objects.new(name, me), tag, mat)


def cube(name, x0, y0, z0, x1, y1, z1, tag="room", mat=None):
    x0, x1 = sorted((x0, x1))
    y0, y1 = sorted((y0, y1))
    z0, z1 = sorted((z0, z1))
    vs = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh_ob(name, vs, fs, tag, mat)


def bevel(ob, w=.012, seg=2):
    m = ob.modifiers.new("bevel", "BEVEL")
    m.width, m.segments, m.limit_method = w, seg, "ANGLE"
    return ob


def prism(name, poly, axis, c, t, tag="room", mat=None):
    """A 2D outline (u, z) extruded t thick, centred on the plane axis=c: axis 'y' means the plane y=c (u runs along x),
    axis 'x' means the plane x=c (u runs along y)."""
    bm = bmesh.new()
    def P(u, z, d):
        return (u, c + d, z) if axis == "y" else (c + d, u, z)
    f0 = [bm.verts.new(P(u, z, -t / 2)) for u, z in poly]
    f1 = [bm.verts.new(P(u, z, t / 2)) for u, z in poly]
    bm.faces.new(f0)
    bm.faces.new(list(reversed(f1)))
    n = len(poly)
    for i in range(n):
        j = (i + 1) % n
        bm.faces.new((f0[i], f0[j], f1[j], f1[i]))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me), tag, mat)


def arch_pts(u0, u1, zs, n=10, pointed=1.0):
    """The intrados of a pointed arch from springer u0 to u1 at height zs, left to right (apex included once)."""
    s = u1 - u0
    r = s * pointed
    pts = []
    cxl, cxr = u0 + r, u1 - r                    # the two arcs' centres on the springer line
    apex_h = math.sqrt(max(0, r * r - (r - s / 2) ** 2))
    for i in range(n + 1):
        th = math.pi + (math.atan2(apex_h, (u0 + s / 2) - cxl) - math.pi) * i / n   # from pi (left springer) to the apex angle
        pts.append((cxl + r * math.cos(th), zs + r * math.sin(th)))
    for i in range(1, n + 1):
        th0 = math.atan2(apex_h, (u0 + s / 2) - cxr)
        th = th0 + (0 - th0) * i / n
        pts.append((cxr + r * math.cos(th), zs + r * math.sin(th)))
    return pts


def lathe(name, prof, a, b, seg=24, tag="room", mat=None, smooth=True, cap=True):
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        rings.append([bm.verts.new((r * math.cos(2 * math.pi * i / seg), r * math.sin(2 * math.pi * i / seg), z)) for i in range(seg)])
    for ra, rb in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    if cap:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            if ring[0].co.xy.length > 1e-5:
                bm.faces.new(list(reversed(ring)) if rev else ring)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = link(bpy.data.objects.new(name, me), tag, mat)
    a, b = Vector(a), Vector(b)
    ob.location = a
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = (b - a).to_track_quat("Z", "Y")
    return ob


def cyl(name, r, a, b, seg=16, tag="room", mat=None, r2=None):
    L = (Vector(b) - Vector(a)).length
    return lathe(name, [(r, 0), (r if r2 is None else r2, L)], a, b, seg, tag, mat, smooth=seg > 8)


def curve(name, pts, r=.004, tag="room", mat=None, res=6):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = r, 2, res
    sp = cu.splines.new("POLY")
    sp.points.add(len(pts) - 1)
    for p_, q in zip(sp.points, pts):
        p_.co = (*q, 1)
    return link(bpy.data.objects.new(name, cu), tag, mat)


def empty(name, loc, tag="node", parent=None):
    e = bpy.data.objects.new(name, None)
    sc.collection.objects.link(e)
    e["tag"] = tag
    e.location = loc
    if parent:
        e.parent = parent
    return e


def parent_keep(ob, par):
    mw = ob.matrix_world.copy()
    ob.parent = par
    ob.matrix_parent_inverse = par.matrix_world.inverted()
    ob.matrix_world = mw


# groups of objects for the materials, filled as things are made
G = {k: [] for k in ("stone", "ashlar", "plaster", "floor", "chancel_floor", "oak", "oak_dark", "pine", "sheet", "brass",
                     "iron", "glass", "boards", "books", "forbidden", "cipher", "paper", "cloth_red", "cloth_black", "wax",
                     "rubble", "shard", "bone", "web", "dark")}


def g(k, ob):
    G[k].append(ob)
    return ob


# ------------------------------------------------------------------ the shell
# floor: flagstones over everything, past the walls so no edge ever shows
g("floor", cube("floor", -40, -CW - 3, -.3, 6, CW + 3, 0))
# ledger stones: big black memorial slabs let into the floor of the aisle and before the chancel step, worn at the edges
for k, (lx, ly, lw, lh) in enumerate(((-2.4, 0, .9, 1.8), (-7.0, -.05, .85, 1.7), (-11.8, .1, .9, 1.9), (-17.5, 0, .95, 1.8), (-21.6, -1.3, .8, 1.6), (-21.6, 1.3, .8, 1.6),
                                      (-8.5, -7.0, 1.0, 2.0), (-13.0, 7.2, 1.0, 2.0))):
    ls = cube(f"ledger_stone_{k}", lx - lh / 2, ly - lw / 2, -.02, lx + lh / 2, ly + lw / 2, .004)
    g("chancel_floor", bevel(ls, .01, 2))
g("chancel_floor", cube("chancel", X_W - .1, -AW, 0, CH_X, AW, CH_Z))
for i in range(3):                                       # three steps down from the chancel
    z = CH_Z * (2 - i) / 3
    g("chancel_floor", cube(f"chancel_step_{i}", CH_X + .32 * i, -AW + .6, 0, CH_X + .32 * (i + 1), AW - .6, z + .0))
# the arcades: round piers with moulded caps and bases, pointed arches, the wall up to the clerestory
for s in (-1, 1):
    y = s * AW
    for x in PIERS:
        nm_ = f"pier_{'sn'[s > 0]}_{x:+.0f}"
        # a clustered pier: a round core with four attached shafts, each with its own moulded base and bell capital,
        # under one octagonal abacus; a chamfered square plinth
        g("ashlar", lathe(nm_ + "_core", [(.4, 0), (.4, SPRING - .3), (0, SPRING - .3)], (x, y, .42), (x, y, 1.42), 24))
        for k in range(4):
            a_ = math.pi / 4 + k * math.pi / 2
            sx_, sy_ = x + .4 * math.cos(a_), y + .4 * math.sin(a_)
            g("ashlar", lathe(f"{nm_}_shaft_{k}", [(.17, 0), (.17, .06), (.14, .1), (.15, .13), (.12, .17), (.12, SPRING - .95), (.13, SPRING - .9),
                                                   (.12, SPRING - .85), (.16, SPRING - .62), (.2, SPRING - .55), (0, SPRING - .55)],
                              (sx_, sy_, .42), (sx_, sy_, 1.42), 16))
        g("ashlar", lathe(nm_ + "_abacus", [(.72, 0), (.72, .1), (.68, .14), (.64, .16), (0, .16)], (x, y, SPRING - .15), (x, y, SPRING + .85), 8, smooth=False))
        g("ashlar", lathe(nm_ + "_bell", [(.5, 0), (.62, .12), (.66, .14), (0, .14)], (x, y, SPRING - .3), (x, y, SPRING + .7), 24))
        g("ashlar", lathe(nm_ + "_plinth", [(.9, 0), (.9, .3), (.82, .38), (.62, .42), (0, .42)], (x, y, 0), (x, y, 1), 8, smooth=False))
    bays = [X_E + .5] + PIERS + [CH_X - .3]
    for a_, b_ in zip(bays, bays[1:]):
        u1, u0 = a_ - .46, b_ + .46                          # x runs negative westward: the bay spans b_ .. a_
        pts = arch_pts(u0, u1, SPRING, 9, .9)
        poly = [(u0 - .25, SPRING), *pts, (u1 + .25, SPRING), (u1 + .25, ARC_TOP), (u0 - .25, ARC_TOP)]
        g("stone", prism(f"arcade_{'sn'[s > 0]}_{b_:+.0f}", poly, "y", y, .9))
    # the clerestory: a wall from the arcade top to the wall top with lancets over each bay
    for a_, b_ in zip(bays, bays[1:]):
        mid = (a_ + b_) / 2
        w0, w1 = mid - .55, mid + .55
        g("plaster", prism(f"cler_l_{'sn'[s > 0]}_{b_:+.0f}", [(b_ - .01, ARC_TOP), (w0, ARC_TOP), (w0, CLER_TOP), (b_ - .01, CLER_TOP)], "y", y, .8))
        g("plaster", prism(f"cler_r_{'sn'[s > 0]}_{b_:+.0f}", [(w1, ARC_TOP), (a_ + .01, ARC_TOP), (a_ + .01, CLER_TOP), (w1, CLER_TOP)], "y", y, .8))
        sill = ARC_TOP + .6
        g("plaster", prism(f"cler_sill_{'sn'[s > 0]}_{b_:+.0f}", [(w0, ARC_TOP), (w1, ARC_TOP), (w1, sill), (w0, sill)], "y", y, .8))
        head = arch_pts(w0, w1, CLER_TOP - 1.2, 6)
        g("plaster", prism(f"cler_head_{'sn'[s > 0]}_{b_:+.0f}", [(w0, CLER_TOP - 1.2), *head, (w1, CLER_TOP - 1.2), (w1, CLER_TOP + .01), (w0, CLER_TOP + .01)], "y", y, .8))
        broken = R.random() < .45
        if not broken:
            g("glass", cube(f"cler_glass_{'sn'[s > 0]}_{b_:+.0f}", w0, y - .02, sill, w1, y + .02, CLER_TOP - .7, "glass"))
        elif R.random() < .5:
            for k in range(4):                           # boards nailed across, gaps between
                z = sill + .4 + k * .55 + R.uniform(-.06, .06)
                bd = g("boards", cube(f"cler_board_{'sn'[s > 0]}_{b_:+.0f}_{k}", w0 - .15, y - s * .45, z, w1 + .15, y - s * .42, z + .26))
                bd.rotation_euler.y = R.uniform(-.12, .12)
# the aisle outer walls with lancet windows, the aisle roofs (shade only)
for s in (-1, 1):
    y = s * (CW + .35)
    xs = [X_E + .5, -4.0, -8.0, -12.0, -16.0, -20.0, -24.0, X_W + .5]
    for a_, b_ in zip(xs, xs[1:]):
        mid = (a_ + b_) / 2
        w0, w1 = mid - .7, mid + .7
        nm = f"aisle_{'sn'[s > 0]}_{mid:+.0f}"
        g("plaster", prism(nm + "_l", [(b_ - .01, 0), (w0, 0), (w0, AISLE_TOP), (b_ - .01, AISLE_TOP)], "y", y, .7))
        g("plaster", prism(nm + "_r", [(w1, 0), (a_ + .01, 0), (a_ + .01, AISLE_TOP), (w1, AISLE_TOP)], "y", y, .7))
        g("plaster", prism(nm + "_sill", [(w0, 0), (w1, 0), (w1, 1.9), (w0, 1.9)], "y", y, .7))
        hd = arch_pts(w0, w1, 5.2, 6)
        g("plaster", prism(nm + "_head", [(w0, 5.2), *hd, (w1, 5.2), (w1, AISLE_TOP + .01), (w0, AISLE_TOP + .01)], "y", y, .7))
        if s > 0 and VX0 - .5 < mid < VX1 + .5:
            # the vestry's window, boarded tight
            for k in range(6):
                g("boards", cube(f"{nm}_board_{k}", w0 - .1, y - .38, 1.95 + k * .62, w1 + .1, y - .35, 1.95 + k * .62 + .55))
        elif R.random() < .7:
            g("glass", cube(f"{nm}_glass", w0, y - .02, 1.9, w1, y + .02, 6.4, "glass"))
    rf = mesh_ob(f"aisle_roof_{'sn'[s > 0]}", [(6, s * (AW - .2), CLER_TOP - 3.2), (-40, s * (AW - .2), CLER_TOP - 3.2),
                                               (-40, s * (CW + 1), AISLE_TOP + .2), (6, s * (CW + 1), AISLE_TOP + .2)],
                 [(0, 1, 2, 3)], "shell")
    g("plaster", rf)
# the nave's roof (a dark boarded ceiling on trusses) and the east wall: shade only, never seen
g("oak_dark", mesh_ob("nave_ceiling", [(6, -AW - .5, CLER_TOP), (-40, -AW - .5, CLER_TOP), (-40, 0, CLER_TOP + 4.5), (6, 0, CLER_TOP + 4.5),
                                        (-40, AW + .5, CLER_TOP), (6, AW + .5, CLER_TOP)], [(0, 1, 2, 3), (3, 2, 4, 5)], "shell"))
g("plaster", cube("east_wall", X_E, -CW - 1, 0, X_E + .8, CW + 1, CLER_TOP + 4.5, "shell"))
# the chancel arch: the wall at x -22.5 above a tall pointed arch over the chancel
ca = arch_pts(-AW + .8, AW - .8, 9.0, 12, .85)
g("stone", prism("chancel_arch", [(-AW - .5, 0), (-AW + .8, 0), (-AW + .8, 9.0), *ca, (AW - .8, 9.0), (AW - .8, 0), (AW + .5, 0),
                                  (AW + .5, CLER_TOP + 4.5), (-AW - .5, CLER_TOP + 4.5)], "x", CH_X - .45, .9))
# the apse: a polygon of five walls with tall lancets, the evening sun through them
AP_C, AP_R = X_W, AW
for i in range(5):
    a0 = math.pi * i / 5
    a1 = math.pi * (i + 1) / 5
    q0 = Vector((AP_C - AP_R * math.sin(a0), AP_R * math.cos(a0)))
    q1 = Vector((AP_C - AP_R * math.sin(a1), AP_R * math.cos(a1)))
    L = (q1 - q0).length
    ang = math.atan2(q1.y - q0.y, q1.x - q0.x)
    w0, w1 = L / 2 - .55, L / 2 + .55
    poly_l = [(0, 0), (w0, 0), (w0, CLER_TOP + 2), (0, CLER_TOP + 2)]
    poly_r = [(w1, 0), (L, 0), (L, CLER_TOP + 2), (w1, CLER_TOP + 2)]
    hd = arch_pts(w0, w1, 8.0, 6)
    parts = [poly_l, poly_r, [(w0, 0), (w1, 0), (w1, 2.6), (w0, 2.6)], [(w0, 8.0), *hd, (w1, 8.0), (w1, CLER_TOP + 2), (w0, CLER_TOP + 2)]]
    for k, pl in enumerate(parts):
        ob = g("stone", prism(f"apse_{i}_{k}", pl, "y", 0, .8))
        ob.matrix_world = Matrix.Translation((q0.x, q0.y, CH_Z)) @ Matrix.Rotation(ang, 4, "Z") @ Matrix.Translation((0, -.4, 0))
    if i != 2:                                            # the middle lancet's glass is gone: the sun's way in
        gl = g("glass", cube(f"apse_glass_{i}", w0, -.42, 2.6, w1, -.38, 8.6, "glass"))
        gl.matrix_world = Matrix.Translation((q0.x, q0.y, CH_Z)) @ Matrix.Rotation(ang, 4, "Z")
g("plaster", cube("apse_vault", X_W - AW - 1, -AW - 1, CLER_TOP + 1, X_W + .5, AW + 1, CLER_TOP + 1.5, "shell"))

# ------------------------------------------------------------------ the modelled pieces (churchin_props.py)
exec(compile((SRC_DIR / "churchin_props.py").read_text(encoding="utf8"), "churchin_props", "exec"))

# ------------------------------------------------------------------ the pews, some under dust sheets
PEWS = []
PITCH_PEW = .95
for row in range(17):
    x = -3.6 - row * PITCH_PEW
    for s in (-1, 1):
        y0, y1 = s * .95, s * 4.35
        nm = f"pew_{row}_{'sn'[s > 0]}"
        p = make_pew(nm, abs(y1 - y0))                                          # noqa: F821
        p.location = (x + R.uniform(-.02, .02), (y0 + y1) / 2, 0)
        p.rotation_euler.z = R.uniform(-.012, .012)
        if (row, s) in ((6, 1), (11, -1)):                                      # shoved askew
            p.location.x += .25
            p.rotation_euler.z = R.uniform(.18, .3) * s
        elif (row, s) == (14, 1):                                               # toppled on its back into the aisle
            p.rotation_euler = (0, math.radians(-82), .25)
            p.location = (x + .55, (y0 + y1) / 2 - .4, .3)
        PEWS.append((p, x, y0, y1, (row * 7 + (s > 0) * 3) % 5 < 3 and (row, s) != (14, 1)))
bpy.context.view_layer.update()

# ------------------------------------------------------------------ the chancel: rail, altar, the ankh, reredos, pulpit
for y_ in np.arange(-AW + .85, AW - .7, .2):                                    # the rail: turned balusters, a moulded top
    if abs(y_) < .75:
        continue
    g("oak", lathe(f"rail_bal_{y_:+.2f}", [(.03, 0), (.045, .03), (.045, .08), (.026, .12), (.042, .3), (.026, .5), (.033, .6), (.033, .64), (.026, .66)],
                   (CH_X - .25, y_, CH_Z), (CH_X - .25, y_, CH_Z + 1), 10))
for s in (-1, 1):
    L_ = AW - .8 - .7
    top = _sweep(f"rail_top_{'sn'[s > 0]}", [(-.07, 0), (.07, 0), (.07, .03), (.05, .055), (0, .065), (-.05, .055), (-.07, .03)], L_, "y")   # noqa: F821
    top.location = (CH_X - .25, s * (.7 + L_ / 2), CH_Z + .66)
    g("oak", top)
    g("oak", bevel(cube(f"rail_sill_{'sn'[s > 0]}", CH_X - .31, s * .7, CH_Z, CH_X - .19, s * (AW - .8), CH_Z + .05), .008))
ALT_X = X_W + 1.6
g("stone", bevel(cube("altar_step", ALT_X - .8, -1.9, CH_Z, ALT_X + 1.25, 1.9, CH_Z + .16), .01))
alt = make_altar("altar")                                                      # noqa: F821
alt.location = (ALT_X, 0, CH_Z + .16)
# the ankh where the cross should be, on the mensa
ak = make_ankh("ankh", Hh=2.3)                                                         # noqa: F821
ak.location = (ALT_X - .05, 0, CH_Z + .16 + 1.04)
# the reredos behind: a dark oak screen of seven cusped niches under a cresting, emptied of whatever stood in them
RX = X_W - .3
g("oak_dark", bevel(cube("reredos_back", RX - .3, -2.5, CH_Z, RX, 2.5, CH_Z + 3.6), .015))
g("oak_dark", bevel(cube("reredos_base", RX - .32, -2.55, CH_Z, RX + .1, 2.55, CH_Z + .9), .012))
for k in range(7):
    yy = -2.1 + k * (4.2 / 6)
    a0, a1, zs = yy - .24, yy + .24, CH_Z + 2.55
    rr = (a1 - a0) * .28
    hd = cusped([(a0 + rr, zs, rr), (yy, zs + rr * 1.05, rr), (a1 - rr, zs, rr)], (yy, zs), 24)   # noqa: F821
    h2 = len(hd) // 2
    for j, poly in enumerate(([(a0 - .05, CH_Z + 1.0), (a0, CH_Z + 1.0)] + hd[:h2 + 1] + [(yy, CH_Z + 3.4), (a0 - .05, CH_Z + 3.4)],
                              [(yy, CH_Z + 3.4)] + hd[h2:] + [(a1, CH_Z + 1.0), (a1 + .05, CH_Z + 1.0), (a1 + .05, CH_Z + 3.4)])):
        g("oak_dark", bevel(prism(f"reredos_frame_{k}_{j}", poly, "x", RX + .04, .08), .006, 2))
    pin = lathe(f"reredos_pinnacle_{k}", [(.05, 0), (.05, .25), (.035, .3), (0, .55)], (0, 0, 0), (0, 0, 1), 4, smooth=False)
    pin.location = (RX + .05, a0 - .025, CH_Z + 3.52)
    g("oak_dark", pin)
g("oak_dark", bevel(cube("reredos_cornice", RX - .32, -2.6, CH_Z + 3.4, RX + .14, 2.6, CH_Z + 3.52), .01))
# candlesticks: turned brass, two toppled, one standing with a stub of black wax
for k, (yy, down) in enumerate(((-1.0, False), (1.0, True), (.55, True))):
    cs = empty(f"candlestick_{k}", (ALT_X + (.1 if not down else .25), yy, CH_Z + .16 + 1.04), "node")
    ps = [lathe(f"candlestick_{k}_body", [(.0, 0), (.1, 0), (.1, .015), (.085, .03), (.03, .07), (.022, .12), (.035, .16), (.02, .2), (.02, .38),
                                         (.038, .42), (.02, .46), (.02, .54), (.06, .58), (.06, .6), (.022, .62)], (0, 0, 0), (0, 0, 1), 16)]
    wh = .1 if k == 0 else .26
    ps.append(lathe(f"candlestick_{k}_wax", [(.021, 0), (.021, wh), (.017, wh + .01), (.0, wh + .01)], (0, 0, .6), (0, 0, 1.6), 12))
    for i_, p_ in enumerate(ps):
        g("brass" if i_ == 0 else "wax", p_)
        p_.parent = cs
    if down:
        cs.rotation_euler = (R.choice((-1, 1)) * 1.5, 0, R.uniform(0, 3))
        cs.location.z += .085
# the pulpit, north of the chancel step: an octagonal stone drum of arcaded panels on a moulded stem, its stair
PX, PY = CH_X + 1.0, 3.7
g("stone", lathe("pulpit_stem", [(.32, 0), (.32, .12), (.26, .18), (.2, .25), (.2, 1.2), (.26, 1.3), (.5, 1.45), (.72, 1.6), (0, 1.6)], (PX, PY, 0), (PX, PY, 1), 8, smooth=False))
for k in range(8):
    mid_a = 2 * math.pi * (k + .5) / 8
    w_ = 2 * .74 * math.sin(math.pi / 8)
    pnl = empty(f"pulpit_side_{k}", (PX + .7 * math.cos(mid_a), PY + .7 * math.sin(mid_a), 1.6), "node")
    pnl.rotation_euler.z = mid_a
    for j, (u0, u1) in enumerate(((-w_ / 2, -w_ / 2 + .05), (w_ / 2 - .05, w_ / 2))):
        g("stone", bevel(cube(f"pulpit_stile_{k}_{j}", -.06, u0, 0, .06, u1, 1.1), .008)).parent = pnl
    g("stone", bevel(cube(f"pulpit_face_{k}", -.04, -w_ / 2, 0, .0, w_ / 2, 1.0), .004)).parent = pnl
    g("stone", bevel(cube(f"pulpit_cap_{k}", -.09, -w_ / 2 - .02, 1.0, .09, w_ / 2 + .02, 1.1), .01)).parent = pnl
    arc = arch_pts(-w_ / 2 + .07, w_ / 2 - .07, .62, 8, .8)
    tr = prism(f"pulpit_arch_{k}", [(-w_ / 2 + .05, .14), (-w_ / 2 + .07, .14), (-w_ / 2 + .07, .62)] + arc[1:-1] +
               [(w_ / 2 - .07, .62), (w_ / 2 - .07, .14), (w_ / 2 - .05, .14), (w_ / 2 - .05, 1.0), (-w_ / 2 + .05, 1.0)], "x", .015, .04)
    g("stone", bevel(tr, .004)).parent = pnl
for k in range(9):
    g("stone", bevel(cube(f"pulpit_stair_{k}", PX + .55 + k * .27, PY + .45, 0, PX + .85 + k * .27, PY + 1.15, 2.7 - k * .3), .01))
# the lectern, south of the step: a turned brass stand with a sloped desk and a rotted bible open on it
LX, LY = CH_X + .9, -3.6
g("brass", lathe("lectern", [(.0, 0), (.24, 0), (.24, .03), (.18, .06), (.06, .12), (.045, .2), (.06, .3), (.035, .35), (.035, 1.0), (.06, 1.04), (.08, 1.08), (0, 1.08)], (LX, LY, 0), (LX, LY, 1), 16))
ld = empty("lectern_desk", (LX, LY, 1.12), "node")
ld.rotation_euler.y = math.radians(-28)
g("brass", bevel(cube("lectern_board", -.26, -.34, 0, .26, .34, .02), .006)).parent = ld
g("brass", bevel(cube("lectern_lip", .24, -.34, 0, .27, .34, .06), .004)).parent = ld
bib = make_book("lectern_bible", .32, .24, .08, open_=1.0, grp="books")       # noqa: F821
bib.parent = ld
bib.rotation_euler = (0, math.radians(-90), 0)
bib.location = (.0, 0, .025)
# hanging coronas: iron rings of candle cups on long chains down the nave, low over the pews (in the view from the aisle)
CORONAS = ((-12.5, -2.4, 3.5), (-18.5, 2.6, 4.3))
for k, (x, CY, zc) in enumerate(CORONAS):
    g("iron", curve(f"corona_{k}", [(x + 1.1 * math.cos(2 * math.pi * i / 48), CY + 1.1 * math.sin(2 * math.pi * i / 48), zc) for i in range(49)], .03))
    g("iron", curve(f"corona_{k}_lo", [(x + 1.1 * math.cos(2 * math.pi * i / 48), CY + 1.1 * math.sin(2 * math.pi * i / 48), zc - .14) for i in range(49)], .018))
    for i in range(12):
        a = 2 * math.pi * i / 12
        cx_, cy_ = x + 1.1 * math.cos(a), CY + 1.1 * math.sin(a)
        g("iron", lathe(f"corona_{k}_cup_{i}", [(.0, 0), (.025, 0), (.05, .05), (.05, .07), (.04, .07)], (cx_, cy_, zc), (cx_, cy_, zc + 1), 10))
        g("iron", curve(f"corona_{k}_spike_{i}", [(cx_, cy_, zc - .14), (cx_, cy_, zc)], .008))
        if i % 3 == 0:
            g("iron", curve(f"corona_{k}_chain_{i}", [(cx_, cy_, zc), (x, CY, zc + 2.2)], .007))
    g("iron", curve(f"corona_{k}_chain", [(x, CY, zc + 2.2), (x, CY, CLER_TOP + 3)], .012))
# one has fallen: bent on the floor in the aisle, its chain snaked across the flags
fx = -15.2
g("iron", curve("corona_fallen", [(fx + 1.0 * math.cos(2 * math.pi * i / 36) * (1 + .12 * math.sin(i * .9)), .25 + .8 * math.sin(2 * math.pi * i / 36), .03 + .05 * max(0, math.sin(i * .5))) for i in range(37)], .03))
g("iron", curve("corona_fallen_chain", [(fx + 1.0, .25, .02), (fx + 1.8, .9, .02), (fx + 2.6, .3, .02), (fx + 3.5, .7, .02)], .01))

# ------------------------------------------------------------------ the vestry
VT = 3.6                                                 # its screen's height


def screen_run(nm, y0, y1, z0=0.0, z1=VT):
    """A run of the vestry's oak screen: boarded back, stiles and rails standing proud of it."""
    g("oak_dark", bevel(cube(f"{nm}_back", VX1, y0, z0, VX1 + .05, y1, z1), .004))
    n_ = max(1, int((y1 - y0) / .55))
    for k in range(n_ + 1):
        yy = y0 + (y1 - y0) * k / n_
        g("oak_dark", bevel(cube(f"{nm}_stile_{k}", VX1 + .05, yy - .04, z0, VX1 + .1, yy + .04, z1), .006))
    for zz in (z0 + .12, z0 + .95, z1 - .15):
        if z0 < zz < z1:
            g("oak_dark", bevel(cube(f"{nm}_rail_{zz:.2f}", VX1 + .05, y0, zz - .05, VX1 + .1, y1, zz + .05), .006))


screen_run("vscreen_a", VY0 - .1, 6.6)
screen_run("vscreen_b", 7.6, VY1 + .1)
screen_run("vscreen_head", 6.6, 7.6, 2.3, VT)
dh = arch_pts(6.6, 7.6, 1.95, 8, .8)
g("oak_dark", bevel(prism("vscreen_door_arch", [(6.6, 1.95)] + dh[1:-1] + [(7.6, 1.95), (7.6, 2.31), (6.6, 2.31)], "x", VX1 + .07, .1), .006))
vc = _sweep("vscreen_cap", [(-.06, 0), (.12, 0), (.12, .05), (.09, .08), (.04, .1), (-.06, .1)], VY1 - VY0 + .3, "y")   # noqa: F821
vc.location = (VX1 + .03, (VY0 + VY1) / 2, VT)
g("oak_dark", vc)
g("plaster", cube("vestry_south", VX0 - .5, AW, 0, VX1, VY0, AISLE_TOP))
g("plaster", cube("vestry_west", VX0 - 2.4, VY0 - .2, 0, VX0, CW + .5, AISLE_TOP))
# the shelves: four bookcase bays across the west wall, the third (from the south) the hidden door, hinged at its south
BAYS = [(VY0 + .1, 6.6), (6.6, DOOR_Y0 - .02), (DOOR_Y0, DOOR_Y1), (DOOR_Y1 + .02, VY1 - .1)]
SHELVES = [.92, 1.34, 1.76, 2.18, 2.6]
TOP = 3.1
door = empty("hidden_door", (SHELF_X, DOOR_Y0, 0), "node")
bpy.context.view_layer.update()
book_objs = []
FORBIDDEN = []


def fill_shelf(nm, y0, y1, z, hmax, par=None):
    """Books along a shelf (their spines to the room, +x): real sizes, some leaning, gaps."""
    y = y0 + .015
    out = []
    i = 0
    while y < y1 - .05:
        if R.random() < .05:                                                     # a gap
            y += R.uniform(.06, .16)
            continue
        if R.random() < .05 and y + .34 < y1:                                    # a stack lying flat
            zz = z
            Hs = R.uniform(.22, .3)
            for j in range(R.choice((2, 3, 4))):
                Ts = R.uniform(.03, .06)
                if zz + Ts > z + hmax:
                    break
                bk = make_book(f"{nm}_flat_{i}_{j}", Hs - j * .01, R.uniform(.15, .2), Ts, bands=3)   # noqa: F821
                bk.rotation_euler = (math.pi / 2, 0, R.uniform(-.06, .06))
                bk.location = (SHELF_X - .04, y + .02 + Hs, zz + Ts / 2)
                out.append(bk)
                zz += Ts
            y += Hs + .03
            i += 1
            continue
        kind = R.random()
        H_, W_, T_ = ((R.uniform(.2, .24), R.uniform(.14, .17), R.uniform(.02, .045)) if kind < .55 else
                      (R.uniform(.27, .32), R.uniform(.2, .24), R.uniform(.035, .07)) if kind < .9 else
                      (R.uniform(.36, .41), R.uniform(.25, .28), R.uniform(.05, .085)))
        H_ = min(H_, hmax)
        lean = R.uniform(.12, .3) if R.random() < .07 else 0.0
        step = T_ + (H_ * math.sin(lean) if lean else 0)
        if y + step > y1 - .02:
            break
        bk = make_book(f"{nm}_{i}", H_, W_, T_, bands=R.choice((3, 4, 5)))     # noqa: F821
        bk.location = (SHELF_X - .03 - R.uniform(0, .035), y + T_ / 2 + (H_ * math.sin(lean) if lean else 0), z)
        bk.rotation_euler = (-lean, 0, R.uniform(-.02, .02))
        out.append(bk)
        y += step + R.uniform(.0, .004)
        i += 1
    bpy.context.view_layer.update()
    for b in out:
        if par:
            parent_keep(b, par)
    return out


for bi, (y0, y1) in enumerate(BAYS):
    cs = make_case(f"case_{bi}", y1 - y0, Hc=TOP, Dc=SHELF_X - VX0, shelves=SHELVES)   # noqa: F821
    cs.location = (SHELF_X, (y0 + y1) / 2, 0)
    bpy.context.view_layer.update()
    par = door if bi == 2 else None
    if par:
        parent_keep(cs, door)
    for si, z in enumerate(SHELVES):
        hmax = (SHELVES + [TOP - .2])[si + 1] - z - .04
        if bi == 1 and si == 1:                           # the cipher book's shelf: a gap where it is drawn out
            book_objs += fill_shelf(f"bk_{bi}_{si}a", y0 + .03, 6.98, z, hmax, par) + fill_shelf(f"bk_{bi}_{si}b", 7.18, y1 - .03, z, hmax, par)
            continue
        if (bi, si) in ((0, 2), (3, 1), (1, 3), (3, 3)):  # room for a forbidden tome
            yy = (y0 + y1) / 2 + (.2 if bi == 0 else -.25)
            book_objs += fill_shelf(f"bk_{bi}_{si}a", y0 + .03, yy - .1, z, hmax, par) + fill_shelf(f"bk_{bi}_{si}b", yy + .1, y1 - .03, z, hmax, par)
            continue
        book_objs += fill_shelf(f"bk_{bi}_{si}", y0 + .03, y1 - .03, z, hmax, par)
# the record book in cipher: a thick ledger with brass corners and a clasp, half drawn out of the row
CIPHER = make_book("cipher_book", .40, .27, .075, grp="cipher", corners=True, clasp=True, bands=5)   # noqa: F821
CIPHER.location = (SHELF_X + .1, 7.08, SHELVES[1])
# the forbidden tomes that wake under the pointer: two great books on the reading desk, two on the shelves
DX, DY = VX0 + 1.9, 6.15
dk = empty("vestry_desk", (DX, DY, 0), "node")
for k, (lx, ly) in enumerate(((-.38, -.52), (.38, -.52), (-.38, .52), (.38, .52))):
    g("oak_dark", lathe(f"vdesk_leg_{k}", [(.03, 0), (.03, .05), (.022, .08), (.03, .3), (.022, .55), (.03, .7), (.032, .78)], (lx, ly, 0), (lx, ly, 1), 10)).parent = dk
g("oak_dark", bevel(cube("vdesk_frame", -.42, -.56, .72, .42, .56, .8), .006)).parent = dk
g("oak_dark", bevel(cube("vdesk_top", -.46, -.6, .8, .46, .6, .84), .01)).parent = dk
g("oak_dark", bevel(cube("vdesk_stretcher", -.36, -.5, .12, .36, .5, .15), .005)).parent = dk
for k, (nm, place) in enumerate((("forbidden_necronomicon", (1, 3)), ("forbidden_eibon", (3, 3)), ("forbidden_unaussprechlichen", (0, 2)), ("forbidden_goules", (3, 1)))):
    # each great tome stands out of its row, taller and blacker than the books round it, iron-bound
    bi, si = place
    y0, y1 = BAYS[bi]
    yy = (y0 + y1) / 2 + (.2 if bi == 0 else -.25)
    Hb, Wb, Tb = ((.41, .3, .11), (.38, .28, .09), (.4, .28, .1), (.39, .27, .095))[k]
    e = make_book(nm, Hb, Wb, Tb, grp="forbidden", corners=True, clasp=(k % 2 == 0), bands=5)   # noqa: F821
    e.location = (SHELF_X - .01, yy, SHELVES[si])
    FORBIDDEN.append(e)
# a vestment press with quatrefoil-pierced doors (as the references), black candle stubs melted to its top
VPX0, VPX1, VPY = VX1 - 2.0, VX1 - .3, VY1 - .62
g("oak_dark", bevel(cube("vpress_body", VPX0, VPY, .1, VPX1, VY1 - .05, 1.05), .008))
vp = _sweep("vpress_plinth", [(-.32, 0), (.3, 0), (.3, .08), (.28, .1), (-.32, .1)], VPX1 - VPX0 + .04, "x")   # noqa: F821

vp.location = ((VPX0 + VPX1) / 2, VY1 - .35, 0)
g("oak_dark", vp)
g("oak_dark", bevel(cube("vpress_top", VPX0 - .04, VPY - .04, 1.05, VPX1 + .04, VY1, 1.09), .01))
for k in range(3):
    x0 = VPX0 + .05 + k * (VPX1 - VPX0 - .1) / 3
    x1 = x0 + (VPX1 - VPX0 - .1) / 3 - .02
    g("oak_dark", bevel(cube(f"vpress_door_{k}", x0, VPY - .025, .16, x1, VPY, 1.0), .006))
    qx, qz = (x0 + x1) / 2, .62
    up = cusped([(qx - .07, qz, .07), (qx, qz + .07, .07), (qx + .07, qz, .07)], (qx, qz), 20)   # noqa: F821
    ring = up + [(u, 2 * qz - z) for (u, z) in reversed(up)][1:-1]
    g("dark", prism(f"vpress_quatrefoil_{k}", ring, "y", VPY - .03, .012))
    g("brass", cyl(f"vpress_knob_{k}", .012, (x1 - .05, VPY - .025, .55), (x1 - .05, VPY - .05, .55), 10))
for k in range(5):
    hh = R.uniform(.05, .2)
    cx_ = VPX0 + .3 + k * .28
    g("wax", lathe(f"vestry_candle_{k}", [(.03, 0), (.026, .01), (.024, hh), (.016, hh + .01), (0, hh + .012)], (cx_, VY1 - .35, 1.09), (cx_, VY1 - .35, 2.09), 12))
# a Gothic chair by the desk: turned legs, the back legs running up into the back
ch = empty("vestry_chair", (DX + .7, DY - .1, 0), "node")
for p_ in (bevel(cube("vchair_seat", -.22, -.22, .44, .22, .22, .48), .008), bevel(cube("vchair_back_top", .17, -.23, 1.02, .23, .23, 1.1), .008),
           bevel(cube("vchair_back_mid", .18, -.2, .62, .22, .2, .66), .006)):
    g("oak_dark", p_).parent = ch
for k, (lx, ly) in enumerate(((-.19, -.19), (-.19, .19), (.19, -.19), (.19, .19))):
    tall = lx > 0
    prof = [(.022, 0), (.022, .06), (.016, .1), (.022, .25), (.018, .44)] + ([(.02, .7), (.016, 1.0), (.024, 1.12), (0, 1.15)] if tall else [(0, .45)])
    g("oak_dark", lathe(f"vchair_leg_{k}", prof, (lx, ly, 0), (lx, ly, 1), 10)).parent = ch
ch.rotation_euler.z = .5
# behind the hidden door: a stone doorway into a black stair well, the newel stair going down
WELL_X0 = VX0 - 2.3
g("stone", bevel(cube("well_jamb_s", WELL_X0, DOOR_Y0 - .6, 0, VX0 + .01, DOOR_Y0 - .03, TOP + .2), .01))
g("stone", bevel(cube("well_jamb_n", WELL_X0, DOOR_Y1 + .03, 0, VX0 + .01, DOOR_Y1 + .7, TOP + .2), .01))
g("stone", bevel(cube("well_head", WELL_X0, DOOR_Y0 - .6, 2.3, VX0 + .01, DOOR_Y1 + .7, TOP + .2), .01))
stair = make_stair("stair", turns=2.0, R_=.95)                                  # noqa: F821
stair.location = (VX0 - 1.15, (DOOR_Y0 + DOOR_Y1) / 2, -.02)
stair.rotation_euler.z = math.radians(10)

# ------------------------------------------------------------------ dust sheets over some pews, rubble, glass, webs
dg = bpy.context.evaluated_depsgraph_get()
for (p, x, y0, y1, covered) in PEWS:
    if not covered:
        continue
    nm = p.name + "_sheet"
    ya, yb = sorted((y0, y1))
    ya, yb = ya - .35, yb + .35
    xa, xb = x - .9, x + .55
    NX, NY = 22, 40
    hits = np.zeros((NX + 1, NY + 1))
    for i in range(NX + 1):
        for j in range(NY + 1):
            o = Vector((xa + (xb - xa) * i / NX, ya + (yb - ya) * j / NY, 2.0))
            ok, loc, *_ = sc.ray_cast(dg, o, Vector((0, 0, -1)))
            hits[i, j] = loc.z if ok else 0
    z = np.maximum(hits + .015, 0)
    zz = z.copy()
    for it in range(40):                                  # the cloth relaxes between the high points, never through them
        avg = zz.copy()
        avg[1:-1, 1:-1] = (zz[:-2, 1:-1] + zz[2:, 1:-1] + zz[1:-1, :-2] + zz[1:-1, 2:]) / 4
        zz = np.maximum(z, avg * .985 + zz * .015 - .006)
    zz = np.maximum(zz, .01)
    ns = np.array([[R.uniform(-.01, .01) for j in range(NY + 1)] for i in range(NX + 1)])
    vs = [(xa + (xb - xa) * i / NX + ns[i, j], ya + (yb - ya) * j / NY, zz[i, j] + abs(ns[i, j])) for i in range(NX + 1) for j in range(NY + 1)]
    fs = [(i * (NY + 1) + j, (i + 1) * (NY + 1) + j, (i + 1) * (NY + 1) + j + 1, i * (NY + 1) + j + 1) for i in range(NX) for j in range(NY)]
    sh = g("sheet", mesh_ob(nm, vs, fs, smooth=True))
    m = sh.modifiers.new("sub", "SUBSURF")
    m.levels = m.render_levels = 1
def chunk(name, s_):
    """A broken lump of plaster or stone: an icosphere pushed out of round and flattened, its faces left sharp."""
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s_)
    for v in bm.verts:
        v.co *= R.uniform(.65, 1.25)
        v.co.z = max(v.co.z * R.uniform(.35, .6), -s_ * .05)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return link(bpy.data.objects.new(name, me))


# fallen plaster and stone in heaps under the broken clerestory and the apse
for k in range(140):
    if k < 70:
        cx, cy, rr = R.choice([(-9.5, -3.6, 1.6), (-17.4, 3.9, 1.2), (-26.5, 1.5, 1.8), (-2.5, -4.5, 1.0)])
    else:
        cx, cy, rr = R.uniform(-28, -2), R.choice((-1, 1)) * R.uniform(4.8, 9), 3
    a, d = R.uniform(0, 6.28), R.random() ** 1.5 * rr
    s_ = R.uniform(.03, .14) * (1.0 if k < 70 else .7)
    x, y = cx + d * math.cos(a), cy + d * math.sin(a)
    zf = CH_Z if (x < CH_X and abs(y) < AW) else 0
    rb = g("rubble", chunk(f"rubble_{k}", s_))
    rb.location = (x, y, zf)
    rb.rotation_euler = (R.uniform(-.3, .3), R.uniform(-.3, .3), R.uniform(0, 6.28))
# broken glass under the apse's empty lancet and in the chancel
for k in range(90):
    a, d = R.uniform(0, 6.28), R.random() ** 1.2 * 2.0
    x, y = X_W - 2.6 + d * math.cos(a) * 1.0 + 1.2, d * math.sin(a) * .9
    s_ = R.uniform(.02, .09)
    sh = g("shard", mesh_ob(f"shard_{k}", [(0, 0, 0), (s_, R.uniform(-s_, s_) * .5, 0), (R.uniform(0, s_), s_ * R.uniform(.5, 1.2), 0)], [(0, 1, 2)], "room"))
    sh.location = (x, y, CH_Z + .004)
    sh.rotation_euler = (R.uniform(-.1, .1), R.uniform(-.1, .1), R.uniform(0, 6.28))
# cobwebs: grey strands across the corners of the shelves, the pews' ends, the coronas' chains
for k in range(60):
    if k < 20:
        y_ = R.choice([b[0] for b in BAYS] + [b[1] for b in BAYS])
        a = Vector((SHELF_X + .02, y_, R.uniform(.3, 3.0)))
        b_ = a + Vector((R.uniform(.05, .35), R.uniform(-.3, .3), R.uniform(-.3, .3)))
    elif k < 45:
        p, x, y0, y1, cov = R.choice(PEWS)
        a = Vector((x + .25, y1, 1.0))
        b_ = Vector((x + 1.12 - .3, y1 + R.uniform(-.1, .1), R.uniform(.5, 1.0)))
    else:
        a = Vector((R.choice((-6, -12, -18)) + R.uniform(-1, 1), R.uniform(-1, 1), R.uniform(7.6, 9.5)))
        b_ = a + Vector((R.uniform(-.8, .8), R.uniform(-.8, .8), R.uniform(-.5, .5)))
    mid = (a + b_) / 2 + Vector((0, 0, -.04 * (a - b_).length))
    g("web", curve(f"web_{k}", [tuple(a), tuple(mid), tuple(b_)], .0012))
# the coronas hung with webs: grey strands from the ring up the chains and across between them, sagging, thick with dust
for ci_, (x, CY, zc) in enumerate(CORONAS):
    for k in range(70):
        a1 = R.uniform(0, 6.28)
        a = Vector((x + 1.1 * math.cos(a1), CY + 1.1 * math.sin(a1), zc))
        if k % 3 == 0:                                       # up toward the chains' meeting
            t = R.uniform(.2, .8)
            b_ = a.lerp(Vector((x, CY, zc + 2.2)), t)
        else:                                                # across to the ring nearby
            a2 = a1 + R.uniform(.3, 1.2)
            b_ = Vector((x + 1.1 * math.cos(a2), CY + 1.1 * math.sin(a2), zc + R.uniform(-.14, .3)))
        mid = (a + b_) / 2 + Vector((0, 0, -.08 * (a - b_).length - R.uniform(0, .06)))
        g("web", curve(f"web_corona_{ci_}_{k}", [tuple(a), tuple(mid), tuple(b_)], .0022))

print("BUILT", len(bpy.data.objects), "objects")

# ------------------------------------------------------------------ materials
if not CLAYMODE:
    exec(compile((SRC_DIR / "churchin_mats.py").read_text(encoding="utf8"), "churchin_mats", "exec"))
for o in G["glass"]:
    o.visible_shadow = False if CLAYMODE else o.visible_shadow
# the east wall, the roofs and the ceilings never show to the camera
for o in bpy.data.objects:
    if o.get("tag") == "shell":
        o.visible_camera = False

# ------------------------------------------------------------------ light
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
for dev in ("OPTIX", "CUDA"):
    try:
        prefs.compute_device_type = dev
        prefs.get_devices()
        for d_ in prefs.devices:
            d_.use = d_.type == dev
        sc.cycles.device = "GPU"
        break
    except Exception:
        continue
sc.cycles.samples = int(os.environ.get("SAMPLES", 64))
sc.cycles.adaptive_threshold = .005 if sc.cycles.samples >= 512 else .02
sc.render.resolution_percentage = int(os.environ.get("PCT", 100))
sc.cycles.use_denoising = True
sc.cycles.max_bounces = 8
sc.cycles.volume_bounces = 1
sc.view_settings.view_transform = "AgX"
sc.view_settings.exposure = float(os.environ.get("EXPO", 1.1))
sc.view_settings.look = "AgX - Medium High Contrast" if not CLAYMODE else "None"
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (.32, .36, .45, 1)           # a dim dusk sky outside the windows
bg.inputs["Strength"].default_value = .55
SUN_AZ, SUN_EL = math.radians(float(os.environ.get("SUN_AZ", 274))), math.radians(float(os.environ.get("SUN_EL", 7)))
# azimuth from north clockwise: 270 is due west; the sun low in the west, in through the apse, down the nave
sun_dir = Vector((math.sin(SUN_AZ) * math.cos(SUN_EL), math.cos(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_EL)))
sd = bpy.data.lights.new("sunset", "SUN")
sd.energy, sd.angle = float(os.environ.get("SUN_E", 9.0)), math.radians(1.0)
sd.color = (1.0, .62, .34)
sun = bpy.data.objects.new("sunset", sd)
sun.rotation_euler = (-sun_dir).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(sun)
# the sky's cool light through the north clerestory, soft
for k, x in enumerate((-4.0, -12.0, -20.0)):
    ad = bpy.data.lights.new(f"sky_{k}", "AREA")
    ad.energy, ad.size, ad.color = 2600.0, 4.0, (.62, .7, .9)
    al = bpy.data.objects.new(f"sky_{k}", ad)
    al.location = (x, AW + 3, CLER_TOP - 1)
    al.rotation_euler = Vector((0, -1, -.6)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(al)
# the vestry: a little sky through the boards' gaps and the bounce off the nave: a low cool fill, and a dim warm one
vd = bpy.data.lights.new("vestry_fill", "AREA")
vd.energy, vd.size, vd.color = 420.0, 3.0, (.72, .74, .8)
vl = bpy.data.objects.new("vestry_fill", vd)
vl.location = (VX1 - .5, (VY0 + VY1) / 2, 5.5)
vl.rotation_euler = Vector((-1, 0, -1.2)).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(vl)
vs_ = bpy.data.lights.new("vestry_slit", "SPOT")
vs_.energy, vs_.spot_size, vs_.spot_blend, vs_.color, vs_.shadow_soft_size = 600.0, math.radians(14), .6, (1.0, .6, .35), .05
vsl = bpy.data.objects.new("vestry_slit", vs_)
vsl.location = (VX1 - 2.6, CW + .3, 3.9)                 # a shaft through a gap in the boarded window across the shelves
vsl.rotation_euler = (Vector((SHELF_X + .2, 6.9, 1.4)) - vsl.location).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(vsl)
# the ankh catches a shaft from the south clerestory: a narrow warm beam down through the dust onto the altar, the gilt lit
ANKH_TOP = ak.location + Vector((0, 0, 1.6))
asd = bpy.data.lights.new("ankh_shaft", "SPOT")
asd.energy, asd.spot_size, asd.spot_blend, asd.color, asd.shadow_soft_size = float(os.environ.get("ANKH_E", 26000)), math.radians(7), .35, (1.0, .72, .42), .08
asl = bpy.data.objects.new("ankh_shaft", asd)
asl.location = (ALT_X + 6.5, -AW - .2, CLER_TOP - .5)
asl.rotation_euler = (ANKH_TOP - asl.location).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(asl)
if not CLAYMODE:
    # dust in the air: a thin volume over the nave so the sun draws shafts
    vol = cube("air", -38, -CW, 0, 4, CW, CLER_TOP, "shell")
    vol.visible_camera = True
    vm = bpy.data.materials.new("air")
    vm.use_nodes = True
    nt = vm.node_tree
    nt.nodes.remove(nt.nodes["Principled BSDF"])
    pv = nt.nodes.new("ShaderNodeVolumePrincipled")
    pv.inputs["Density"].default_value = float(os.environ.get("AIR", .006))
    pv.inputs["Anisotropy"].default_value = .55
    pv.inputs["Color"].default_value = (.85, .82, .78, 1)
    nt.links.new(pv.outputs[0], nt.nodes["Material Output"].inputs["Volume"])
    vol.data.materials.clear()
    vol.data.materials.append(vm)
    vol.visible_shadow = False
    vol["tag"] = "air"

# ------------------------------------------------------------------ cameras
W, Hh = 2560, 1440
# (the owner: "why the fuck does the cellar open uip in a fucking attick?") both cameras at a man's eye: the nave from
# just inside the doors, standing in the centre aisle as Blake comes up out of the cellar, looking west down it to the
# altar and the ankh, near level; the vestry in front of its shelves. The same turn (PITCH) for both; the nave's lens a
# little wider (a man standing in the room, not a long lens from the roof)
FOV_Y = FOV_V = math.radians(float(os.environ.get("FOV_V", 21.2)))
FOV_N = math.radians(float(os.environ.get("FOV_N", 30.0)))
PITCH = math.radians(float(os.environ.get("PITCH", 2)))
fwd = Vector((-math.cos(PITCH), 0, -math.sin(PITCH)))
ROT = fwd.to_track_quat("-Z", "Y")
NAVE_EYE = Vector([float(v) for v in os.environ.get("NAVE_EYE", "-.5,.7,1.75").split(",")])
VEST_T = Vector((SHELF_X, 7.35, 1.55))
VEST_D = float(os.environ.get("VEST_D", 6.4))
CAMS = {"nave": NAVE_EYE, "vestry": VEST_T - fwd * VEST_D}
CAMS["vestry_open"] = CAMS["vestry"]
FOVS = {"nave": FOV_N, "vestry": FOV_V, "vestry_open": FOV_V}


def make_cam(pos):
    sc.render.resolution_x, sc.render.resolution_y = W, Hh
    cd = bpy.data.cameras.new("cam")
    cd.sensor_fit, cd.angle_y = "VERTICAL", FOV_Y
    cd.clip_start, cd.clip_end = .02, 400
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    cam.location = pos
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = ROT
    sc.camera = cam
    bpy.context.view_layer.update()
    return cam


def proj(cam, p):
    c = world_to_camera_view(sc, cam, Vector(p))
    return [round(c.x * W, 1), round((1 - c.y) * Hh, 1)]


def depth_near_far(cam):
    """Near and far of what the camera sees, from a ray grid (cheap; the page's depth prepass needs only the range)."""
    dg_ = bpy.context.evaluated_depsgraph_get()
    t = math.tan(FOV_Y / 2)
    zs = []
    for u in np.linspace(-1, 1, 41):
        for v in np.linspace(-1, 1, 25):
            d = ROT @ Vector((u * t * W / Hh, v * t, -1)).normalized()
            o_ = cam.location.copy()
            for _ in range(12):                                    # past what the camera never sees (the shell, the air)
                ok, loc, nrm, idx, ob, mx = sc.ray_cast(dg_, o_, d)
                if not ok:
                    break
                if ob.visible_camera and ob.get("tag") not in ("air", "shell"):
                    zs.append((loc - cam.location).dot(fwd))
                    break
                o_ = loc + d * .002
    return min(zs) * .7, max(zs) * 1.3, 41 * 25 - len(zs)


def write_json(k, cam, focus_pt, note):
    near, far, voids = depth_near_far(cam)
    cvi = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    mt = cvi @ cam.matrix_world
    hy = math.tan(FOV_Y / 2)
    hx = hy * W / Hh
    Pn = [0.0] * 16
    Pn[0], Pn[5] = 1 / hx, 1 / hy
    Pn[10], Pn[11], Pn[14] = -(far + near) / (far - near), -1, -2 * far * near / (far - near)
    qn = mt.to_quaternion()
    j = {"position": list(mt.translation), "quaternion": [qn.x, qn.y, qn.z, qn.w], "fov": math.degrees(FOV_Y), "aspect": W / Hh,
         "near": near, "far": far, "projectionMatrix": Pn, "matrixWorld": [mt[r][c] for c in range(4) for r in range(4)],
         "width": W, "height": Hh, "focus": [round(v) for v in proj(cam, focus_pt)], "core": [0, 0, W, Hh], "note": note, "shiftSign": "three"}
    pts = {}
    for nm in ["ankh", "cipher_book", "hidden_door", "vestry_screen_head", "pulpit"] + [e.name for e in FORBIDDEN]:
        o = bpy.data.objects.get(nm)
        if o:
            c = o.matrix_world.translation.copy()
            if o.type == "EMPTY" and o.children:
                bb = [ch.matrix_world @ Vector(v) for ch in o.children_recursive if ch.type == "MESH" for v in ch.bound_box]
                c = sum(bb, Vector()) / len(bb)
            pts[nm] = proj(cam, c)
    pts["vestry_way"] = proj(cam, (VX1 + .1, 7.1, 1.5))           # the doorway in the vestry's screen (the nave's way on)
    j["points"] = pts
    (OUT / f"{k}_camera.json").write_text(json.dumps(j))
    return voids


stats = {"objects": len(bpy.data.objects), "cams": {k: list(v) for k, v in CAMS.items()}}
for k in ONLY:
    if k not in CAMS:
        continue
    FOV_Y = FOVS[k]
    cam = make_cam(CAMS[k])
    opened = k == "vestry_open"
    CIPHER.hide_render = opened
    for ch_ in CIPHER.children_recursive:
        ch_.hide_render = opened
    door.rotation_euler.z = math.radians(-82) if opened else 0     # swung in toward the room, hinged at its south edge
    bpy.context.view_layer.update()
    voids = write_json(k, cam, (ak.location + Vector((0, 0, 1.2))) if k == "nave" else VEST_T, k)
    sc.render.filepath = str(OUT / f"{k}_{'clay' if CLAYMODE else 'render'}.png")
    sc.render.image_settings.file_format = "PNG"
    bpy.ops.render.render(write_still=True)
    stats[k] = {"voids": voids}
    print("RENDERED", k, voids)
(OUT / "stats.json").write_text(json.dumps(stats, indent=1))

if os.environ.get("GLB", "0") == "1":
    door.rotation_euler.z = 0
    CIPHER.hide_render = False
    KEEP = ["hidden_door", "cipher_book"] + [e.name for e in FORBIDDEN]
    def kept(o):
        while o:
            if o.name in KEEP:
                return True
            o = o.parent
        return False
    for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA") or o.get("tag") in ("air",) or o.name.startswith(("web_", "shard_"))
              or (o.type == "MESH" and o.get("tag") == "shell")]:
        bpy.data.objects.remove(o, do_unlink=True)
    dg_ = bpy.context.evaluated_depsgraph_get()
    for o in [o for o in bpy.data.objects if o.type == "CURVE"]:
        me_ = bpy.data.meshes.new_from_object(o.evaluated_get(dg_))
        mo = bpy.data.objects.new(o.name + "_m", me_)
        sc.collection.objects.link(mo)
        mo.matrix_world = o.matrix_world.copy()
        if o.parent:
            parent_keep(mo, o.parent)
        bpy.data.objects.remove(o, do_unlink=True)
    for o in bpy.data.objects:
        if o.type == "MESH":
            for m in list(o.modifiers):
                if m.type == "BEVEL":
                    o.modifiers.remove(m)
            o.data.materials.clear()
            o.data.materials.append(CLAY)
    # a card far behind the apse and up past the clerestory, so what the renders saw through the empty lancets (the
    # evening outside) has something to land on
    cube("backdrop_west", X_W - AW - 9, -30, -1, X_W - AW - 8.5, 30, 40, "room")
    cube("backdrop_up", -60, -30, CLER_TOP + 8, 20, 30, CLER_TOP + 8.5, "room")
    static = [o for o in bpy.data.objects if o.type == "MESH" and not kept(o)]
    for o in static:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
        if o.data.users > 1:
            o.data = o.data.copy()
    bpy.ops.object.select_all(action="DESELECT")
    for o in static:
        o.select_set(True)
    bpy.context.view_layer.objects.active = static[0]
    bpy.ops.object.convert(target="MESH")
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    bpy.context.view_layer.objects.active.name = "room"
    # each kept piece: its meshes joined into one under its node
    for nm in KEEP:
        e = bpy.data.objects.get(nm)
        ms = [c for c in e.children_recursive if c.type == "MESH"]
        if not ms:
            continue
        bpy.ops.object.select_all(action="DESELECT")
        for c in ms:
            mw = c.matrix_world.copy()
            c.parent = None
            c.matrix_world = mw
            c.select_set(True)
        bpy.context.view_layer.objects.active = ms[0]
        bpy.ops.object.convert(target="MESH")
        bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
        bpy.ops.object.join()
        j_ = bpy.context.view_layer.objects.active
        j_.name = nm + "_mesh"
        parent_keep(j_, e)
    for o in [o for o in bpy.data.objects if o.type == "EMPTY" and o.name not in KEEP]:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT / "churchin_render.glb"), export_format="GLB", export_apply=True, export_yup=True,
                              export_materials="NONE", export_normals=False)
    print("GLB written")
print("=== CHURCHIN ===", json.dumps(stats))
