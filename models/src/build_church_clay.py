"""The Starry Wisdom church on Federal Hill, Providence, 1935, at sunset: grey clay, measured.

From "The Haunter of the Dark" and observer.md: a huge dark stone Gothic Revival church with a tall tapering
louvred steeple, on a raised, weed-grown plateau above crowded old streets, ringed by a rusty iron fence.
Blake gets in by slipping through a gap in the fence and climbing in at a cellar window low in the
foundation. The facade (tower, portal, great window) faces east, towards Blake's window on College Hill two
miles off; the sun sets behind it.

Metres, Z up (Y up in the glTF). X east, Y north. Origin: street level under the facade's centre.
Church 19 m wide, 36 m long plus the apse, nave ridge 24.5 m, steeple tip 60 m above the plateau's foot.
Plateau 3 m above the street, behind a stone retaining wall; the fence on a curb at its foot.

Cameras: wide (tilt-shift diorama, from the east-north-east, 35 degrees down, fov 21.2, like study2) and
bino (what Blake's field glasses see: 3200 m east, 25 m up, looking at the tower).
Hover nodes: crow (crow_head, crow_wing_l, crow_wing_r) on the fence by the gap; stray_cat (stray_cat_head,
stray_cat_tail) on the retaining wall; shutter_loose (hinge) on the house across the street; shop_sign
(swings from its bracket) on the corner shop.

Run:  blender -b -P models/src/build_church_clay.py   (ONLY=wide,bino,top,north,gap,hover SAMPLES=128 GLB=1)
Then: python models/src/church_png.py; python models/src/sheet_church_clay.py
Writes models/preview/church2/ and models/church.glb.
"""
import json
import math
import os
import random
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from bpy_extras.object_utils import world_to_camera_view
import sys as _sys
_sys.path.insert(0, str(Path(__file__).resolve().parent))
import church_parts as parts                                        # noqa: E402  the modelled window, railings, ashlar

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "preview" / "church2"
OUT.mkdir(parents=True, exist_ok=True)
rng = random.Random(1935)

PZ = 3.0                                   # plateau top
FZ = PZ + 1.2                              # church floor (top of the foundation)
CW, AW = 9.5, 5.0                          # half-width over the aisles; half-width of the nave
X_FRONT, X_BACK = 0.0, -32.0               # facade plane; west end of the nave (apse beyond)
AISLE_EAVE, CLER_EAVE, NAVE_APEX = FZ + 8, FZ + 13.8, FZ + 20.3
TW, T_FRONT = 3.0, 4.2                     # tower half-width; how far it stands out from the facade
TOWER_TOP, SPIRE_TIP = FZ + 28, FZ + 55.8
PLAT = (-42.0, 12.0, -19.0, 19.0)          # plateau x0, x1, y0, y1 (the retaining wall's faces)
FENCE = (-46.0, 15.5, -22.5, 22.5)         # fence line
FENCE_H = 1.8

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
CLAY = bpy.data.materials.new("clay")
CLAY.use_nodes = True
_b = CLAY.node_tree.nodes["Principled BSDF"]
_b.inputs["Base Color"].default_value = (.46, .46, .46, 1)
_b.inputs["Roughness"].default_value = .65
CUT = bpy.data.collections.new("cutters")
sc.collection.children.link(CUT)


# ------------------------------------------------------------------ helpers
def link(ob, tag, coll=None):
    (coll or sc.collection).objects.link(ob)
    ob["tag"] = tag
    if ob.type in ("MESH", "CURVE") and not ob.data.materials:
        ob.data.materials.append(CLAY)
    return ob


def mesh_ob(name, vs, fs, tag, coll=None):
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    me.validate()
    return link(bpy.data.objects.new(name, me), tag, coll)


def cube(name, x0, y0, z0, x1, y1, z1, tag="church"):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    z0, z1 = min(z0, z1), max(z0, z1)
    vs = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    return mesh_ob(name, vs, fs, tag)


def prism(name, pts, depth, frame_m, tag="church", coll=None, w0=0.0):
    """A 2D outline (u, v) extruded along local w from w0 to w0+depth, placed by a 4x4 frame matrix."""
    n = len(pts)
    vs = [frame_m @ Vector((u, v, w0)) for u, v in pts] + [frame_m @ Vector((u, v, w0 + depth)) for u, v in pts]
    fs = [tuple(range(n))[::-1], tuple(range(n, 2 * n))] + [(i, (i + 1) % n, n + (i + 1) % n, n + i) for i in range(n)]
    ob = mesh_ob(name, [tuple(v) for v in vs], fs, tag, coll)
    bm = bmesh.new()
    bm.from_mesh(ob.data)
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    bm.to_mesh(ob.data)
    bm.free()
    return ob


def frame(origin, u, v):
    """A frame with local u, v in the given world directions, w = u x v."""
    u, v = Vector(u).normalized(), Vector(v).normalized()
    w = u.cross(v)
    m = Matrix((u, v, w)).transposed().to_4x4()
    m.translation = Vector(origin)
    return m


def cyl(name, r, a, b, seg=12, tag="church", r2=None):
    a, b = Vector(a), Vector(b)
    d = b - a
    bpy.ops.mesh.primitive_cone_add(vertices=seg, radius1=r, radius2=r if r2 is None else r2, depth=d.length)
    ob = bpy.context.object
    bpy.context.collection.objects.unlink(ob)
    ob.name = name
    ob.location = (a + b) / 2
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = d.to_track_quat("Z", "Y")
    return link(ob, tag)


def ball(name, r, loc, scale=(1, 1, 1), tag="church", seg=16):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r)
    ob = bpy.context.object
    bpy.context.collection.objects.unlink(ob)
    ob.name = name
    ob.location, ob.scale = loc, scale
    for p in ob.data.polygons:
        p.use_smooth = True
    return link(ob, tag)


def empty(name, loc, tag="node", parent=None):
    e = bpy.data.objects.new(name, None)
    link(e, tag)
    e.location = loc
    if parent:
        e.parent = parent
    return e


def arch(w, hs, r_k=.85, n=10):
    """A two-centred pointed arch outline: span w, springing at hs, radius r_k * w."""
    r = max(r_k * w, w / 2 + 1e-3)
    cx = w / 2 - r                                     # the right arc's centre (left of the right jamb)
    ta = math.acos(-cx / r)                            # angle where the right arc reaches x = 0
    right = [(cx + r * math.cos(t), hs + r * math.sin(t)) for t in np.linspace(0, ta, n)]
    left = [(-x, y) for x, y in reversed(right[:-1])]
    return [(-w / 2, 0), (w / 2, 0)] + right + left[1:] + [(-w / 2, hs)]


def arch_apex(w, hs, r_k=.85):
    r = max(r_k * w, w / 2 + 1e-3)
    cx = w / 2 - r
    return hs + math.sqrt(r * r - cx * cx)


WALLS = {}


def wall_window(wall, name, centre, u, w, hs, sill, depth=.45, mullions=1, tracery=True, louvres=False, r_k=.85):
    """A pointed window recessed `depth` into `wall` (cut by boolean), with mullions, a tracery ring, or louvres.
    centre: the point on the wall face at the sill's middle; u: along the face; the face's outward normal = u x Z."""
    u = Vector(u).normalized()
    nrm = u.cross(Vector((0, 0, 1)))
    m = frame(Vector(centre) + Vector((0, 0, 0)), u, (0, 0, 1))      # w axis = u x z = outward normal
    pts = arch(w, hs, r_k)
    prism(f"{name}_cut", pts, depth + .6, m, "cut", CUT, w0=-depth).hide_render = True
    WALLS.setdefault(wall, []).append(f"{name}_cut")
    apex = arch_apex(w, hs, r_k)
    for s in (-1, 1):
        prism(f"{name}_jamb_{'lr'[s > 0]}", [(s * w / 2, 0), (s * (w / 2 + .14), 0), (s * (w / 2 + .14), hs), (s * w / 2, hs)][::s], .1, m, "church")
    prism(f"{name}_sill", [(-w / 2 - .2, -.18), (w / 2 + .2, -.18), (w / 2 + .2, 0), (-w / 2 - .2, 0)], .22, m, "church", w0=-.05)
    hood = []
    for x, y in arch(w + .28, hs, (r_k * w + .14) / (w + .28))[2:-1]:
        hood.append((x, y))
    inner = list(reversed([(x, y) for x, y in pts[2:-1]]))
    prism(f"{name}_hoodmould", hood + inner, .12, m, "church")
    back = -depth + .02
    if louvres:
        for k in range(int(hs / .28)):
            z = .2 + k * .28
            prism(f"{name}_louvre_{k}", [(-w / 2, z), (w / 2, z), (w / 2, z + .06), (-w / 2, z + .16)], .7 * depth, m, "church", w0=-depth + .05)
    else:
        for k in range(mullions):
            x = -w / 2 + (k + 1) * w / (mullions + 1)
            prism(f"{name}_mullion_{k}", [(x - .06, 0), (x + .06, 0), (x + .06, hs + (apex - hs) * .45), (x - .06, hs + (apex - hs) * .45)], .14, m, "church", w0=back)
        if tracery and w > 1.0:
            rr = w * .22
            cy = hs + (apex - hs) * .62
            ring = [(rr * math.cos(t), cy + rr * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 17)[:-1]]
            ring_in = [(.75 * rr * math.cos(t), cy + .75 * rr * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 17)[:-1]]
            for i in range(16):
                j = (i + 1) % 16
                prism(f"{name}_trac_{i}", [ring[i], ring[j], ring_in[j], ring_in[i]], .12, m, "church", w0=back)
    return apex


# ------------------------------------------------------------------ the ground: streets, the plateau, the bank
TERRAIN = [(-1500, 0), (60, 0), (360, -20), (2200, -20), (3400, 18)]      # Federal Hill, the valley of downtown, College Hill


def terrain(x):
    for (xa, za), (xb, zb) in zip(TERRAIN, TERRAIN[1:]):
        if xa <= x <= xb:
            return za + (zb - za) * (x - xa) / (xb - xa)
    return TERRAIN[-1][1]


gv = [(x, y, z) for x, z in TERRAIN for y in (-1500, 1500)]
mesh_ob("ground", gv, [(2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1) for i in range(len(TERRAIN) - 1)], "ground")
x0, x1, y0, y1 = PLAT
cube("plateau", x0, y0, 0, x1, y1, PZ, "plateau")
for i, (a, b, c, d) in enumerate(((x0 - .15, y0 - .15, x1 + .15, y0 + .5), (x0 - .15, y1 - .5, x1 + .15, y1 + .15),
                                  (x0 - .15, y0, x0 + .5, y1), (x1 - .5, y0, x1 + .15, y1))):
    cube(f"retaining_coping_{i}", a, b, PZ, c, d, PZ + .25, "plateau")
# the wall's buttress piers every 4.5 m
for x in np.arange(x0 + 2, x1, 4.5):
    for s, y in ((-1, y0), (1, y1)):
        cube(f"wall_pier_{s}_{x:.0f}", x - .35, y, 0, x + .35, y + s * .45, PZ - .2, "plateau")
for y in np.arange(y0 + 2, y1, 4.5):
    if abs(y) > 2.2:
        cube(f"wall_pier_e_{y:.0f}", x1, y - .35, 0, x1 + .45, y + .35, PZ - .2, "plateau")
# the grass bank between the wall and the fence, sloping down to the curb
fx0, fx1, fy0, fy1 = FENCE
bank_v = [(fx0 + .4, fy0 + .4, .45), (fx1 - .4, fy0 + .4, .45), (fx1 - .4, fy1 - .4, .45), (fx0 + .4, fy1 - .4, .45),
          (x0, y0, 1.1), (x1, y0, 1.1), (x1, y1, 1.1), (x0, y1, 1.1)]
mesh_ob("bank", bank_v, [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)], "plateau")
cube("bank_base", fx0 + .4, fy0 + .4, 0, fx1 - .4, fy1 - .4, .45, "plateau")
# the old stair up through the east wall to the plateau, behind the locked gate
for k in range(12):
    z = (k + 1) * PZ / 12
    cube(f"wall_stair_{k}", x1 + 3.0 - k * .3, -1.6, 0, x1 + 3.3 - k * .3 if k < 11 else x1, 1.6, z, "plateau")
for s in (-1, 1):
    cube(f"wall_stair_cheek_{'lr'[s > 0]}", x1, s * 1.6, 0, x1 + 3.3, s * 2.0, PZ + .4, "plateau")
# streets: cobbled carriageway, curbs, sidewalks all round
cube("sidewalk_e", fx1 + .3, -60, 0, fx1 + 2.5, 60, .15, "street")
cube("street_e", fx1 + 2.5, -60, -.02, fx1 + 11, 60, .02, "street")
cube("sidewalk_e2", fx1 + 11, -60, 0, fx1 + 13, 60, .15, "street")
for s, fy in ((1, fy1), (-1, fy0)):
    cube(f"sidewalk_{s}", -70, fy + s * .3, 0, fx1 + 2.5, fy + s * 2.5, .15, "street")
    cube(f"street_{s}", -70, fy + s * 2.5, -.02, fx1 + 11, fy + s * 10, .02, "street")
    cube(f"sidewalk2_{s}", -70, fy + s * 10, 0, fx1 + 11, fy + s * 12, .15, "street")
cube("sidewalk_w", fx0 - 2.5, fy0 - 2.5, 0, fx0 - .3, fy1 + 2.5, .15, "street")
cube("street_w", fx0 - 10, fy0 - 12, -.02, fx0 - 2.5, fy1 + 12, .02, "street")

# ------------------------------------------------------------------ the church
# the foundation (where the cellar windows are)
cube("foundation", X_BACK - .3, -CW - .3, PZ, X_FRONT + .3, CW + .3, FZ, "foundation")
cube("foundation_tower", X_FRONT, -TW - .3, PZ, X_FRONT + T_FRONT + .3, TW + .3, FZ, "foundation")
cube("foundation_plinth", X_BACK - .5, -CW - .5, PZ, X_FRONT + .5, CW + .5, PZ + .3, "foundation")
# aisle walls (north and south), clerestory walls, the facade, the apse
aisle_n = cube("aisle_wall_n", X_BACK, CW - .8, FZ, X_FRONT, CW, AISLE_EAVE, "church")
aisle_s = cube("aisle_wall_s", X_BACK, -CW, FZ, X_FRONT, -CW + .8, AISLE_EAVE, "church")
cler_n = cube("clerestory_n", X_BACK, AW - .7, AISLE_EAVE - 1, X_FRONT, AW, CLER_EAVE, "church")
cler_s = cube("clerestory_s", X_BACK, -AW, AISLE_EAVE - 1, X_FRONT, -AW + .7, CLER_EAVE, "church")
cube("aisle_cornice_n", X_BACK - .2, CW - .1, AISLE_EAVE - .1, X_FRONT + .2, CW + .25, AISLE_EAVE + .15, "church")
cube("aisle_cornice_s", X_BACK - .2, -CW - .25, AISLE_EAVE - .1, X_FRONT + .2, -CW + .1, AISLE_EAVE + .15, "church")
cube("cler_cornice_n", X_BACK - .2, AW - .1, CLER_EAVE - .1, X_FRONT + .2, AW + .25, CLER_EAVE + .15, "church")
cube("cler_cornice_s", X_BACK - .2, -AW - .25, CLER_EAVE - .1, X_FRONT + .2, -AW + .1, CLER_EAVE + .15, "church")
facade_pts = [(-CW, FZ), (CW, FZ), (CW, AISLE_EAVE), (AW + .2, AISLE_EAVE + 3.2), (AW, CLER_EAVE), (0, NAVE_APEX),
              (-AW, CLER_EAVE), (-AW - .2, AISLE_EAVE + 3.2), (-CW, AISLE_EAVE)]
FAC = frame((X_FRONT, 0, 0), (0, 1, 0), (0, 0, 1))                  # u north, v up, w = west; extrude backwards
facade = prism("facade", [(-p[0], p[1]) for p in facade_pts], .9, FAC, "church", w0=-.9)
facade.name = "facade"
# the facade's gable coping and corner buttresses with pinnacles
for s in (-1, 1):
    cp = [(s * AW, CLER_EAVE), (0, NAVE_APEX), (0, NAVE_APEX + .45), (s * (AW + .3), CLER_EAVE + .2)]
    prism(f"facade_coping_{'lr'[s > 0]}", cp if s > 0 else cp[::-1], 1.1, FAC, "church", w0=-1.0)
    cp2 = [(s * CW, AISLE_EAVE), (s * (AW + .2), AISLE_EAVE + 3.2), (s * (AW + .2), AISLE_EAVE + 3.6), (s * (CW + .3), AISLE_EAVE + .3)]
    prism(f"aisle_coping_{'lr'[s > 0]}", cp2 if s < 0 else cp2[::-1], 1.1, FAC, "church", w0=-1.0)


def buttress(name, x, y, dx, dy, top, steps=3, w=.9, tag="church"):
    """A stepped buttress at (x, y) standing out (dx, dy) from the wall, to height top, set back at each step."""
    z0 = FZ - .2
    hs = (top - z0) / steps
    for k in range(steps):
        out = 1.0 - k * .28
        za, zb = z0 + k * hs, z0 + (k + 1) * hs
        ox, oy = dx * out, dy * out
        if dx:
            cube(f"{name}_{k}", x, y - w / 2, za, x + ox, y + w / 2, zb, tag)
            cube(f"{name}_{k}_cap", x, y - w / 2 - .05, zb - .12, x + ox + .08 * (1 if dx > 0 else -1), y + w / 2 + .05, zb, tag)
        else:
            cube(f"{name}_{k}", x - w / 2, y, za, x + w / 2, y + oy, zb, tag)
            cube(f"{name}_{k}_cap", x - w / 2 - .05, y, zb - .12, x + w / 2 + .05, y + oy + .08 * (1 if dy > 0 else -1), zb, tag)


def pinnacle(name, x, y, z, w=.7, h=3.2, tag="church"):
    cube(f"{name}_shaft", x - w / 2, y - w / 2, z, x + w / 2, y + w / 2, z + h * .35, tag)
    cyl(f"{name}_spire", w * .62, (x, y, z + h * .35), (x, y, z + h), 8, tag, r2=.02)
    for k, (ax, ay) in enumerate(((1, 0), (-1, 0), (0, 1), (0, -1))):
        cyl(f"{name}_crocket_{k}", .06, (x + ax * w * .4, y + ay * w * .4, z + h * .5), (x + ax * w * .25, y + ay * w * .25, z + h * .75), 4, tag)


for s in (-1, 1):
    buttress(f"facade_buttress_{'lr'[s > 0]}", X_FRONT, s * (CW - .45), 1.6, 0, AISLE_EAVE + 1.5)
    buttress(f"corner_buttress_{'lr'[s > 0]}", X_FRONT - .45, s * CW, 0, s * 1.6, AISLE_EAVE + 1.5)
    pinnacle(f"facade_pinnacle_{'lr'[s > 0]}", X_FRONT + .3, s * (CW + .2), AISLE_EAVE + 1.5, .8, 3.6)
    pinnacle(f"aisle_pinnacle_{'lr'[s > 0]}", X_FRONT + .2, s * (AW + .3), CLER_EAVE + .2, .6, 2.6)
    # the side windows of the facade, one each side of the tower
    wall_window("facade", f"facade_window_{'lr'[s > 0]}", (X_FRONT, s * 6.6, FZ + 2.4), (0, 1, 0), 1.6, 3.6, 0, .4, 1)
# bays along the aisles: buttresses between, a lancet in each bay; paired clerestory lancets above
BAYS = np.linspace(X_BACK + 2.3, X_FRONT - 2.3, 7)
for k, bx in enumerate(BAYS):
    for s, wall, cler in ((1, "aisle_wall_n", "clerestory_n"), (-1, "aisle_wall_s", "clerestory_s")):
        u = (-1, 0, 0) if s > 0 else (1, 0, 0)                        # outward normal = u x Z
        wall_window(wall, f"aisle_win_{'sn'[s > 0]}_{k}", (bx, s * CW, FZ + 1.6), u, 1.5, 3.4, 0, .4, 1)
        for j, dx in enumerate((-.55, .55)):
            wall_window(cler, f"cler_win_{'sn'[s > 0]}_{k}_{j}", (bx + dx, s * AW, AISLE_EAVE + 1.0), u, .7, 2.0, 0, .3, 0, tracery=False)
    for s in (-1, 1):
        if k < len(BAYS) - 1:
            bxm = (bx + BAYS[k + 1]) / 2
            buttress(f"aisle_buttress_{'sn'[s > 0]}_{k}", bxm, s * CW, 0, s * 1.3, AISLE_EAVE - .5, 2, .8)
            pinnacle(f"aisle_btr_pinnacle_{'sn'[s > 0]}_{k}", bxm, s * (CW + .4), AISLE_EAVE - .5, .5, 2.2)
# roofs: the nave's steep slate roof, the aisles' lean-tos, ridge, the west gable, the apse
ROOF_OV = .5
for s in (-1, 1):
    mesh_ob(f"nave_roof_{'sn'[s > 0]}", [(X_BACK - .3, s * (AW + ROOF_OV), CLER_EAVE - .3), (X_FRONT - .9, s * (AW + ROOF_OV), CLER_EAVE - .3),
                                         (X_FRONT - .9, 0, NAVE_APEX + .1), (X_BACK - .3, 0, NAVE_APEX + .1)], [(0, 1, 2, 3)], "roof")
    mesh_ob(f"aisle_roof_{'sn'[s > 0]}", [(X_BACK - .3, s * (CW + ROOF_OV), AISLE_EAVE - .2), (X_FRONT - .9, s * (CW + ROOF_OV), AISLE_EAVE - .2),
                                          (X_FRONT - .9, s * AW, AISLE_EAVE + 3.0), (X_BACK - .3, s * AW, AISLE_EAVE + 3.0)], [(0, 1, 2, 3)], "roof")
for o in [o for o in bpy.data.objects if o.get("tag") == "roof"]:
    o.modifiers.new("t", "SOLIDIFY").thickness = .25
cube("nave_ridge", X_BACK - .3, -.15, NAVE_APEX, X_FRONT - .9, .15, NAVE_APEX + .35, "roof")
west_pts = [(-CW, FZ), (CW, FZ), (CW, AISLE_EAVE), (AW, AISLE_EAVE + 3.0), (AW, CLER_EAVE), (0, NAVE_APEX), (-AW, CLER_EAVE), (-AW, AISLE_EAVE + 3.0), (-CW, AISLE_EAVE)]
prism("west_gable", [(-p[0], p[1]) for p in west_pts], .9, frame((X_BACK, 0, 0), (0, 1, 0), (0, 0, 1)), "church")
# apse: half an octagon on the west end
ap_r = AW
ap_pts = [(X_BACK - ap_r * math.sin(t), ap_r * math.cos(t)) for t in np.linspace(0, math.pi, 5)]
nv = len(ap_pts)
AP_TOP = AISLE_EAVE + 2.5
vs = [(x, y, FZ) for x, y in ap_pts] + [(x, y, AP_TOP) for x, y in ap_pts] + [(X_BACK, 0, FZ), (X_BACK, 0, AP_TOP), (X_BACK, 0, AP_TOP + 3.6)]
fs = [(i, i + 1, nv + i + 1, nv + i) for i in range(nv - 1)] + [tuple(range(nv)) + (2 * nv,)]
fs += [(nv + i, nv + i + 1, 2 * nv + 2) for i in range(nv - 1)]
_ap = mesh_ob("apse", vs, fs, "church")
_bm = bmesh.new()
_bm.from_mesh(_ap.data)
bmesh.ops.recalc_face_normals(_bm, faces=_bm.faces)
_bm.to_mesh(_ap.data)
_bm.free()
cube("foundation_apse", X_BACK - ap_r - .3, -ap_r - .3, PZ, X_BACK, ap_r + .3, FZ, "foundation")

# the tower, standing out of the facade's middle: portal, great window, belfry with louvred lancets, pinnacles
tx0, tx1 = X_FRONT - .9, X_FRONT + T_FRONT
tower = cube("tower", tx0, -TW, FZ, tx1, TW, TOWER_TOP, "church")
for k, z in enumerate((FZ + 9.2, FZ + 19.5, FZ + 26.8)):                           # string courses
    cube(f"tower_course_{k}", tx0, -TW - .12, z, tx1 + .12, TW + .12, z + .25, "church")
cube("tower_parapet", tx0 - .1, -TW - .2, TOWER_TOP, tx1 + .2, TW + .2, TOWER_TOP + .9, "church")
for s in (-1, 1):
    buttress(f"tower_buttress_e_{'lr'[s > 0]}", tx1, s * (TW - .45), 1.2, 0, FZ + 19.0, 4, .9)
    buttress(f"tower_buttress_s_{'lr'[s > 0]}", tx1 - .45, s * TW, 0, s * 1.2, FZ + 19.0, 4, .9)
    for xc in (tx1, tx0 + .4):
        pinnacle(f"tower_pinnacle_{'lr'[s > 0]}_{xc:.0f}", xc, s * TW, TOWER_TOP + .9, .9, 4.0)
# the portal: a deep pointed doorway with a gabled hood and two small pinnacles
pm = frame((tx1, 0, FZ), (0, 1, 0), (0, 0, 1))
door_w, door_hs = 2.4, 3.0
pts = arch(door_w, door_hs, .75)
prism("portal_cut", pts, 1.6, frame((tx1, 0, FZ), (0, -1, 0), (0, 0, 1)), "cut", CUT, w0=-1.0).hide_render = True
WALLS.setdefault("tower", []).append("portal_cut")
for k, g in enumerate((.25, .5, .75)):                                               # the orders of the arch
    ring_o = arch(door_w + 2 * g + .2, door_hs, (.75 * door_w + g + .1) / (door_w + 2 * g + .2))
    ring_i = arch(door_w + 2 * g, door_hs, (.75 * door_w + g) / (door_w + 2 * g))
    prism(f"portal_order_{k}", ring_o[2:-1] + list(reversed(ring_i[2:-1])), .25, frame((tx1 + .25 - k * .25, 0, FZ), (0, -1, 0), (0, 0, 1)), "church", w0=0)
    for s in (-1, 1):
        cube(f"portal_shaft_{k}_{'lr'[s > 0]}", tx1 - k * .25, s * (door_w / 2 + g) - .1, FZ, tx1 + .25 - k * .25, s * (door_w / 2 + g) + .1, FZ + door_hs, "church")
apx = arch_apex(door_w, door_hs, .75)
hood_pts = [(-2.4, apx - .6), (2.4, apx - .6), (0, apx + 2.2)]
prism("portal_gable", hood_pts, .6, frame((tx1 + .5, 0, FZ), (0, -1, 0), (0, 0, 1)), "church", w0=0)
for s in (-1, 1):
    cube(f"portal_pier_{'lr'[s > 0]}", tx1, s * 2.4 - .25, FZ, tx1 + .65, s * 2.4 + .25, FZ + apx - .4, "church")
    pinnacle(f"portal_pinnacle_{'lr'[s > 0]}", tx1 + .32, s * 2.4, FZ + apx - .4, .5, 2.0)
cube("door_l", tx1 - 1.02, -door_w / 2, FZ, tx1 - .98, 0, FZ + door_hs + .6, "church")
cube("door_r", tx1 - 1.02, 0, FZ, tx1 - .98, door_w / 2, FZ + door_hs + .6, "church")
for k in range(5):                                                                  # the steps down to the plateau
    cube(f"front_step_{k}", tx1 + .6 + k * .4, -2.2 - k * .2, PZ, tx1 + 1.0 + k * .4 if k < 4 else tx1 + 2.6, 2.2 + k * .2, FZ - (k + 1) * (FZ - PZ) / 5, "church")
cube("front_landing", tx1, -2.2, PZ, tx1 + .6, 2.2, FZ, "church")
# the great window above the portal, and the belfry's louvred lancets on the three faces we see
wall_window("tower", "great_window", (tx1, 0, FZ + 10.4), (0, 1, 0), 3.0, 5.4, 0, .6, 3)
for face, (c, u) in {"e": ((tx1, 0, FZ + 20.6), (0, 1, 0)), "n": ((tx1 - T_FRONT / 2 - .45, TW, FZ + 20.6), (-1, 0, 0)),
                     "s": ((tx1 - T_FRONT / 2 - .45, -TW, FZ + 20.6), (1, 0, 0))}.items():
    uu = Vector(u)
    for j, d in enumerate((-.75, .75)):
        wall_window("tower", f"belfry_{face}_{j}", Vector(c) + uu * d, u, 1.1, 4.0, 0, .5, louvres=True, r_k=.9)
# the spire: an octagonal pyramid with lucarnes (louvred gabled dormers) at its foot
sp_c = Vector(((tx0 + tx1) / 2, 0, TOWER_TOP + .4))
sp_r = TW * 1.02
cyl("spire", sp_r, sp_c, (sp_c.x, 0, SPIRE_TIP), 8, "spire", r2=.05)
bpy.data.objects["spire"].rotation_quaternion = Quaternion((0, 0, 1), math.pi / 8)
cyl("spire_band", sp_r * .82, sp_c + Vector((0, 0, 10)), sp_c + Vector((0, 0, 10.4)), 8, "spire")
bpy.data.objects["spire_band"].rotation_quaternion = Quaternion((0, 0, 1), math.pi / 8)
cyl("spire_finial", .12, (sp_c.x, 0, SPIRE_TIP - .3), (sp_c.x, 0, SPIRE_TIP + 1.6), 6, "spire")
ball("spire_knop", .25, (sp_c.x, 0, SPIRE_TIP + .4), (1, 1, 1), "spire", 10)
for k, (dx, dy) in enumerate(((1, 0), (0, 1), (0, -1), (-1, 0))):
    base = sp_c + Vector((dx, dy, 0)) * (sp_r * .78)
    u = Vector((-dy, dx, 0))
    m = frame(base, u, (0, 0, 1))
    prism(f"lucarne_{k}", [(-.7, 0), (.7, 0), (.7, 1.6), (0, 2.6), (-.7, 1.6)], 1.4, m, "spire", w0=-1.2)
    for j in range(4):
        prism(f"lucarne_{k}_louvre_{j}", [(-.45, .25 + j * .32), (.45, .25 + j * .32), (.45, .32 + j * .32), (-.45, .45 + j * .32)], .15, m, "spire", w0=.15)

# apply the window booleans
bpy.context.view_layer.update()
for wall, cuts in WALLS.items():
    ob = bpy.data.objects[wall]
    col = bpy.data.collections.new(f"cut_{wall}")
    for n in cuts:
        col.objects.link(bpy.data.objects[n])
    md = ob.modifiers.new("windows", "BOOLEAN")
    md.operation, md.operand_type, md.collection, md.solver = "DIFFERENCE", "COLLECTION", col, "EXACT"
    with bpy.context.temp_override(object=ob, active_object=ob):
        bpy.ops.object.modifier_apply(modifier="windows")
for o in list(CUT.objects):
    bpy.data.objects.remove(o, do_unlink=True)

# ------------------------------------------------------------------ the cellar windows in the north foundation; the open one
CELLAR = []
CELLAR_OPEN_X = -8.0                                               # between buttresses: seen from the wide's direction
# the open one (the owner: the window the wide view shows, the same up close): church_parts.cellar_window, modelled at
# real measurements (900 x 760 opening, six-light casement swung out on its west hinge), its reveal splayed behind the
# frame so the eye goes in and down from the wide's turn, a hollow cellar behind it. The page's model and the Blender
# render share all of it; models/preview/church2/cellar_window_sheet.png is its measured sheet.
OPEN_W, OPEN_H = parts.CW_OPEN
OPEN_Z0 = PZ + .32
CELLAR_YI = CW + .3 - .62                                          # the cellar wall's inner face
CELLAR_ROOM = (CELLAR_OPEN_X - 4.6, CELLAR_OPEN_X + 3.4, CW + .3 - 7.0, PZ - 1.75, FZ - .04)   # x0, x1, y0, z0, z1
SASH_OPEN_DEG = 170.0                                              # about the west hinge (Z): 0 shut, 170 swung flat back against the wall
for k, cx in enumerate((-4.0, CELLAR_OPEN_X, -11.0, -18.0, -25.0)):
    open_one = cx == CELLAR_OPEN_X
    w, h = (OPEN_W, OPEN_H) if open_one else (.9, .62)
    z0 = OPEN_Z0 if open_one else PZ + .38
    yf = CW + .3
    cut = prism(f"cellar_cut_{k}", [(-w / 2, 0), (w / 2, 0), (w / 2, h), (-w / 2, h)], 1.2 if not open_one else .9,
                frame((cx, yf, z0), (-1, 0, 0), (0, 0, 1)), "cut", CUT, w0=-.7 if not open_one else -.8)
    md = bpy.data.objects["foundation"].modifiers.new(f"cellar_{k}", "BOOLEAN")
    md.operation, md.object, md.solver = "DIFFERENCE", cut, "EXACT"
    with bpy.context.temp_override(object=bpy.data.objects["foundation"], active_object=bpy.data.objects["foundation"]):
        bpy.ops.object.modifier_apply(modifier=f"cellar_{k}")
    bpy.data.objects.remove(cut, do_unlink=True)
    if open_one:
        parts.cellar_window(Matrix.Translation((cx, yf, z0)), SASH_OPEN_DEG, name="cellar")
    else:
        parts.boarded_window(Matrix.Translation((cx, yf, z0)), w, h, seed=k, name=f"cellar_boarded_{k}")


def _cut_with(obj_names, cutter):
    for nm in obj_names:
        if nm in bpy.data.objects:
            t_ = bpy.data.objects[nm]
            md_ = t_.modifiers.new("cut", "BOOLEAN")
            md_.operation, md_.object, md_.solver = "DIFFERENCE", cutter, "EXACT"
            with bpy.context.temp_override(object=t_, active_object=t_):
                bpy.ops.object.modifier_apply(modifier=md_.name)
    bpy.data.objects.remove(cutter, do_unlink=True)


# the cellar: the foundation and the plateau under it hollowed out behind the open window
_rx0, _rx1, _ry0, _rz0, _rz1 = CELLAR_ROOM
_cut_with(("foundation", "plateau", "foundation_plinth"), cube("_room_cut", _rx0, _ry0, _rz0, _rx1, CELLAR_YI, _rz1, "cut"))
# the inner splay: jambs, sill and head open out from the frame to the inner face (the west jamb most, since the view
# looks along the wall from the east), the sill dropping steeply, so the eye goes in and down into the cellar
_cx, _yf, _zt = CELLAR_OPEN_X, CW + .3, OPEN_Z0 + OPEN_H
_hb = bmesh.new()
for (x, y, z) in ((_cx - OPEN_W / 2 + .001, _yf - .12, OPEN_Z0 + .001), (_cx + OPEN_W / 2 - .001, _yf - .12, OPEN_Z0 + .001),
                  (_cx - OPEN_W / 2 + .001, _yf - .12, _zt - .001), (_cx + OPEN_W / 2 - .001, _yf - .12, _zt - .001),
                  (_cx - 1.9, CELLAR_YI - .06, OPEN_Z0 - .9), (_cx + .65, CELLAR_YI - .06, OPEN_Z0 - .9),
                  (_cx - 1.9, CELLAR_YI - .06, _zt + .1), (_cx + .65, CELLAR_YI - .06, _zt + .1)):
    _hb.verts.new((x, y, z))
bmesh.ops.convex_hull(_hb, input=_hb.verts)
_hme = bpy.data.meshes.new("_splay_cut")
_hb.to_mesh(_hme)
_hb.free()
_splay = bpy.data.objects.new("_splay_cut", _hme)
sc.collection.objects.link(_splay)
_cut_with(("foundation", "foundation_plinth", "plateau"), _splay)
for i in range(5):                                               # glass on the ground below it
    s_ = prism(f"cellar_glass_ground_{i}", [(0, 0), (.06, .01), (.02, .05)], .004, Matrix.Translation((_cx + rng.uniform(-.4, .4), _yf + rng.uniform(.1, .6), PZ + .01)), "cellar")
empty("cellar_window_open", (_cx, _yf, OPEN_Z0 + OPEN_H / 2), "node")

# ------------------------------------------------------------------ the churchyard railings, their gap, the gate
# church_parts.railing_panel / standard / gate_pier / gate_leaf (models/preview/church2/railings_sheet.png): 19 mm bars
# at 125 with spear heads on a dressed coping over a rock-faced base, standards every span; on the east side the gate
# between two stone piers, chained shut; on the north the gap Blake slips through (two bars gone, two bent apart).
PANEL = 2.5
PANEL_ME = GAP_ME = None
GAP_AT = (8.0, FENCE[3])                                          # the gap: north side, near the east corner, by the cellar window
sides = [((FENCE[1], FENCE[2]), (FENCE[1], FENCE[3])), ((FENCE[1], FENCE[3]), (FENCE[0], FENCE[3])),
         ((FENCE[0], FENCE[3]), (FENCE[0], FENCE[2])), ((FENCE[0], FENCE[2]), (FENCE[1], FENCE[2]))]
gap_ob = None
_ph = parts.RAIL["plinth"][1]
for si, (a, b) in enumerate(sides):
    a, b = Vector((*a, 0)), Vector((*b, 0))
    L = (b - a).length
    d = (b - a).normalized()
    n = int(round(L / PANEL))
    rot = Matrix.Rotation(math.atan2(d.y, d.x), 4, "Z")
    for i in range(n):
        p = a + d * (i * L / n)
        mid = p + d * (L / n / 2)
        Mi = Matrix.Translation(p) @ rot
        is_gap = si == 1 and abs(mid.x - GAP_AT[0]) < L / n / 2
        is_gate = si == 0 and abs(mid.y) < L / n / 2
        if is_gate:                                               # the gate: two piers, two leaves, chained shut
            sp = L / n
            parts.gate_pier(Mi @ Matrix.Translation((.25, 0, 0)), seed=si * 50 + i, name=f"gate_pier_{i}_a")
            parts.gate_pier(Mi @ Matrix.Translation((sp - .25, 0, 0)), seed=si * 50 + i + 1, name=f"gate_pier_{i}_b")
            lw = (sp - 1.0) / 2
            parts.gate_leaf(Mi @ Matrix.Translation((.5, 0, .05)), lw, seed=1, name="gate_leaf_a")
            parts.gate_leaf(Mi @ Matrix.Translation((sp - .5, 0, .05)) @ Matrix.Rotation(math.pi, 4, "Z"), lw, seed=2, name="gate_leaf_b")
            bm_ = bmesh.new()                                     # the chain round the meeting stiles, and the padlock
            cz = 1.05
            for k in range(7):
                lc = Vector((sp / 2 + (k - 3) * .045, .03 * math.sin(k * 1.3), cz - abs(k - 3) * .03))
                parts.lathe(bm_, [(.022 + .006 * math.cos(t), .006 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]],
                            lc, Vector((0, 1, 0)) if k % 2 else Vector((1, 0, 0)), 8, Mi)
            parts.block(bm_, sp / 2 - .03, -.02, cz - .2, sp / 2 + .03, .02, cz - .13, Mi)
            parts.lathe(bm_, [(.018 + .004 * math.cos(t), .004 * math.sin(t)) for t in np.linspace(0, 2 * math.pi, 7)[:-1]],
                        Vector((sp / 2, 0, cz - .125)), Vector((0, 1, 0)), 10, Mi)
            parts._new_ob("gate_chain", bm_, "fence_iron", None, .002, 1)
            continue
        parts.standard(Mi, seed=si * 100 + i, name=f"railing_std_{si}_{i}")
        ob = parts.railing_panel(Mi, L / n, seed=si * 100 + i, name=f"fence_{'gap' if is_gap else 'run'}_{si}_{i}",
                                 bent=(10, math.radians(9)) if is_gap else None, missing=(9, 11) if is_gap else ())
        if is_gap:
            gap_ob = bpy.data.objects.new("fence_gap_frame", None)
            link(gap_ob, "node")
            gap_ob.matrix_world = Mi @ Matrix.Translation((0, 0, _ph + parts.RAIL["clear"] - .1 - (FENCE_H - .18)))   # the crow on the top rail
GAP_C = gap_ob.matrix_world @ Vector((PANEL * .5, 0, .9))
empty("fence_gap", GAP_C, "node")
# a worn path in the weeds from the gap to the cellar window
path_pts = [GAP_C + Vector((0, -.6, 0)), Vector((GAP_C.x - 1.2, PLAT[3] + 1.8, 0)), Vector((GAP_C.x - 1.6, PLAT[3] - 1.0, 0)),
            Vector((-8, CW + 2.0, 0)), Vector((-11, CW + 1.0, 0))]           # the first path (kept for the weeds' random draws)
NEW_PATH = [GAP_C + Vector((0, -.6, 0)), Vector((GAP_C.x - 1.2, PLAT[3] + 1.8, 0)), Vector((GAP_C.x - 1.6, PLAT[3] - 1.0, 0)),
            Vector((-4.5, CW + 2.6, 0)), Vector((CELLAR_OPEN_X, CW + 1.0, 0))]
# where the retaining wall has slumped by the gap: a rubble slope up from the bank to the plateau
RB = GAP_C.x - 1.4
mesh_ob("wall_rubble_slope", [(RB - 2.0, PLAT[3] + 2.9, .55), (RB + 2.0, PLAT[3] + 2.9, .55), (RB + 1.4, PLAT[3] - .6, PZ + .1), (RB - 1.4, PLAT[3] - .6, PZ + .1),
                              (RB - 2.0, PLAT[3] - .6, .55), (RB + 2.0, PLAT[3] - .6, .55)],
        [(0, 1, 2, 3), (1, 5, 2), (0, 3, 4), (4, 3, 2, 5)], "plateau")
for o in [o for o in bpy.data.objects if o.name.startswith("wall_pier_1_") and abs(o.location.x + (o.bound_box[0][0] + o.bound_box[6][0]) / 2 - RB) < 2.4]:
    bpy.data.objects.remove(o, do_unlink=True)
_cop = bpy.data.objects["retaining_coping_1"]
bpy.data.objects.remove(_cop, do_unlink=True)
cube("retaining_coping_1a", PLAT[0] - .15, PLAT[3] - .5, PZ, RB - 1.5, PLAT[3] + .15, PZ + .25, "plateau")
cube("retaining_coping_1b", RB + 1.5, PLAT[3] - .5, PZ, PLAT[1] + .15, PLAT[3] + .15, PZ + .25, "plateau")
for i in range(16):
    t = rng.uniform(0, 1)
    ball(f"wall_rubble_stone_{i}", rng.uniform(.15, .35), (RB + rng.uniform(-1.8, 1.8) * (1 - .3 * t), PLAT[3] + 2.6 - 3.0 * t, .6 + (PZ - .5) * t + .1),
         (1, rng.uniform(.6, 1), rng.uniform(.5, .8)), "plateau", 6)

# ------------------------------------------------------------------ close detail for the way in (gap and cellar cameras)
rc = random.Random(99)
DARK = bpy.data.materials.new("cellar_dark")
DARK.use_nodes = True
DARK.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.025, .025, .025, 1)
DARK.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 1.0


def coursing(name, axis_pts, z0, z1, face_y, out, skips, bw=.62, bh=.3):
    """Dressed stone blocks standing a little proud of a north-facing face at y = face_y, between x0 and x1."""
    x0, x1 = axis_pts
    row = 0
    z = z0
    while z < z1 - .05:
        hh = min(bh, z1 - z)
        x = x0 + (bw / 2 if row % 2 else 0)
        while x < x1:
            ww = min(bw * rc.uniform(.8, 1.15), x1 - x)
            if not any(a < x + ww / 2 < b for a, b in skips) and ww > .1:
                cube(f"{name}_{row}_{x:.2f}", x + .012, face_y, z + .012, x + ww - .012, face_y + out * rc.uniform(.018, .035), z + hh - .012, "stone")
            x += ww
        z += hh
        row += 1


cellar_skips = [(cxk - .6, cxk + .6) for cxk in (-4.0, CELLAR_OPEN_X, -11.0, -18.0, -25.0)]
# the north foundation: rock-faced brownstone ashlar (church_parts.ashlar), in 4 m runs, the cellar windows' sills and
# lintels left clear
_holes = [(cxk - .465, (OPEN_Z0 if cxk == CELLAR_OPEN_X else PZ + .38) - .14, cxk + .465,
           (OPEN_Z0 + OPEN_H + .27) if cxk == CELLAR_OPEN_X else PZ + .38 + .62 + .21) for cxk in (-4.0, CELLAR_OPEN_X, -11.0, -18.0, -25.0)]
for _i, _x in enumerate(np.arange(X_BACK, X_FRONT, 4.0)):
    _x1 = min(_x + 4.0, X_FRONT)
    _near = _x < CELLAR_OPEN_X + 4 and _x1 > CELLAR_OPEN_X - 4      # by the open window: smaller, rougher stones, as the references
    _ob = parts.ashlar(Matrix.Translation((0, CW + .3, 0)), _x, _x1, PZ + .3, FZ, .1, holes=[h_ for h_ in _holes if h_[0] < _x1 and h_[2] > _x],
                    seed=100 + _i, name=f"foundation_ashlar_{_i}", tag="stone",
                    **({"courses": (.2, .16, .24, .18, .22, .15), "lens": (.22, .55)} if _near else {}))
# round the open window, everything the way-in sees is faced the same: the plinth course, the north aisle wall (its
# lancets and buttress feet left clear) and the two buttresses either side, all three of their faces, both stages
_X0, _X1 = -14.5, -1.0
# the plinth course under it: big rock-faced blocks with weathered tops, over the clay plinth's flat box
parts.rock_course(Matrix.Translation((0, CW + .52, 0)), _X0, _X1, PZ, PZ + .34, .6, holes=[(h_[0], 0, h_[2], 0) for h_ in _holes if h_[0] < -7 < h_[2]],
                  seed=150, name="plinth_rock", tag="stone", weather=.07, lens=(.24, .5))
# under the open window the plinth course drops to the sill's foot
parts.rock_course(Matrix.Translation((0, CW + .52, 0)), CELLAR_OPEN_X - .66, CELLAR_OPEN_X + .66, PZ, OPEN_Z0 - .15, .6, seed=175,
                  name="plinth_rock_under", tag="stone", weather=.025, lens=(.24, .5))
# the water table where the foundation steps back to the aisle wall: rock-faced blocks, their tops weathered steeply
# back to the wall, so the ledge never reads as a flat slab
parts.rock_course(Matrix.Translation((0, CW + .36, 0)), _X0, _X1, FZ - .24, FZ + .08, .42,
                  holes=[(h_[0], 0, h_[2], 0) for h_ in _holes if h_[3] > FZ - .24], seed=170, name="water_table", tag="stone", weather=.16, lens=(.24, .5))
_bx = [(BAYS[k] + BAYS[k + 1]) / 2 for k in range(len(BAYS) - 1)]
_bx = [b_ for b_ in _bx if _X0 < b_ < _X1]
_win = [(bx_ - .75 - .16, FZ + 1.4, bx_ + .75 + .16, FZ + 1.6 + 3.4 + 1.2) for bx_ in BAYS if _X0 - 1 < bx_ < _X1 + 1]
parts.ashlar(Matrix.Translation((0, CW, 0)), _X0, _X1, FZ, FZ + 4.2, .08, holes=_win + [(b_ - .42, FZ - .2, b_ + .42, FZ + 9) for b_ in _bx],
             seed=160, name="aisle_ashlar", tag="stone")
for _j, b_ in enumerate(_bx):
    for _k, (za, zb, out) in enumerate(((FZ - .2, FZ - .2 + (AISLE_EAVE - .5 - FZ + .2) / 2, 1.3), (FZ - .2 + (AISLE_EAVE - .5 - FZ + .2) / 2, AISLE_EAVE - .5, 1.3 * .72))):
        zb_ = zb - .12
        parts.ashlar(Matrix.Translation((0, CW + out, 0)), b_ - .4, b_ + .4, za, zb_, .08, seed=200 + _j * 10 + _k, name=f"buttress_ashlar_n_{_j}_{_k}", tag="stone")
        parts.ashlar(Matrix.Translation((b_ + .4, 0, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "Z"), -(CW + out), -CW, za, zb_, .08,
                     seed=203 + _j * 10 + _k, name=f"buttress_ashlar_e_{_j}_{_k}", tag="stone")
        parts.ashlar(Matrix.Translation((b_ - .4, 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), CW, CW + out, za, zb_, .08,
                     seed=206 + _j * 10 + _k, name=f"buttress_ashlar_w_{_j}_{_k}", tag="stone")
coursing("retaining_stone", (PLAT[0], PLAT[1]), .5, PZ, PLAT[3], 1, [(GAP_AT[0] - 1.4 - 2.2, GAP_AT[0] - 1.4 + 2.2)], bw=.7, bh=.38)


def ground_z(x, y):
    if PLAT[0] < x < PLAT[1] and PLAT[2] < y < PLAT[3]:
        return PZ
    dx = max(PLAT[0] - x, x - PLAT[1], 0) / max(PLAT[0] - FENCE[0], FENCE[1] - PLAT[1])
    dy = max(PLAT[2] - y, y - PLAT[3], 0) / (FENCE[3] - PLAT[3])
    return 1.1 - (1.1 - .45) * min(1, max(dx, dy))


# ------------------------------------------------------------------ weeds, bushes, a dead tree
def weed_mesh(name, n_blades, h, spread, seed):
    rr = random.Random(seed)
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    for i in range(n_blades):
        a = rr.uniform(0, 2 * math.pi)
        hh = h * rr.uniform(.5, 1.0)
        lean = rr.uniform(.1, .35) * hh
        bx, by = math.cos(a) * spread * rr.uniform(0, 1), math.sin(a) * spread * rr.uniform(0, 1)
        w = .03 + .02 * rr.random()
        v1 = bm.verts.new((bx - w * math.sin(a), by + w * math.cos(a), 0))
        v2 = bm.verts.new((bx + w * math.sin(a), by - w * math.cos(a), 0))
        v3 = bm.verts.new((bx + lean * math.cos(a), by + lean * math.sin(a), hh))
        bm.faces.new((v1, v2, v3))
    bm.to_mesh(me)
    bm.free()
    return me


WEEDS = [weed_mesh("weed_tall", 14, 1.1, .35, 1), weed_mesh("weed_mid", 18, .7, .45, 2), weed_mesh("weed_burdock", 10, 1.5, .25, 3)]
k = 0


def on_plateau(x, y):
    return PLAT[0] + .6 < x < PLAT[1] - .6 and PLAT[2] + .6 < y < PLAT[3] - .6


def in_church(x, y):
    return X_BACK - AW - 1 < x < X_FRONT + T_FRONT + 3.5 and -CW - 1.2 < y < CW + 1.2


def near_path(x, y, pts=None, r=.45):
    pts = pts or path_pts
    for a, b in zip(pts, pts[1:]):
        ab = (b - a).xy
        t = max(0, min(1, (Vector((x, y)) - a.xy).dot(ab) / ab.length_squared))
        if (a.xy + ab * t - Vector((x, y))).length < r:
            return True
    return False


for i in range(1400):
    x, y = rng.uniform(FENCE[0] + .6, FENCE[1] - .6), rng.uniform(FENCE[2] + .6, FENCE[3] - .6)
    if in_church(x, y) or near_path(x, y) or (abs(y) < 2.4 and x > PLAT[1] - 1) or (Vector((x, y)) - Vector((-11, CW + .6))).length < 1.6:
        continue
    if on_plateau(x, y):
        z = PZ
    elif PLAT[0] - .3 < x < PLAT[1] + .5 and PLAT[2] - .5 < y < PLAT[3] + .5:
        continue                                                  # the wall's face
    else:
        # on the bank: interpolate its slope
        dx = max(PLAT[0] - x, x - PLAT[1], 0) / max(PLAT[0] - FENCE[0], FENCE[1] - PLAT[1])
        dy = max(PLAT[2] - y, y - PLAT[3], 0) / (FENCE[3] - PLAT[3])
        z = 1.1 - (1.1 - .45) * min(1, max(dx, dy))
    ob = bpy.data.objects.new(f"weed_{k}", WEEDS[rng.randrange(3)])
    link(ob, "weeds")
    ob.location = (x, y, z)
    ob.rotation_euler = (0, 0, rng.uniform(0, 6.3))
    s_ = rng.uniform(.7, 1.4)
    ob.scale = (s_, s_, s_)
    k += 1
for i in range(14):                                               # dead bushes on the plateau
    while True:
        x, y = rng.uniform(PLAT[0] + 2, PLAT[1] - 2), rng.uniform(PLAT[2] + 2, PLAT[3] - 2)
        if not in_church(x, y) and not near_path(x, y):
            break
    ball(f"bush_{i}", rng.uniform(.6, 1.1), (x, y, PZ + .5), (1, 1, .7), "weeds", 8)
# the dead tree in the north-east corner of the plateau
tr = Vector((6.5, 14.5, PZ))
cyl("dead_tree_trunk", .35, tr, tr + Vector((.3, 0, 5.5)), 8, "weeds", r2=.18)
for j in range(7):
    a = 2 * math.pi * j / 7 + rng.uniform(-.3, .3)
    z = 3.0 + rng.uniform(0, 2.4)
    tip = tr + Vector((2.6 * math.cos(a), 2.6 * math.sin(a), z + rng.uniform(1.0, 2.5)))
    cyl(f"dead_tree_limb_{j}", .14, tr + Vector((.2, 0, z)), tip, 6, "weeds", r2=.03)

# the way in, close up
for i in range(34):
    t = rc.uniform(0, 1)
    ball(f"rubble_close_{i}", rc.uniform(.08, .28), (RB + rc.uniform(-1.9, 1.9) * (1 - .3 * t), PLAT[3] + 2.7 - 3.1 * t, .55 + (PZ - .5) * t + .06),
         (rc.uniform(.8, 1.3), rc.uniform(.6, 1), rc.uniform(.45, .75)), "plateau", 10)
for i in range(5):
    b_ = cube(f"fallen_coping_{i}", -.35, -.25, 0, .35, .25, .22, "plateau")
    b_.location = (RB + rc.uniform(-2.2, 2.2), PLAT[3] + rc.uniform(1.0, 2.8), .5)
    b_.rotation_euler = (rc.uniform(-.3, .3), rc.uniform(-.3, .3), rc.uniform(0, 3))
pts_ = []
for a_, b_ in zip(NEW_PATH, NEW_PATH[1:]):
    for t in np.linspace(0, 1, 8)[:-1]:
        pts_.append(a_.lerp(b_, t))
pts_.append(NEW_PATH[-1])
vs_, fs_ = [], []
for i, q in enumerate(pts_):
    nx = pts_[min(i + 1, len(pts_) - 1)] - pts_[max(i - 1, 0)]
    side = Vector((-nx.y, nx.x, 0)).normalized() * .32
    for sg in (-1, 1):
        x_, y_ = (q + side * sg).x, (q + side * sg).y
        vs_.append((x_, y_, ground_z(x_, y_) + .015))
    if i:
        fs_.append((2 * i - 2, 2 * i - 1, 2 * i + 1, 2 * i))
mesh_ob("trodden_path", vs_, fs_, "plateau")
for i in range(260):
    c_ = GAP_C if i < 130 else Vector((CELLAR_OPEN_X, CW + 1.2, 0))
    x, y = c_.x + rc.uniform(-4, 4), c_.y + rc.uniform(-4, 4)
    if in_church(x, y) and not (CW + .35 < y):
        continue
    if near_path(x, y, NEW_PATH) or abs(y - FENCE[3]) < .35 or (Vector((x, y)) - Vector((CELLAR_OPEN_X, CW + .6))).length < .8:
        continue
    if PLAT[0] - .3 < x < PLAT[1] + .5 and PLAT[3] - .5 < y < PLAT[3] + .5:
        continue
    if not (FENCE[0] < x < FENCE[1] and FENCE[2] < y < FENCE[3]):
        continue
    ob = bpy.data.objects.new(f"weed_close_{i}", WEEDS[rc.randrange(3)])
    link(ob, "weeds")
    ob.location = (x, y, ground_z(x, y))
    ob.rotation_euler = (0, 0, rc.uniform(0, 6.3))
    s_ = rc.uniform(.6, 1.3)
    ob.scale = (s_, s_, s_)

for o in [o for o in bpy.data.objects if o.get("tag") == "weeds" and o.name.startswith("weed")]:
    if near_path(o.location.x, o.location.y, NEW_PATH) or (o.location.xy - Vector((CELLAR_OPEN_X, CW + .6))).length < 1.2:
        bpy.data.objects.remove(o, do_unlink=True)
for i in range(60):                                                # the first path and clearing, grown over again (sparsely)
    a_, b_ = path_pts[2], path_pts[-1]
    q = a_.lerp(b_, rc.uniform(0, 1)) + Vector((rc.uniform(-.5, .5), rc.uniform(-.5, .5), 0))
    if near_path(q.x, q.y, NEW_PATH, 1.0) or (q.xy - Vector((CELLAR_OPEN_X, CW + .6))).length < 1.2 or in_church(q.x, q.y) and q.y < CW + .35:
        continue
    ob = bpy.data.objects.new(f"weed_regrow_{i}", WEEDS[rc.randrange(3)])
    link(ob, "weeds")
    ob.location = (q.x, q.y, ground_z(q.x, q.y))
    ob.rotation_euler = (0, 0, rc.uniform(0, 6.3))
    s_ = rc.uniform(.6, 1.3)
    ob.scale = (s_, s_, s_)

# ------------------------------------------------------------------ the crowded old streets round it: houses
def house_mesh(name, kind, seed):
    """A house at the origin, its front on +Y at y=0, its back at y=-depth. Joined to one mesh."""
    rr = random.Random(seed)
    w = {"triple": 7.5, "brick": 6.0, "gambrel": 8.0, "shop": 7.0}[kind]
    dpt = rr.uniform(9, 11)
    floors = {"triple": 3, "brick": 3, "gambrel": 2, "shop": 3}[kind]
    fh = 3.0
    H = floors * fh + .6
    bm = bmesh.new()

    def bx(x0, y0, z0, x1, y1, z1):
        bmesh.ops.create_cube(bm, size=1, matrix=Matrix.Translation(((x0 + x1) / 2, (y0 + y1) / 2, (z0 + z1) / 2)) @ Matrix.Diagonal((x1 - x0, y1 - y0, z1 - z0, 1)))

    bx(-w / 2, -dpt, 0, w / 2, 0, H)
    # roof: gable along the depth (front gable) or along the width
    rh = w * (.45 if kind != "gambrel" else .35)
    gable_front = kind in ("triple", "gambrel")
    if gable_front:
        vs = [bm.verts.new(p) for p in ((-w / 2 - .3, .3, H), (w / 2 + .3, .3, H), (0, .3, H + rh), (-w / 2 - .3, -dpt - .3, H), (w / 2 + .3, -dpt - .3, H), (0, -dpt - .3, H + rh))]
        for f in ((0, 1, 2), (5, 4, 3), (0, 2, 5, 3), (2, 1, 4, 5), (0, 3, 4, 1)):
            bm.faces.new([vs[i] for i in f])
    else:
        vs = [bm.verts.new(p) for p in ((-w / 2 - .1, .3, H), (w / 2 + .1, .3, H), (w / 2 + .1, -dpt / 2, H + rh * .8), (-w / 2 - .1, -dpt / 2, H + rh * .8),
                                         (-w / 2 - .1, -dpt - .3, H), (w / 2 + .1, -dpt - .3, H))]
        for f in ((0, 1, 2, 3), (3, 2, 5, 4), (0, 3, 4), (1, 5, 2), (0, 4, 5, 1)):
            bm.faces.new([vs[i] for i in f])
    cxh = rr.uniform(-w / 3, w / 3)
    bx(cxh - .35, -dpt * .6, H, cxh + .35, -dpt * .6 + .7, H + rh + 1.0)
    # windows: frames, sills, dark panes, all standing a little proud
    cols = 3 if w > 6.5 else 2
    for f_ in range(floors):
        z = f_ * fh + 1.0
        if kind == "shop" and f_ == 0:
            bx(-w / 2 + .4, 0, .3, w / 2 - .4, .12, 2.6)            # the shop front
            bx(-w / 2 + .2, 0, 2.6, w / 2 - .2, .35, 3.0)            # its fascia
            continue
        for c in range(cols):
            x = -w / 2 + (c + .5) * w / cols
            if f_ == 0 and c == cols // 2:
                bx(x - .5, 0, 0, x + .5, .08, 2.3)                  # the door
                for st in range(3):
                    bx(x - .8, 0, 0, x + .8, .9 - st * .3, .2 * (st + 1))
                continue
            bx(x - .5, 0, z - .1, x + .5, .08, z + 1.65)
            bx(x - .6, 0, z - .18, x + .6, .16, z - .08)
    if kind == "triple":                                          # the three-decker's stacked porches
        for f_ in range(floors):
            bx(-w / 2, 0, f_ * fh + .9, -w / 2 + 2.4, 2.0, f_ * fh + 1.0)
            for px in (-w / 2 + .1, -w / 2 + 2.3):
                bx(px - .07, 1.9, f_ * fh, px + .07, 2.0, f_ * fh + 3.0)
        bx(-w / 2, 0, floors * fh, -w / 2 + 2.4, 2.1, floors * fh + .12)
    bx(-w / 2 - .1, -.05, H - .3, w / 2 + .1, .25, H)                # cornice
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me, w, dpt


HOUSES = [house_mesh(f"house_{kind}_{i}", kind, 10 + i) for i, kind in enumerate(("triple", "brick", "gambrel", "triple", "brick", "shop"))]
hk = 0


def place_row(x0, x1, y_front, facing, depth_rows=2, tag="town", gap=.3, seed=0, skip=None):
    """A row of houses along X (facing = +1 front to +Y, -1 to -Y) or, with facing in ('e','w'), along Y."""
    global hk
    rr = random.Random(seed)
    for row in range(depth_rows):
        t = x0
        while t < x1:
            me, w, dpt = HOUSES[rr.randrange(len(HOUSES))]
            if skip and skip(t + w / 2, row):
                t += w + gap
                continue
            ob = bpy.data.objects.new(f"town_{hk}", me)
            link(ob, tag)
            off = row * 12.0
            if facing in (1, -1):
                ob.location = (t + w / 2, y_front - facing * off, 0)
                ob.rotation_euler = (0, 0, 0 if facing == 1 else math.pi)
            else:
                s_ = 1 if facing == "e" else -1
                ob.location = (y_front - s_ * off, t + w / 2, 0)
                ob.rotation_euler = (0, 0, -math.pi / 2 if facing == "e" else math.pi / 2)
            hk += 1
            t += w + gap
    return


EX = FENCE[1] + 13                                                 # front line of the houses across the east street
place_row(-60, 60, EX, "w", 3, seed=1)
place_row(-75, EX + 14, FENCE[3] + 12, -1, 2, seed=2)             # north street, houses facing south (towards the church)
place_row(-75, EX + 14, FENCE[2] - 12, 1, 2, seed=3)              # south street
place_row(-60, 60, FENCE[0] - 10, "e", 2, seed=4)                 # west street
# the city both ways along Blake's line of sight: east towards College Hill, west behind the church
far = 0
for xr in np.arange(EX + 40, 1700, 16):
    d = 3200 - xr
    half = 60 + 95 * d / 3200
    for y in np.arange(-half, half, rng.uniform(7, 10)):
        me, w, dpt = HOUSES[rng.randrange(len(HOUSES))]
        ob = bpy.data.objects.new(f"city_e_{far}", me)
        link(ob, "city")
        ob.location = (xr + rng.uniform(-2, 2), y, terrain(xr) + rng.uniform(-.6, .2))
        ob.rotation_euler = (0, 0, rng.choice((-math.pi / 2, math.pi / 2)))
        far += 1
for xr in np.arange(FENCE[0] - 40, -700, -14):
    half = 110 + (-xr) * .25
    for y in np.arange(-half, half, rng.uniform(7, 10)):
        me, w, dpt = HOUSES[rng.randrange(len(HOUSES))]
        ob = bpy.data.objects.new(f"city_w_{far}", me)
        link(ob, "city")
        ob.location = (xr + rng.uniform(-2, 2), y, rng.uniform(-1.5, 1.5) - (FENCE[0] - xr) * .02)
        ob.rotation_euler = (0, 0, rng.choice((-math.pi / 2, math.pi / 2)))
        far += 1
for y_side in (1, -1):                                             # and north and south of the hill, to the frame's edges
    for yr in np.arange(FENCE[3] + 40, 300, 14):
        for x in np.arange(-300, EX + 60, rng.uniform(7, 10)):
            me, w, dpt = HOUSES[rng.randrange(len(HOUSES))]
            ob = bpy.data.objects.new(f"city_s_{far}", me)
            link(ob, "city")
            ob.location = (x, y_side * yr + rng.uniform(-2, 2), rng.uniform(-1, .5) - (yr - FENCE[3]) * .02)
            ob.rotation_euler = (0, 0, 0 if y_side < 0 else math.pi)
            far += 1
# street furniture: gas lamps along the east sidewalk, a hydrant
for i, y in enumerate((-18, -6, 6, 18)):
    cyl(f"gas_lamp_post_{i}", .07, (FENCE[1] + 2.2, y, .15), (FENCE[1] + 2.2, y, 3.6), 8, "street")
    cube(f"gas_lamp_head_{i}", FENCE[1] + 2.0, y - .2, 3.6, FENCE[1] + 2.4, y + .2, 4.1, "street")
cyl("hydrant", .16, (FENCE[1] + 2.2, -12, .15), (FENCE[1] + 2.2, -12, .85), 10, "street")

# ------------------------------------------------------------------ the hover pieces
# the crow, on the fence's top rail beside the gap (hops along it, flies off and comes back)
cr = empty("crow", gap_ob.matrix_world @ Vector((PANEL + .5, 0, FENCE_H - .18)), "hover")
cr.rotation_euler = (0, 0, math.radians(200))
ball("crow_body", .12, (0, 0, .13), (1.3, .75, .8), "hover", 14).parent = cr
ch_ = empty("crow_head", (.13, 0, .2), "hover", cr)
ball("crow_head_ball", .055, (0, 0, 0), (1.1, .9, 1), "hover", 12).parent = ch_
b_ = cyl("crow_beak", .02, (.04, 0, -.005), (.11, 0, -.02), 6, "hover", r2=.002)
b_.parent = ch_
for s in (-1, 1):
    wg = empty(f"crow_wing_{'lr'[s > 0]}", (.04, s * .07, .17), "hover", cr)        # origin at the shoulder
    ball(f"crow_wing_{'lr'[s > 0]}_shape", .12, (-.08, s * .015, -.01), (1.25, .2, .45), "hover", 12).parent = wg
    cyl(f"crow_leg_{'lr'[s > 0]}", .006, (0, s * .03, .06), (0, s * .03, 0), 4, "hover").parent = cr
tl = cube("crow_tail", -.32, -.05, .1, -.14, .05, .13, "hover")
tl.parent = cr
# the stray cat, sitting on the retaining wall's coping by the stair (tail swishes, head turns)
sc_ = empty("stray_cat", (PLAT[1] - .25, 3.4, PZ + .25), "hover")
sc_.rotation_euler = (0, 0, math.radians(15))
ball("stray_cat_body", .13, (0, 0, .15), (.9, .75, 1.25), "hover", 14).parent = sc_
for s in (-1, 1):
    ball(f"stray_cat_haunch_{'lr'[s > 0]}", .08, (-.03, s * .07, .07), (1.2, .7, .9), "hover", 12).parent = sc_
    cyl(f"stray_cat_foreleg_{'lr'[s > 0]}", .018, (.08, s * .035, 0), (.07, s * .035, .2), 6, "hover").parent = sc_
    ball(f"stray_cat_paw_{'lr'[s > 0]}", .022, (.095, s * .035, .012), (1.3, .9, .6), "hover", 8).parent = sc_
sh_ = empty("stray_cat_head", (.04, 0, .33), "hover", sc_)
ball("stray_cat_head_ball", .065, (0, 0, .03), (1, .95, .9), "hover", 12).parent = sh_
ball("stray_cat_muzzle", .028, (.055, 0, .015), (1, 1.1, .8), "hover", 10).parent = sh_
for s in (-1, 1):
    e_ = cyl(f"stray_cat_ear_{'lr'[s > 0]}", .025, (0, 0, 0), (0, 0, .04), 5, "hover", r2=.002)
    e_.parent = sh_
    e_.location = (0, s * .035, .085)
st_ = empty("stray_cat_tail", (-.1, 0, .05), "hover", sc_)
tc = bpy.data.curves.new("stray_cat_tail_curve", "CURVE")
tc.dimensions, tc.bevel_depth, tc.bevel_resolution = "3D", .02, 2
sp = tc.splines.new("BEZIER")
sp.bezier_points.add(3)
for bp, p in zip(sp.bezier_points, ((0, 0, 0), (-.12, .05, -.05), (-.18, .2, -.12), (-.1, .32, -.2))):
    bp.co = p
    bp.handle_left_type = bp.handle_right_type = "AUTO"
link(bpy.data.objects.new("stray_cat_tail_curve", tc), "hover").parent = st_
# the loose shutter on the house across the east street, hanging from one hinge (creaks and swings)
hx = EX - .04
sh_hinge = empty("shutter_loose", (hx, -3.1, 4.0 + 1.75), "hover")
sh_hinge.rotation_euler = (0, 0, math.radians(35))
for j in range(14):
    cube(f"shutter_loose_slat_{j}", -.01, .06, -.11 * (j + 1) - .03, .03, .5, -.11 * j - .06, "hover").parent = sh_hinge
cube("shutter_loose_board", -.035, .02, -1.58, -.01, .54, -.02, "hover").parent = sh_hinge
cube("shutter_loose_stile_l", -.03, 0, -1.6, .03, .06, 0, "hover").parent = sh_hinge
cube("shutter_loose_stile_r", -.03, .5, -1.6, .03, .56, 0, "hover").parent = sh_hinge
# the shop sign on the corner shop at the north-east corner, swinging from its iron bracket
sg = empty("shop_sign", (EX + .2, FENCE[3] + 11.0, 3.6), "hover")
cyl("shop_sign_bracket", .025, (EX, FENCE[3] + 11.0, 3.62), (EX - 1.0, FENCE[3] + 11.0, 3.62), 6, "street")
sgb = cube("shop_sign_board", -.95, -.025, -.75, -.15, .025, -.12, "hover")
sgb.parent = sg
for s in (-.85, -.25):
    cyl(f"shop_sign_chain_{s}", .008, (s, 0, -.12), (s, 0, 0), 4, "hover").parent = sg

# ------------------------------------------------------------------ render setup
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
try:
    prefs.compute_device_type = "OPTIX"
    prefs.get_devices()
    for d_ in prefs.devices:
        d_.use = d_.type == "OPTIX"
    sc.cycles.device = "GPU"
except Exception:
    pass
sc.cycles.samples = int(os.environ.get("SAMPLES", 128))
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "AgX"
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (.4, .39, .38, 1)
bg.inputs["Strength"].default_value = .8
SUN_AZ, SUN_EL = math.radians(262), math.radians(7)                 # setting behind the church, a little south of west
sun_pos = Vector((math.sin(SUN_AZ) * math.cos(SUN_EL), math.cos(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_EL)))
sd = bpy.data.lights.new("sunset", "SUN")
sd.energy, sd.angle = 3.5, math.radians(1)
sun = bpy.data.objects.new("sunset", sd)
sun.rotation_euler = (-sun_pos).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(sun)
fd = bpy.data.lights.new("fill", "SUN")
fd.energy, fd.angle = .7, math.radians(40)
fill = bpy.data.objects.new("fill", fd)
fill.rotation_euler = Vector((-.6, -.3, -.6)).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(fill)
for o in bpy.data.objects:
    if o.get("tag") == "city":
        o.visible_shadow = False

W, Hh = 2560, 1440
FOV_Y = math.radians(21.2)
CAM_EL, CAM_AZ = math.radians(35), math.radians(62)
fwd = -Vector((math.sin(CAM_AZ) * math.cos(CAM_EL), math.cos(CAM_AZ) * math.cos(CAM_EL), math.sin(CAM_EL)))
TARGET = Vector((-3, 6, 14))                     # the whole steeple with room above, the plateau, a ring of streets
DIST = float(os.environ.get("DIST", 290))
WIDE_POS = TARGET - fwd * DIST
BINO_POS = Vector((3200, 0, 25.0))
BINO_TGT = Vector(((tx0 + tx1) / 2, 0, 33.0))
BINO_FOV = math.radians(1.75)


def make_cam(pos, rot, fov_y=FOV_Y, ortho=None, w=W, h=Hh, near=.1, far=6000):
    sc.render.resolution_x, sc.render.resolution_y = w, h
    cd = bpy.data.cameras.new("cam")
    if ortho:
        cd.type, cd.ortho_scale = "ORTHO", ortho
    else:
        cd.sensor_fit, cd.angle_y = "VERTICAL", fov_y
    cd.clip_start, cd.clip_end = near, far
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    cam.location = pos
    cam.rotation_mode = "QUATERNION"
    cam.rotation_quaternion = rot
    sc.camera = cam
    bpy.context.view_layer.update()
    return cam


def proj(cam, p):
    c = world_to_camera_view(sc, cam, Vector(p))
    return [round(c.x * sc.render.resolution_x, 1), round((1 - c.y) * sc.render.resolution_y, 1)]


def emission_override(kind):
    mt = bpy.data.materials.new("pass_" + kind)
    mt.use_nodes = True
    nt = mt.node_tree
    nt.nodes.clear()
    o_ = nt.nodes.new("ShaderNodeOutputMaterial")
    em = nt.nodes.new("ShaderNodeEmission")
    nt.links.new(em.outputs[0], o_.inputs[0])
    if kind == "depth":
        cdn = nt.nodes.new("ShaderNodeCameraData")
        cx = nt.nodes.new("ShaderNodeCombineXYZ")
        for i in range(3):
            nt.links.new(cdn.outputs["View Z Depth"], cx.inputs[i])
        nt.links.new(cx.outputs[0], em.inputs[0])
    else:
        g = nt.nodes.new("ShaderNodeNewGeometry")
        nt.links.new(g.outputs["Normal"], em.inputs[0])
    return mt


def raw_pass(kind):
    sc.view_layers[0].material_override = emission_override(kind)
    st_ = (sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.filter_width, sc.view_settings.view_transform, tuple(bg.inputs["Color"].default_value))
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.filter_width = 1, False, .01
    sc.view_settings.view_transform = "Standard"
    bg.inputs["Color"].default_value = (0, 0, 0, 1)
    p_ = OUT / f"_{kind}.exr"
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "32"
    sc.render.filepath = str(p_)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(p_))
    a = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)[::-1, :, :3]
    bpy.data.images.remove(im)
    p_.unlink()
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.filter_width, sc.view_settings.view_transform, c_ = st_
    bg.inputs["Color"].default_value = c_
    sc.view_layers[0].material_override = None
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "8"
    return a


def passes_ext(k, cam, ej):
    """Depth and edges for console 10's camera; its own JSON is left as it is, ours (with near/far) goes to <k>_render_camera.json."""
    z = raw_pass("depth")[..., 0]
    n = raw_pass("normal")
    hit = z > 1e-5
    near, far = float(z[hit].min()) * .98, float(z[hit].max()) * 1.02
    d = np.where(hit, np.clip(1 - (z - near) / (far - near), 0, 1), 0)
    np.save(OUT / f"{k}_depth.npy", d.astype(np.float32))
    e = np.zeros(z.shape, bool)
    for ax_ in (0, 1):
        z2, n2, h2 = np.roll(z, -1, ax_), np.roll(n, -1, ax_), np.roll(hit, -1, ax_)
        e |= (hit != h2) | (hit & h2 & ((np.abs(z2 - z) > .015 * np.maximum(z, z2)) | ((n * n2).sum(-1) < math.cos(math.radians(35)))))
    e = e | np.roll(e, 1, 0) | np.roll(e, 1, 1)
    np.save(OUT / f"{k}_edges.npy", e.astype(np.float32))
    Pn = list(ej["projectionMatrix"])
    Pn[10], Pn[14] = -(far + near) / (far - near), -2 * far * near / (far - near)
    j = dict(ej)
    j.update({"near": near, "far": far, "depthRange": [near, far], "projectionMatrix": Pn, "width": sc.render.resolution_x,
              "height": sc.render.resolution_y, "shiftSign": "three", "note": ej.get("note", "") + " | clay render: near/far from its depth pass"})
    (OUT / f"{k}_render_camera.json").write_text(json.dumps(j))
    return near, far, int((~hit).sum())


def passes_and_json(k, cam, fov_y, focus_pt, note):
    z = raw_pass("depth")[..., 0]
    n = raw_pass("normal")
    hit = z > 1e-5
    near, far = float(z[hit].min()) * .98, float(z[hit].max()) * 1.02
    d = np.where(hit, np.clip(1 - (z - near) / (far - near), 0, 1), 0)
    np.save(OUT / f"{k}_depth.npy", d.astype(np.float32))
    e = np.zeros(z.shape, bool)
    rel = .015 if k.startswith("wide") else .0015
    for ax_ in (0, 1):
        z2, n2, h2 = np.roll(z, -1, ax_), np.roll(n, -1, ax_), np.roll(hit, -1, ax_)
        e |= (hit != h2) | (hit & h2 & ((np.abs(z2 - z) > rel * np.maximum(z, z2)) | ((n * n2).sum(-1) < math.cos(math.radians(35)))))
    e = e | np.roll(e, 1, 0) | np.roll(e, 1, 1)
    np.save(OUT / f"{k}_edges.npy", e.astype(np.float32))
    cvi = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
    mt = cvi @ cam.matrix_world
    hy = math.tan(fov_y / 2)
    Wr, Hr = sc.render.resolution_x, sc.render.resolution_y
    hx = hy * Wr / Hr
    Pn = [0.0] * 16
    Pn[0], Pn[5] = 1 / hx, 1 / hy
    Pn[10], Pn[11], Pn[14] = -(far + near) / (far - near), -1, -2 * far * near / (far - near)
    qn = mt.to_quaternion()
    j = {"position": list(mt.translation), "quaternion": [qn.x, qn.y, qn.z, qn.w], "fov": math.degrees(fov_y),
         "aspect": Wr / Hr, "near": near, "far": far, "view": None, "projectionMatrix": Pn,
         "matrixWorld": [mt[r][c] for c in range(4) for r in range(4)], "width": Wr, "height": Hr,
         "depthRange": [near, far], "focus": [round(v) for v in proj(cam, focus_pt)], "core": [0, 0, Wr, Hr],
         "note": note, "shiftSign": "three"}
    (OUT / f"{k}_camera.json").write_text(json.dumps(j))
    return near, far, int((~hit).sum())


GAP_VIEW = Vector((GAP_C.x + 5.0, GAP_C.y + 9.0, 8.5))
HOVER_VIEW_T = Vector((EX - 6, 8, 3))
VIEWS = {
    "wide": dict(pos=WIDE_POS, rot=fwd.to_track_quat("-Z", "Y")),
    "wide_5k": dict(pos=WIDE_POS, rot=fwd.to_track_quat("-Z", "Y"), w=5120, h=2880),
    "bino": dict(pos=BINO_POS, rot=(BINO_TGT - BINO_POS).to_track_quat("-Z", "Y"), fov=BINO_FOV, near=50, far=8000),
    "top": dict(pos=Vector((-12, 0, 300)), rot=Vector((0, 0, -1)).to_track_quat("-Z", "Y"), ortho=82, w=1500, h=1000),
    "north": dict(pos=Vector((-12, 400, 30)), rot=Vector((0, -1, 0)).to_track_quat("-Z", "Y"), ortho=96, w=1500, h=1000),
    "gap_overview": dict(pos=GAP_VIEW, rot=(Vector((-4.0, 15.0, 1.6)) - GAP_VIEW).to_track_quat("-Z", "Y"), fov=math.radians(52), w=1500, h=1000),
}


def hide_for(view):
    for o in bpy.data.objects:
        o.hide_render = False
    if view == "north":
        for o in bpy.data.objects:
            if o.get("tag") in ("town", "city") and o.location.y > FENCE[3]:
                o.hide_render = True


PTS = {
    "facade_w0": (X_FRONT, -CW, FZ), "facade_w1": (X_FRONT, CW, FZ), "len0": (X_BACK - AW, CW, FZ), "len1": (X_FRONT, CW, FZ),
    "spire0": (tx1 + 1.5, TW, PZ), "spire1": (tx1 + 1.5, TW, SPIRE_TIP + 1.6), "apex0": (X_BACK - 2, CW, PZ), "apex1": (X_BACK - 2, 0, NAVE_APEX),
    "wall0": (PLAT[1] + .8, 8, 0), "wall1": (PLAT[1] + .8, 8, PZ), "fence0": (FENCE[1] + .4, -8, 0), "fence1": (FENCE[1] + .4, -8, FENCE_H + .45),
    "person0": (FENCE[1] + 1.5, 8, .15), "person1": (FENCE[1] + 1.5, 8, 1.9), "gap": tuple(GAP_C), "cellar": (CELLAR_OPEN_X, CW + .3, PZ + .69),
    "crow": tuple(cr.location), "cat": tuple(sc_.location), "shutter": tuple(sh_hinge.location), "sign": tuple(sg.location),
    "plat_x0": (PLAT[0], PLAT[2], PZ), "plat_x1": (PLAT[1], PLAT[2], PZ), "plat_y1": (PLAT[1], PLAT[3], PZ),
    "tower_top": ((tx0 + tx1) / 2, 0, TOWER_TOP), "door0": (tx1, 0, FZ), "door1": (tx1, 0, FZ + apx),
}
OLD = json.loads((OUT / "stats.json").read_text()) if (OUT / "stats.json").exists() else {}
stats = {"units": "metres", "church_m": {"width": 2 * CW, "length_with_apse": X_FRONT + T_FRONT - (X_BACK - AW), "nave_apex_above_plateau": NAVE_APEX - PZ,
                                         "tower_top_above_plateau": TOWER_TOP - PZ, "spire_tip_above_plateau": SPIRE_TIP - PZ, "spire_tip_above_street": SPIRE_TIP},
         "plateau_m": {"x": [PLAT[0], PLAT[1]], "y": [PLAT[2], PLAT[3]], "height": PZ}, "fence_m": {"line": FENCE, "height": FENCE_H, "curb": .45, "gap": list(GAP_C)},
         "cellar_window_open_m": PTS["cellar"], "bino": {"pos": list(BINO_POS), "target": list(BINO_TGT), "fov_y_deg": math.degrees(BINO_FOV)},
         "wide": {"pos": list(WIDE_POS), "target": list(TARGET), "fov_y_deg": math.degrees(FOV_Y), "elev_deg": 35, "az_deg": 62},
         "proj": OLD.get("proj", {}), "passes": OLD.get("passes", {})}
HOVER_SHOTS = {"crow": (cr.location, Vector((1.2, 1.4, .5))), "stray_cat": (sc_.location + Vector((0, 0, .2)), Vector((1.6, .9, .6))),
               "shutter_loose": (sh_hinge.location + Vector((0, .3, -.8)), Vector((-3.5, -1.5, -.6))), "shop_sign": (sg.location + Vector((-.5, 0, -.4)), Vector((-2.5, -2.0, -.8)))}
HOVER_SHOTS["fence_gap"] = (GAP_C, Vector((0, 3.0, .4)))
for hn, (tg, off) in HOVER_SHOTS.items():
    VIEWS[f"hover_{hn}"] = dict(pos=tg + off, rot=(-off).to_track_quat("-Z", "Y"), fov=math.radians(40), w=750, h=500)
CLOSE_TGT = {"gap": GAP_C.copy(), "cellar": Vector((CELLAR_OPEN_X, CW + .3, PZ + .69))}
for _mk in ("mid", "mid2"):                                        # console 10's mid cameras: wide's turn and lens, their own positions
    _mj = OUT / f"{_mk}_camera.json"
    if _mj.exists():
        _mp = json.loads(_mj.read_text())["position"]
        MID_POS = Vector((_mp[0], -_mp[2], _mp[1]))                 # three.js Y-up -> Blender Z-up
        for sfx, (ew, eh) in (("", (2560, 1440)), ("_5k", (5120, 2880))):
            VIEWS[f"{_mk}{sfx}"] = dict(pos=MID_POS.copy(), rot=fwd.to_track_quat("-Z", "Y"), w=ew, h=eh, near=.05,
                                        close_tgt=MID_POS + fwd * (55.0 if _mk == "mid" else 7.0))
for ek, tg in CLOSE_TGT.items():
    for sfx, (ew, eh) in (("", (2560, 1440)), ("_5k", (5120, 2880))):
        VIEWS[f"{ek}{sfx}"] = dict(pos=tg - fwd * 7.0, rot=fwd.to_track_quat("-Z", "Y"), w=ew, h=eh, near=.05, close_tgt=tg)
ONLY = os.environ.get("ONLY", "wide,wide_5k,top,north,gap_overview,gap,gap_5k,cellar,cellar_5k," + ",".join(f"hover_{h}" for h in HOVER_SHOTS)).split(",")
for name in [n for n in ONLY if n in VIEWS]:
    v = VIEWS[name]
    hide_for(name)
    if "ext" in v:
        ej = v["ext"]
        Pj = ej["projectionMatrix"]
        q3 = Quaternion((ej["quaternion"][3], ej["quaternion"][0], ej["quaternion"][1], ej["quaternion"][2]))
        m3 = q3.to_matrix().to_4x4()
        m3.translation = Vector(ej["position"])
        cvi = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))
        cam = make_cam((0, 0, 0), Quaternion(), 2 * math.atan(1 / Pj[5]), None, v["w"], v["h"], .02, 6000)
        cam.matrix_world = cvi.inverted() @ m3
        cam.data.shift_x = Pj[8] / 2
        cam.data.shift_y = Pj[9] * v["h"] / (2 * v["w"])
        bpy.context.view_layer.update()
        cp = cam.matrix_world.translation
        CUT_AWAY = []
        for o in bpy.data.objects:                                       # the camera stands inside it: cut it away for this view
            if o.type == "MESH" and not o.hide_render:
                bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
                lo = Vector((min(b.x for b in bb), min(b.y for b in bb), min(b.z for b in bb))) - Vector((.15, .15, .15))
                hi = Vector((max(b.x for b in bb), max(b.y for b in bb), max(b.z for b in bb))) + Vector((.15, .15, .15))
                near_weed = o.get("tag") == "weeds" and o.name.startswith("weed") and (o.location - cp).length < 1.8
                if near_weed or (all(lo[i] <= cp[i] <= hi[i] for i in range(3)) and o.get("tag") not in ("ground", "plateau")):
                    o.hide_render = True
                    CUT_AWAY.append(o.name)
        stats.setdefault("cut_away", {})[name] = CUT_AWAY
        print("CUT_AWAY", name, CUT_AWAY)
    else:
        cam = make_cam(v["pos"], v["rot"], v.get("fov", FOV_Y), v.get("ortho"), v.get("w", W), v.get("h", Hh), v.get("near", .1), v.get("far", 6000))
    stats["proj"][name] = {kk: proj(cam, p) for kk, p in PTS.items()}
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "8"
    sc.render.filepath = str(OUT / (f"{name}_render.png" if name in ("wide", "wide_5k", "bino") or "ext" in v or "close_tgt" in v else f"{name}.png"))
    bpy.ops.render.render(write_still=True)
    if "ext" in v:
        stats["passes"][name] = dict(zip(("near", "far", "void_px"), passes_ext(name, cam, v["ext"])))
    if "close_tgt" in v:
        note_ = ("church2 way in: console 10's mid camera (gap, path and cellar window in one frame), wide's turn and lens"
                 if name.split("_")[0] == "mid" else
                 "church2 way in: console 10's second mid camera (plateau side, 7 m back from the middle of the walk), wide's turn and lens"
                 if name.startswith("mid2") else
                 f"church2 way in: {name.split('_')[0]} close camera, wide_camera's rotation and fov, 7 m back along its ray from the "
                 + ("fence gap" if name.startswith("gap") else "open cellar window (x -8.0)") + "; about 2.6 m of scene in the frame's height")
        stats["passes"][name] = dict(zip(("near", "far", "void_px"), passes_and_json(name, cam, FOV_Y, v["close_tgt"], note_)))
    if name in ("wide", "wide_5k", "bino"):
        note = ("church2 clay: the diorama camera, ENE, 35 deg down, fov 21.2, 290 m out" if name.startswith("wide") else
                "church2 clay: Blake's field glasses from College Hill, 3200 m east, 25 m up; the eyepiece circle is the frame's inscribed circle")
        stats["passes"][name] = dict(zip(("near", "far", "void_px"), passes_and_json(name, cam, v.get("fov", FOV_Y), PTS["tower_top"] if name == "bino" else PTS["door0"], note)))
    bpy.data.objects.remove(cam, do_unlink=True)
for o in bpy.data.objects:
    o.hide_render = False
dg = bpy.context.evaluated_depsgraph_get()
tris = 0
for o in bpy.data.objects:
    if o.type in ("MESH", "CURVE") and o.get("tag") not in ("city", "town", "ground"):
        tris += sum(len(p.vertices) - 2 for p in o.evaluated_get(dg).to_mesh().polygons)
stats["church_plateau_triangles"] = tris
stats["parts"] = len([o for o in bpy.data.objects if o.type in ("MESH", "CURVE")])
stats["town_houses"] = len([o for o in bpy.data.objects if o.get("tag") in ("town", "city")])
stats["hover"] = ["crow (crow_head, crow_wing_l, crow_wing_r)", "stray_cat (stray_cat_head, stray_cat_tail)", "shutter_loose", "shop_sign"]
(OUT / "stats.json").write_text(json.dumps(stats, indent=1))
if os.environ.get("GLB", "1") == "1":
    for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA") or o.get("tag") == "city"]:
        bpy.data.objects.remove(o, do_unlink=True)                 # the far city is for the renders; the page has the painting
    bpy.ops.export_scene.gltf(filepath=str(ROOT / "church.glb"), export_format="GLB", export_apply=True, export_yup=True)
    # the page's pieces: the hover pieces and the way-in nodes only
    keep = [o for o in bpy.data.objects if o.get("tag") in ("hover", "cellar") or o.name in ("fence_gap", "cellar_window_open")]
    bpy.ops.object.select_all(action="DESELECT")
    for o in keep:
        o.select_set(True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT / "church_hover.glb"), export_format="GLB", use_selection=True, export_apply=True, export_yup=True)
    if os.environ.get("WEB", "1") == "1":
        # the web build: the town as boxes with their roof pitch, weeds thinned and merged away from the way in;
        # the church, plateau, fence, gap, wall and cellar window as they are, all in the same world positions
        LO = {}
        for me_hi, w_, dpt_ in HOUSES:
            kind = me_hi.name.split("_")[1]
            floors = {"triple": 3, "brick": 3, "gambrel": 2, "shop": 3}[kind]
            Hh_ = floors * 3.0 + .6
            rh = w_ * (.45 if kind != "gambrel" else .35)
            gable_front = kind in ("triple", "gambrel")
            if gable_front:
                vs = [(-w_ / 2, 0, 0), (w_ / 2, 0, 0), (w_ / 2, -dpt_, 0), (-w_ / 2, -dpt_, 0),
                      (-w_ / 2, 0, Hh_), (w_ / 2, 0, Hh_), (w_ / 2, -dpt_, Hh_), (-w_ / 2, -dpt_, Hh_), (0, 0, Hh_ + rh), (0, -dpt_, Hh_ + rh)]
                fs = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 8), (6, 7, 9), (4, 8, 9, 7), (5, 6, 9, 8)]
            else:
                vs = [(-w_ / 2, 0, 0), (w_ / 2, 0, 0), (w_ / 2, -dpt_, 0), (-w_ / 2, -dpt_, 0),
                      (-w_ / 2, 0, Hh_), (w_ / 2, 0, Hh_), (w_ / 2, -dpt_, Hh_), (-w_ / 2, -dpt_, Hh_), (-w_ / 2, -dpt_ / 2, Hh_ + rh * .8), (w_ / 2, -dpt_ / 2, Hh_ + rh * .8)]
                fs = [(0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7), (4, 5, 9, 8), (6, 7, 8, 9), (4, 8, 7), (5, 6, 9)]
            lo = bpy.data.meshes.new(me_hi.name + "_lo")
            lo.from_pydata(vs, [], fs)
            lo.materials.append(CLAY)
            LO[me_hi.name] = lo
        for o in bpy.data.objects:
            if o.get("tag") == "town" and o.data and o.data.name in LO:
                o.data = LO[o.data.name]
        wee = [o for o in bpy.data.objects if o.get("tag") == "weeds" and o.name.startswith("weed")]
        keep_w = []
        for i, o in enumerate(wee):
            xy = o.location.xy
            near_way = near_path(xy.x, xy.y, NEW_PATH) or (xy - GAP_C.xy).length < 6 or (xy - Vector((CELLAR_OPEN_X, CW))).length < 6
            if near_way or i % 8 == 0:
                keep_w.append(o)
            else:
                bpy.data.objects.remove(o, do_unlink=True)
        bpy.ops.object.select_all(action="DESELECT")
        for o in keep_w:
            o.data = o.data.copy()
            o.select_set(True)
        bpy.context.view_layer.objects.active = keep_w[0]
        bpy.ops.object.join()
        bpy.context.object.name = "weeds_merged"
        # merge every static part into one mesh per kind; the page's named nodes stay as they are
        KEEP_NAMES = {"crow", "crow_head", "crow_wing_l", "crow_wing_r", "stray_cat", "stray_cat_head", "stray_cat_tail", "stray_cat_body",
                      "shutter_loose", "shop_sign", "cellar_window_sash", "fence_gap", "cellar_window_open", "spire_band", "spire_finial"}
        # the ground, trimmed to what the wide frame sees (about 160 m past the hill), held in a unit mesh scaled by its node,
        # so its size doesn't coarsen the position grid the small pieces (fence bars, the crow) are quantized on
        g_ = bpy.data.objects["ground"]
        for v_ in g_.data.vertices:
            v_.co.x = max(-250.0, min(250.0, v_.co.x)) / 250.0
            v_.co.y = max(-250.0, min(250.0, v_.co.y)) / 250.0
            v_.co.z = v_.co.z / 250.0
        g_.scale = (250.0, 250.0, 250.0)
        # the fence: drop the faces nobody sees (bar ends inside the rails, the spear tips' bases)
        for me_f in [m_ for m_ in (PANEL_ME, GAP_ME) if m_]:
            bm_f = bmesh.new()
            bm_f.from_mesh(me_f)
            bmesh.ops.delete(bm_f, geom=[f for f in bm_f.faces if abs(f.normal.z) > .99 and f.calc_area() < .003], context="FACES")
            bm_f.to_mesh(me_f)
            bm_f.free()
        # the railings' iron isn't in the page's model: in the wide view the painting's bars land on the ground behind
        # exactly as seen, and nothing comes close enough to them on the way in to need their depth
        for o in list(bpy.data.objects):
            if o.type == "MESH" and o.get("tag") in ("fence_iron", "fence_stone"):
                bpy.data.objects.remove(o, do_unlink=True)
        # the modelled ashlar and parts, decimated: the page only projects the render onto them, so their surfaces matter,
        # not their chips (keeps the page's triangles near what they were)
        for o in list(bpy.data.objects):
            if o.type == "MESH" and (o.get("tag") in ("stone", "foundation", "fence_stone", "fence_iron") and len(o.data.polygons) > 200):
                dm = o.modifiers.new("dec", "DECIMATE")
                dm.ratio = {"stone": .05, "fence_stone": .08, "fence_iron": .06}.get(o.get("tag"), .12)
        # the stone coursing only where the close cameras see it
        for o in list(bpy.data.objects):
            if o.get("tag") == "stone":
                c_ = o.matrix_world @ Vector(o.bound_box[0])
                if min((c_.xy - GAP_C.xy).length, (c_.xy - Vector((CELLAR_OPEN_X, CW))).length) > 9:
                    bpy.data.objects.remove(o, do_unlink=True)
        groups = {}
        for o in list(bpy.data.objects):
            if o.type not in ("MESH", "CURVE") or o.name in KEEP_NAMES or o.parent or o.children:
                continue
            t_ = o.get("tag", "")
            if t_ in ("hover", "cellar", "ground") or o.name.startswith("fence_panel") or o.name.startswith("fence_gap"):
                continue
            groups.setdefault(t_ or "misc", []).append(o)
        for t_, obs in groups.items():
            if len(obs) < 2:
                continue
            bpy.ops.object.select_all(action="DESELECT")
            for o in obs:
                if o.type == "CURVE":
                    continue
                if o.data.users > 1:
                    o.data = o.data.copy()
                for m_ in list(o.modifiers):
                    with bpy.context.temp_override(object=o, active_object=o):
                        bpy.ops.object.modifier_apply(modifier=m_.name)
                o.select_set(True)
            sel = [o for o in obs if o.select_get()]
            if len(sel) < 2:
                continue
            bpy.context.view_layer.objects.active = sel[0]
            bpy.ops.object.join()
            bpy.context.object.name = f"web_{t_}"
        tri_w = 0
        for o in bpy.data.objects:
            if o.type in ("MESH", "CURVE") and not o.hide_render:
                tri_w += sum(len(pp.vertices) - 2 for pp in o.evaluated_get(bpy.context.evaluated_depsgraph_get()).to_mesh().polygons)
        print("WEB triangles", tri_w)
        bpy.ops.object.select_all(action="DESELECT")
        bpy.ops.export_scene.gltf(filepath=str(ROOT / "church_web.glb"), export_format="GLB", export_apply=True, export_yup=True)
print("=== CHURCH CLAY ===", json.dumps({k: v for k, v in stats.items() if k != "proj"}))
