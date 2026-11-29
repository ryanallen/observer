"""Blake's study, College Hill, Providence, winter 1935: the finished, rendered room (the render skill), from
build_study_clay.py's measured clay: the field glasses (study_glasses_geo.py), the typewriter, books, armchair
(study_props.py), every surface textured and worn (study_mats.py, study_beauty.py), lit by the sunset.

Run:  blender -b -P models/src/build_study.py   (ONLY=close,wide,far  SAMPLES=64|1024  WIDE2X=1  GLB=1)
Writes models/preview/study2/beauty/: <k>_render.png, <k>_camera.json, <k>_depth/edges.npy, stats.json.

--- the clay's notes ---

From "The Haunter of the Dark": the upper floor of an old house; his study a large south-west room,
the desk at a west window looking off the brow of the hill over the lower town's roofs to Federal Hill
and the sunsets behind it; books, canvases of weird scenes, field glasses on the desk.

Metres, Z up in Blender (Y up in the glTF). X east, Y north. Origin at the floor of the room's centre.
Room 5.5 m (E-W) x 4.5 m (N-S) inside, ceiling 2.9 m. The west and south walls are the house's outer walls,
0.35 m thick, with Georgian 12-over-12 sashes. The north and east walls and the ceiling are cut away; the
floor, the outer walls and the town below run on past the cut so no camera ever sees a void.

The diorama camera looks from the north-east, high and far, at the tilt-shift angle. The close camera has
the same rotation and sits on the same ray as the left eyepiece of the field glasses, which lie on the desk
by the west window, objectives on the desk towards the window, eyepieces propped on two books so they look
straight back up the camera ray: the page can zoom from the eyepiece straight out to the whole room.

Run:  blender -b -P models/src/build_study_clay.py        (ONLY=wide,close,top,side to pick shots)
Then: python models/src/study_png.py; python models/src/sheet_study_clay.py
Writes models/preview/study2/: wide_render.png, wide_depth/edges(.npy), wide_camera.json, the same for close,
top.png, side.png, stats.json; models/study.glb (clay, no cameras or lights).
"""
import json
import math
import sys
import os
import random
from pathlib import Path

import bpy
import bmesh
import numpy as np
from mathutils import Matrix, Quaternion, Vector
from bpy_extras.object_utils import world_to_camera_view

ROOT = Path(__file__).resolve().parents[1]
OUT = Path(os.environ["OUTDIR"]) if os.environ.get("OUTDIR") else ROOT / "preview" / "study2" / "beauty"   # OUTDIR: a test run elsewhere
OUT.mkdir(parents=True, exist_ok=True)
SRC_DIR = ROOT / "src"
sys.path.insert(0, str(SRC_DIR))
import study_glasses_geo as G                                       # noqa: E402
rng = random.Random(1935)

X0, X1, Y0, Y1, H, WT = -2.75, 2.75, -2.25, 2.25, 2.9, .35     # inner faces, ceiling, outer wall thickness
HOUSE = (X0 - WT, X1, Y0 - WT, Y1)                               # the upper floor is the study: the cut is at the room's own walls
CUT_H = .3                                                        # the north and east walls, cut down to a low section
GROUND = -3.6                                                     # the garden, one storey and a half down
SILL, HEAD, WW = .62, 2.52, .95                                   # 12-over-12 sash: 950 x 1900, sill 620
WIN_W = (-1.0, 1.2)                                               # west windows (y of centre): desk at the first
WIN_S = (-1.45,)                                                  # south window (x of centre)
DESK = dict(x0=X0 + .05, x1=X0 + .80, y0=-1.72, y1=-.28, h=.76)   # 1440 x 750 x 760, at the first west window

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
CLAY = bpy.data.materials.new("clay")
CLAY.use_nodes = True
_b = CLAY.node_tree.nodes["Principled BSDF"]
_b.inputs["Base Color"].default_value = (.46, .46, .46, 1)
_b.inputs["Roughness"].default_value = .65
exec(compile((SRC_DIR / "study_mats.py").read_text(encoding="utf8"), "study_mats", "exec"))
GM = {"brass": m_brass("fg_brass"), "leather": m_leather("fg_leather"), "enamel": m_enamel("fg_enamel"),     # noqa: F821
      "ebonite": m_ebonite("fg_ebonite"), "glass": m_lens("fg_eyeglass", 300.0), "lens": m_lens("fg_lens", 420.0),   # noqa: F821
      "strap": m_leather("fg_strap", (.07, .035, .02), 500.0, (.2, .11, .06))}                                   # noqa: F821


# ------------------------------------------------------------------ helpers
def link(ob, tag):
    sc.collection.objects.link(ob)
    ob["tag"] = tag
    if ob.type in ("MESH", "CURVE") and not ob.data.materials:
        ob.data.materials.append(CLAY)
    return ob


def cube(name, x0, y0, z0, x1, y1, z1, tag="room"):
    x0, x1 = min(x0, x1), max(x0, x1)
    y0, y1 = min(y0, y1), max(y0, y1)
    z0, z1 = min(z0, z1), max(z0, z1)
    vs = [(x, y, z) for x in (x0, x1) for y in (y0, y1) for z in (z0, z1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me = bpy.data.meshes.new(name)
    me.from_pydata(vs, [], fs)
    return link(bpy.data.objects.new(name, me), tag)


def lbox(name, parent, x0, y0, z0, x1, y1, z1, tag):
    """A box in a parent empty's local frame."""
    ob = cube(name, x0, y0, z0, x1, y1, z1, tag)
    ob.parent = parent
    return ob


def orient(ob, a, b):
    a, b = Vector(a), Vector(b)
    ob.location = a
    ob.rotation_mode = "QUATERNION"
    ob.rotation_quaternion = (b - a).to_track_quat("Z", "Y")


def lathe(name, prof, a, b, seg=24, tag="room", cap=True, smooth=True):
    """Revolve a (radius, height-fraction or metres) profile about the axis a->b. Heights in metres from a."""
    me = bpy.data.meshes.new(name)
    bm = bmesh.new()
    rings = []
    for r, z in prof:
        ring = []
        for i in range(seg):
            t = 2 * math.pi * i / seg
            ring.append(bm.verts.new((r * math.cos(t), r * math.sin(t), z)))
        rings.append(ring)
    for ra, rb in zip(rings, rings[1:]):
        for i in range(seg):
            j = (i + 1) % seg
            bm.faces.new((ra[i], ra[j], rb[j], rb[i]))
    if cap:
        for ring, rev in ((rings[0], True), (rings[-1], False)):
            if ring[0].co.xy.length > 1e-5:
                bm.faces.new(list(reversed(ring)) if rev else ring)
    bm.normal_update()
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = link(bpy.data.objects.new(name, me), tag)
    orient(ob, a, b)
    return ob


def cyl(name, r, a, b, seg=16, tag="room", r2=None):
    L = (Vector(b) - Vector(a)).length
    return lathe(name, [(r, 0), (r if r2 is None else r2, L)], a, b, seg, tag, smooth=seg > 8)


def ball(name, r, loc, scale=(1, 1, 1), tag="room", seg=20):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=seg, ring_count=seg // 2, radius=r)
    ob = bpy.context.object
    bpy.context.collection.objects.unlink(ob)
    ob.name = name
    ob.location, ob.scale = loc, scale
    for p in ob.data.polygons:
        p.use_smooth = True
    return link(ob, tag)


def curve(name, pts, r=.004, tag="room", res=6):
    cu = bpy.data.curves.new(name, "CURVE")
    cu.dimensions = "3D"
    cu.bevel_depth, cu.bevel_resolution, cu.resolution_u = r, 2, res
    sp = cu.splines.new("BEZIER")
    sp.bezier_points.add(len(pts) - 1)
    for bp, p in zip(sp.bezier_points, pts):
        bp.co = p
        bp.handle_left_type = bp.handle_right_type = "AUTO"
    return link(bpy.data.objects.new(name, cu), tag)


def empty(name, loc, tag="node", parent=None):
    e = bpy.data.objects.new(name, None)
    link(e, tag)
    e.location = loc
    if parent:
        e.parent = parent
    return e


def frame(name, parent, w, h, d, border, tag):
    """A picture frame (with its canvas) in the parent's XZ plane, facing local -Y."""
    lbox(f"{name}_canvas", parent, -w / 2, -d * .4, -h / 2, w / 2, 0, h / 2, tag)
    for s, (x0, z0, x1, z1) in enumerate(((-w / 2 - border, -h / 2 - border, -w / 2, h / 2 + border),
                                          (w / 2, -h / 2 - border, w / 2 + border, h / 2 + border),
                                          (-w / 2, -h / 2 - border, w / 2, -h / 2),
                                          (-w / 2, h / 2, w / 2, h / 2 + border))):
        lbox(f"{name}_frame_{s}", parent, x0, -d, z0, x1, 0, z1, tag)


exec(compile((SRC_DIR / "study_props.py").read_text(encoding="utf8"), "study_props", "exec"))
BOOK_MATS[:] = [bpy.data.materials.new("book_cover_tmp"), bpy.data.materials.new("pages_tmp")]   # noqa: F821


# ------------------------------------------------------------------ floor, boards, outer walls
cube("floor_slab", HOUSE[0], HOUSE[2], -.30, HOUSE[1], HOUSE[3], -.006, "floor")
y = HOUSE[2]
k = 0
while y < HOUSE[3]:                                               # oak boards 140 wide, E-W, 4 mm gaps
    w = .14
    cube(f"board_{k}", HOUSE[0], y + .002, -.006, HOUSE[1], y + w - .002, 0, "floor")
    y += w
    k += 1
# the house's outer walls run on past the room (north along the west wall, east along the south wall)

cube("house_wall_west_low", X0 - WT, Y0 - WT, GROUND, X0, Y1, -.30, "ext")       # the storey below
cube("house_wall_south_low", X0 - WT, Y0 - WT, GROUND, X1, Y0, -.30, "ext")
# the rest of the house: the storey below all round, and the upper storey's north and east walls cut low, as a diorama
HX1, HY1 = HOUSE[1], HOUSE[3]
cube("house_wall_south_low_on", X1, Y0 - WT, GROUND, HX1 + WT, Y0, -.30, "ext")
cube("house_wall_west_low_on", X0 - WT, Y1, GROUND, X0, HY1 + WT, -.30, "ext")
cube("house_wall_north_low", X0 - WT, HY1, GROUND, HX1 + WT, HY1 + WT, -.30, "ext")
cube("house_wall_east_low", HX1, Y0 - WT, GROUND, HX1 + WT, HY1 + WT, -.30, "ext")
cube("house_wall_north_cut", X0 - WT, HY1, -.30, HX1 + WT, HY1 + WT, CUT_H, "wall")
cube("house_wall_east_cut", HX1, Y0 - WT, -.30, HX1 + WT, HY1 + WT, CUT_H, "wall")
cube("house_wall_nw_end", X0 - WT, HY1, CUT_H, X0, HY1 + WT, H, "wall")          # the west wall's end, square to the cut
cube("house_wall_south_on_end", HX1, Y0 - WT, 0, HX1 + WT, Y0, H, "ext")
cube("house_sill_course", X0 - WT - .05, Y0 - WT - .05, -.42, HX1 + WT + .05, HY1 + WT + .05, -.3, "ext")
# the lower storey's windows and the front door with its porch, on the north and east faces the far camera sees
for i, x in enumerate(np.linspace(X0 + .6, HX1 - .6, 4)):
    cube(f"house_low_window_n_{i}", x - .45, HY1 + WT, GROUND + 1.0, x + .45, HY1 + WT + .06, GROUND + 2.7, "ext")
    cube(f"house_low_sill_n_{i}", x - .55, HY1 + WT, GROUND + .92, x + .55, HY1 + WT + .12, GROUND + 1.0, "ext")
for i, y in enumerate(np.linspace(Y0 + .6, HY1 - .6, 4)):
    if i == 1:
        cube("house_front_door", HX1 + WT, y - .55, GROUND, HX1 + WT + .06, y + .55, GROUND + 2.4, "ext")
        cube("house_fanlight", HX1 + WT, y - .55, GROUND + 2.4, HX1 + WT + .06, y + .55, GROUND + 2.85, "ext")
        cube("house_porch_roof", HX1 + WT, y - 1.1, GROUND + 3.0, HX1 + WT + 1.4, y + 1.1, GROUND + 3.15, "ext")
        for s_ in (-1, 1):
            cyl(f"house_porch_column_{s_}", .09, (HX1 + WT + 1.25, y + s_ * 1.0, GROUND), (HX1 + WT + 1.25, y + s_ * 1.0, GROUND + 3.0), 10, "ext")
        for k_ in range(3):
            cube(f"house_porch_step_{k_}", HX1 + WT, y - 1.1, GROUND, HX1 + WT + 1.4 + .3 * (2 - k_), y + 1.1, GROUND + .18 * (k_ + 1), "ext")
        continue
    cube(f"house_low_window_e_{i}", HX1 + WT, y - .45, GROUND + 1.0, HX1 + WT + .06, y + .45, GROUND + 2.7, "ext")
    cube(f"house_low_sill_e_{i}", HX1 + WT, y - .55, GROUND + .92, HX1 + WT + .12, y + .55, GROUND + 1.0, "ext")
rng_far = random.Random(77)                                       # its own stream: the room and its view stay exactly as before
# the garden north and east of the house: a path to the door, a picket fence, and the neighbours' houses beyond
cube("garden_path", HX1 + WT, -1.0, GROUND, HX1 + 14, .6, GROUND + .03, "ext")
for i in range(70):
    x = HX1 + 13.5
    y = -12 + i * .4
    if -1.2 < y < .8:
        continue
    cube(f"picket_e_{i}", x, y, GROUND, x + .04, y + .08, GROUND + 1.0, "ext")
cube("picket_rail_e", HX1 + 13.48, -12, GROUND + .7, HX1 + 13.54, 16, GROUND + .76, "ext")
for i in range(60):
    x = -8 + i * .4
    cube(f"picket_n_{i}", x, HY1 + 10.5, GROUND, x + .08, HY1 + 10.54, GROUND + 1.0, "ext")
cube("picket_rail_n", -8, HY1 + 10.48, GROUND + .7, 16, HY1 + 10.54, GROUND + .76, "ext")
for i in range(7):
    bx_ = HX1 + rng_far.uniform(4, 12)
    by_ = rng_far.uniform(HY1 + 2, HY1 + 9) if i < 4 else rng_far.uniform(-8, HY1)
    ball(f"garden_shrub_{i}", rng_far.uniform(.5, .9), (bx_, by_, GROUND + .4), (1, 1, .7), "ext", 10)
for i in range(6):
    tx, ty = (HX1 + rng_far.uniform(5, 12), rng_far.uniform(-6, 14)) if i < 3 else (rng_far.uniform(-6, 12), HY1 + rng_far.uniform(4, 9))
    cyl(f"garden_tree_trunk_{i}", .14, (tx, ty, GROUND), (tx, ty, GROUND + 2.8), 8, "ext", r2=.09)
    for j in range(5):
        a_ = 2 * math.pi * j / 5 + rng_far.uniform(-.4, .4)
        cyl(f"garden_tree_limb_{i}_{j}", .06, (tx, ty, GROUND + 2.2), (tx + 1.4 * math.cos(a_), ty + 1.4 * math.sin(a_), GROUND + rng_far.uniform(4.2, 5.4)), 6, "ext", r2=.015)
cube("house_corner_cap", X0 - WT, Y0 - WT, 0, X0, Y0, H, "room")
cube("house_cornice_w", X0 - WT - .08, Y0 - WT - .08, H - .02, X0 - WT + .02, HOUSE[3], H + .1, "ext")
cube("house_cornice_s", X0 - WT - .08, Y0 - WT - .08, H - .02, HOUSE[1], Y0 - WT + .02, H + .1, "ext")


def wall_run(axis, c0, c1, opens, name):
    """A wall between c0 and c1 along `axis` ('y' = west wall, 'x' = south wall) with window openings."""
    edges = [c0]
    for c in opens:
        edges += [c - WW / 2, c + WW / 2]
    edges.append(c1)
    for i in range(0, len(edges), 2):
        a, b = edges[i], edges[i + 1]
        if axis == "y":
            cube(f"{name}_pier_{i // 2}", X0 - WT, a, 0, X0, b, H, "wall")
        else:
            cube(f"{name}_pier_{i // 2}", a, Y0 - WT, 0, b, Y0, H, "wall")
    for j, c in enumerate(opens):
        a, b = c - WW / 2, c + WW / 2
        if axis == "y":
            cube(f"{name}_under_{j}", X0 - WT, a, 0, X0, b, SILL, "wall")
            cube(f"{name}_over_{j}", X0 - WT, a, HEAD, X0, b, H, "wall")
        else:
            cube(f"{name}_under_{j}", a, Y0 - WT, 0, b, Y0, SILL, "wall")
            cube(f"{name}_over_{j}", a, Y0 - WT, HEAD, b, Y0, H, "wall")


wall_run("y", Y0, Y1, WIN_W, "wall_west")
wall_run("x", X0, X1, WIN_S, "wall_south")


def sash_window(name, axis, c):
    """A 12-over-12 sash in the opening at c, set back 100 from the outer face; trim on the room side."""
    tag = "window"
    if axis == "y":
        P = lambda u, d, z: (X0 - WT + d, c + u, z)          # u along the wall, d into the room from the outer face
    else:
        P = lambda u, d, z: (c + u, Y0 - WT + d, z)

    def bx(n, u0, d0, z0, u1, d1, z1):
        a, b = P(u0, d0, z0), P(u1, d1, z1)
        return cube(f"{name}_{n}", a[0], a[1], a[2], b[0], b[1], b[2], tag)

    hw = WW / 2
    bx("frame_l", -hw, .08, SILL, -hw + .06, .16, HEAD)
    bx("frame_r", hw - .06, .08, SILL, hw, .16, HEAD)
    bx("frame_t", -hw, .08, HEAD - .06, hw, .16, HEAD)
    bx("frame_b", -hw, .06, SILL, hw, .16, SILL + .05)
    mid = (SILL + .05 + HEAD - .06) / 2
    for s, (z0, z1, d0, d1) in enumerate(((SILL + .05, mid + .02, .12, .16), (mid - .02, HEAD - .06, .08, .12))):
        bx(f"sash{s}_l", -hw + .06, d0, z0, -hw + .11, d1, z1)
        bx(f"sash{s}_r", hw - .11, d0, z0, hw - .06, d1, z1)
        bx(f"sash{s}_b", -hw + .06, d0, z0, hw - .06, d1, z0 + .05)
        bx(f"sash{s}_t", -hw + .06, d0, z1 - .05, hw - .06, d1, z1)
        iu0, iu1, iz0, iz1 = -hw + .11, hw - .11, z0 + .05, z1 - .05
        for m in (1, 2):                                     # 3 panes across
            u = iu0 + m * (iu1 - iu0) / 3
            bx(f"sash{s}_muntin_{m}", u - .009, d0 + .01, iz0, u + .009, d1 - .01, iz1)
        for m in (1, 2, 3):                                  # 4 panes up
            z = iz0 + m * (iz1 - iz0) / 4
            bx(f"sash{s}_bar_{m}", iu0, d0 + .01, z - .009, iu1, d1 - .01, z + .009)
    # room side: stool (inner sill), apron, architrave
    bx("stool", -hw - .06, .16, SILL - .03, hw + .06, WT + .05, SILL)
    bx("apron", -hw - .02, WT, SILL - .14, hw + .02, WT + .02, SILL - .03)
    bx("arch_l", -hw - .1, WT, 0 + SILL - .03, -hw, WT + .025, HEAD + .1)
    bx("arch_r", hw, WT, SILL - .03, hw + .1, WT + .025, HEAD + .1)
    bx("arch_t", -hw - .12, WT, HEAD, hw + .12, WT + .03, HEAD + .14)
    g = bx("glass", -hw + .06, .135, SILL + .05, hw - .06, .137, HEAD - .06)
    g["tag"] = "glass"
    # the inside shutters, folded back into the reveals (two leaves a side)
    for s, (u0, u1) in enumerate(((-hw + .005, -hw + .03), (hw - .03, hw - .005))):
        bx(f"shutter_{s}", u0, .17, SILL + .02, u1, WT - .01, HEAD - .02)


for c in WIN_W:
    sash_window(f"window_w{WIN_W.index(c)}", "y", c)
for c in WIN_S:
    sash_window(f"window_s{WIN_S.index(c)}", "x", c)


# skirting and chair (dado) rail on the two walls, broken at windows and the chimney breast
def trim_run(axis, c0, c1, gaps, z0, z1, depth, name):
    cuts = sorted(gaps)
    segs, a = [], c0
    for g0, g1 in cuts:
        if g0 > a:
            segs.append((a, g0))
        a = max(a, g1)
    if a < c1:
        segs.append((a, c1))
    for i, (a, b) in enumerate(segs):
        if axis == "y":
            cube(f"{name}_{i}", X0, a, z0, X0 + depth, b, z1, "wall")
        else:
            cube(f"{name}_{i}", a, Y0, z0, b, Y0 + depth, z1, "wall")


CH0, CH1, CHD = .05, 1.65, .42                                     # chimney breast x range, projection
trim_run("y", Y0, Y1, [], 0, .2, .02, "skirting_w")
trim_run("x", X0, X1, [(CH0, CH1)], 0, .2, .02, "skirting_s")
trim_run("y", Y0, Y1, [(c - WW / 2 - .1, c + WW / 2 + .1) for c in WIN_W], .86, .92, .03, "dado_w")
trim_run("x", X0, X1, [(c - WW / 2 - .1, c + WW / 2 + .1) for c in WIN_S] + [(CH0, CH1)], .86, .92, .03, "dado_s")
cube("cornice_w", X0, Y0, H - .1, X0 + .08, Y1, H, "wall")
cube("cornice_s", X0, Y0, H - .1, X1, Y0 + .08, H, "wall")

# ------------------------------------------------------------------ the fireplace on the south wall
by = Y0 + CHD
FB0, FB1, FBH = .45, 1.25, .78                                     # firebox opening 800 x 780
cube("chimney_breast_l", CH0, Y0, 0, FB0, by, H, "fireplace")
cube("chimney_breast_r", FB1, Y0, 0, CH1, by, H, "fireplace")
cube("chimney_breast_top", FB0, Y0, FBH, FB1, by, H, "fireplace")
cube("firebox_back", FB0, Y0, 0, FB1, Y0 + .08, FBH, "fireplace")
cube("surround_l", FB0 - .2, by, 0, FB0 - .02, by + .04, 1.18, "fireplace")
cube("surround_r", FB1 + .02, by, 0, FB1 + .2, by + .04, 1.18, "fireplace")
cube("surround_frieze", FB0 - .2, by, FBH, FB1 + .2, by + .035, 1.18, "fireplace")
cube("mantel_shelf", CH0 - .06, Y0, 1.18, CH1 + .06, by + .12, 1.23, "fireplace")
cube("mantel_bed", FB0 - .24, by, 1.13, FB1 + .24, by + .07, 1.18, "fireplace")
cube("hearth", CH0 + .1, Y0 + .08, 0, CH1 - .1, by + .45, .035, "fireplace")
cube("fender_front", FB0 - .1, by + .32, .035, FB1 + .1, by + .335, .13, "fireplace")
cube("fender_l", FB0 - .1, by, .035, FB0 - .085, by + .335, .13, "fireplace")
cube("fender_r", FB1 + .085, by, .035, FB1 + .1, by + .335, .13, "fireplace")
cube("grate", FB0 + .12, Y0 + .12, .1, FB1 - .12, Y0 + .32, .26, "fireplace")
for i in range(4):
    cube(f"grate_leg_{i}", FB0 + .14 + i * .17, Y0 + .3, .035, FB0 + .16 + i * .17, Y0 + .32, .1, "fireplace")
for i, (a, b) in enumerate((((FB0 + .2, Y0 + .2, .3), (FB1 - .15, Y0 + .25, .3)),
                            ((FB0 + .25, Y0 + .28, .33), (FB1 - .25, Y0 + .17, .36)))):
    cyl(f"log_{i}", .045, a, b, 10, "fireplace")
# fire irons on a stand
fi = Vector((FB1 + .32, by + .2, .035))
cyl("fire_irons_stand", .07, fi, fi + Vector((0, 0, .02)), 12, "fireplace")
cyl("fire_irons_post", .008, fi, fi + Vector((0, 0, .62)), 8, "fireplace")
for i, ang in enumerate((0, 2.1, 4.2)):
    off = Vector((math.cos(ang) * .03, math.sin(ang) * .03, 0))
    cyl(f"fire_iron_{i}", .006, fi + off + Vector((0, 0, .05)), fi + off * 1.4 + Vector((0, 0, .7)), 6, "fireplace")
# on the mantel: candlesticks, a squat jar, two books, a small dark idol (a souvenir of his weird reading)
mz = 1.23
for i, x in enumerate((CH0 + .15, CH1 - .15)):
    lathe(f"candlestick_{i}", [(.045, 0), (.045, .015), (.012, .03), (.012, .2), (.022, .21), (.022, .225)],
          (x, by - .12, mz), (x, by - .12, mz + 1), 16, "mantel")
    cyl(f"candle_{i}", .011, (x, by - .12, mz + .225), (x, by - .12, mz + .33), 10, "mantel")
lathe("mantel_jar", [(.0, 0), (.05, 0), (.07, .06), (.06, .13), (.035, .15), (.04, .17), (0, .17)],
      (.42, by - .14, mz), (.42, by - .14, mz + 1), 18, "mantel")
book("mantel_book_0", .035, .17, .25, (1.145, by - .115, mz + .0175), (0, 0, math.radians(90)), "mantel", lying=True)   # noqa: F821
book("mantel_book_1", .03, .14, .21, (1.145, by - .12, mz + .05), (0, 0, math.radians(84)), "mantel", lying=True)   # noqa: F821
lathe("mantel_idol", [(0, 0), (.03, 0), (.03, .02), (.02, .05), (.024, .09), (.016, .12), (.02, .14), (0, .15)],
      (.8, by - .1, mz), (.8, by - .1, mz + 1), 8, "mantel", smooth=False)
# his canvas over the mantel: a weird scene, 900 x 650
ov = empty("over_mantel", ((CH0 + CH1) / 2, by, 1.95), "art")
ov.rotation_euler = (0, 0, math.radians(180))
frame("over_mantel_painting", ov, .9, .65, .04, .05, "art")

# ------------------------------------------------------------------ the desk at the first west window
D = DESK
dz = D["h"]
cube("desk_top", D["x0"], D["y0"], dz - .035, D["x1"], D["y1"], dz, "desk")
for s, (ya, yb) in enumerate(((D["y0"] + .02, D["y0"] + .44), (D["y1"] - .44, D["y1"] - .02))):
    cube(f"desk_pedestal_{s}", D["x0"] + .03, ya, .05, D["x1"] - .03, yb, dz - .035, "desk")
    cube(f"desk_plinth_{s}", D["x0"] + .05, ya + .02, 0, D["x1"] - .05, yb - .02, .05, "desk")
    for r in range(3):                                         # three drawers, fronts to the east (his side)
        z0, z1 = .08 + r * .205, .08 + r * .205 + .19
        cube(f"desk_drawer_{s}_{r}", D["x1"] - .03, ya + .02, z0, D["x1"] - .01, yb - .02, z1, "desk")
        cyl(f"desk_knob_{s}_{r}", .012, (D["x1"] - .01, (ya + yb) / 2, (z0 + z1) / 2), (D["x1"] + .015, (ya + yb) / 2, (z0 + z1) / 2), 10, "desk")
cube("desk_modesty", D["x0"] + .03, D["y0"] + .44, .3, D["x0"] + .06, D["y1"] - .44, dz - .035, "desk")
cube("desk_centre_drawer", D["x1"] - .03, D["y0"] + .46, dz - .12, D["x1"] - .01, D["y1"] - .46, dz - .04, "desk")
cube("desk_blotter", D["x0"] + .25, -1.25, dz, D["x1"] - .06, -.75, dz + .004, "desk")
top = dz + .004

# the typewriter (an Underwood No. 5: 300 wide, 330 deep, 170 high), keys to the east, at the north of the blotter
tw = empty("typewriter", (D["x0"] + .36, -.58, top), "desk")
tw.rotation_euler = (0, 0, math.radians(-4))
typewriter(tw)                                                      # noqa: F821
# the manuscript: a stack of typed sheets (letter, 216 x 279) and the top page loose (hover: it lifts)
ms = Vector((D["x1"] - .15, -1.42, top))
cube("manuscript_stack", ms.x - .108, ms.y - .14, top, ms.x + .108, ms.y + .14, top + .028, "desk")
pg = empty("desk_page", (ms.x - .108, ms.y, top + .028), "hover")    # origin at the west edge it hinges on
me = bpy.data.meshes.new("desk_page_sheet")
bm = bmesh.new()
nu, nv = 10, 6
vs = [[bm.verts.new((.216 * i / nu, -.14 + .28 * j / nv, .02 * (i / nu) ** 2)) for j in range(nv + 1)] for i in range(nu + 1)]
for i in range(nu):
    for j in range(nv):
        bm.faces.new((vs[i][j], vs[i + 1][j], vs[i + 1][j + 1], vs[i][j + 1]))
bm.to_mesh(me)
bm.free()
sheet_ob = link(bpy.data.objects.new("desk_page_sheet", me), "hover")
sheet_ob.parent = pg
sheet_ob.modifiers.new("t", "SOLIDIFY").thickness = .0015
pg.rotation_euler = (0, math.radians(-6), math.radians(4))
# loose sheets and a letter, a sketch of the steeple
for i, (x, y_, a) in enumerate(((D["x0"] + .2, -1.52, 12), (D["x1"] - .2, -.98, -20))):
    s = cube(f"loose_sheet_{i}", -.108, -.14, 0, .108, .14, .002, "desk")
    s.location, s.rotation_euler = (x, y_, top), (0, 0, math.radians(a))
# the banker's lamp (green shade in life), with its pull chain (hover: it swings)
lb = Vector((D["x1"] - .12, -.42, top))
lathe("desk_lamp_base", [(0, 0), (.075, 0), (.075, .015), (.05, .03), (0, .03)], lb, lb + Vector((0, 0, 1)), 20, "desk")
cyl("desk_lamp_stem", .009, lb + Vector((0, 0, .03)), lb + Vector((0, 0, .3)), 10, "desk")
cyl("desk_lamp_yoke", .006, lb + Vector((0, -.12, .3)), lb + Vector((0, .12, .3)), 8, "desk")
sh = lathe("desk_lamp_shade", [(0, -.13), (.045, -.13), (.06, -.1), (.065, .1), (.06, .13), (0, .13)],
           lb + Vector((.02, 0, .33)), lb + Vector((.02, 1, .33)), 24, "desk")
sh.scale = (1, 1, 1)
cyl("desk_lamp_bulb_cap", .01, lb + Vector((.02, 0, .27)), lb + Vector((.02, 0, .28)), 8, "desk")
chain = empty("lamp_chain", lb + Vector((.07, .06, .30)), "hover")             # origin at the shade: it swings from here
c1 = cyl("lamp_chain_links", .0018, (0, 0, 0), (0, 0, -.12), 6, "hover")
c1.parent = chain
c1.location = (0, 0, 0)
c1.rotation_quaternion = Quaternion((1, 0, 0), math.pi)
b1 = ball("lamp_chain_pull", .007, (0, 0, -.125), (1, 1, 1.5), "hover", 12)
b1.parent = chain
empty("lamp_bulb", lb + Vector((.02, 0, .29)), "node")
# ink, pen, pencils, ashtray, cup, paperweight
lathe("inkwell", [(0, 0), (.035, 0), (.035, .035), (.015, .045), (.015, .055), (0, .055)],
      (D["x1"] - .1, -1.14, top), (D["x1"] - .1, -1.14, top + 1), 16, "desk")
cyl("pen", .005, (D["x1"] - .27, -1.2, top + .006), (D["x1"] - .15, -1.25, top + .006), 8, "desk")
PCY = -1.64
lathe("pencil_cup", [(0, 0), (.035, 0), (.037, .11), (.032, .11), (.03, .005), (0, .005)],
      (D["x0"] + .1, PCY, top), (D["x0"] + .1, PCY, top + 1), 18, "desk", cap=False)
for i in range(6):
    a = 2 * math.pi * i / 6
    p = Vector((D["x0"] + .1 + .015 * math.cos(a), PCY + .015 * math.sin(a), top + .01))
    cyl(f"pencil_{i}", .0035, p, p + Vector((.02 * math.cos(a), .02 * math.sin(a), .17 + .01 * (i % 3))), 6, "desk")
lathe("ashtray", [(0, 0), (.06, 0), (.065, .02), (.055, .022), (.045, .008), (0, .008)],
      (D["x1"] - .13, -.86, top), (D["x1"] - .13, -.86, top + 1), 20, "desk")
lathe("coffee_cup", [(0, 0), (.03, 0), (.04, .07), (.037, .07), (.028, .005), (0, .005)],
      (D["x1"] - .1, -1.62, top), (D["x1"] - .1, -1.62, top + 1), 18, "desk", cap=False)
lathe("saucer", [(0, 0), (.07, .005), (.075, .012), (0, .006)],
      (D["x1"] - .1, -1.62, top - .001), (D["x1"] - .1, -1.62, top + 1), 20, "desk")
# ------------------------------------------------------------------ the field glasses, propped to look up the camera ray
CAM_EL, CAM_AZ = math.radians(35), math.radians(42)              # camera from the north-east, 35 degrees down
fwd = -Vector((math.sin(CAM_AZ) * math.cos(CAM_EL), math.cos(CAM_AZ) * math.cos(CAM_EL), math.sin(CAM_EL)))
fg = empty("field_glasses", (0, 0, 0), "glasses")
# local frame: +Z the eyepiece axis (out of the eyepieces), X across the pair, Y up off the hinge
IPD, OBJ = G.IPD, G.OBJ
fg_obs = G.build_glasses(link, GM, fg)
eye_c = empty("eyepiece_center", (-IPD / 2, 0, G.EYE_Z), "node", fg)
empty("eyepiece_center_r", (IPD / 2, 0, G.EYE_Z), "node", fg)
# Federal Hill's church (built with the town below): the belfry the glasses are aimed at
CHURCH_SCALE = .6                                                    # the church scene's church (models/church.glb), 60 m steeple -> 36 m
CHURCH_AIM = Vector((-352.0 + 1.6 * CHURCH_SCALE, -40.0, 3.0 + 26.0 * CHURCH_SCALE))   # its belfry
PANE = (X0 - WT + .136, WIN_W[0], .82)                              # the glass plane, the window's middle column, the lowest pane
GX, GY = D["x0"] + .2, WIN_W[0]
glass_meshes = [o for o in fg.children_recursive if o.type == "MESH"]


def zmin(objs):
    return min((o.matrix_world @ Vector(c)).z for o in objs for c in o.bound_box)


eye_guess = Vector((GX + .17, GY, .83))
for _it in range(6):
    LOOK = (CHURCH_AIM - eye_guess).normalized()                    # out of the eyepiece, through the objectives, west
    ax = -LOOK                                                       # local Z: out of the eyepieces, back into the room
    across = Vector((0, 0, 1)).cross(ax).normalized()
    upl = ax.cross(across).normalized()
    fg.rotation_mode = "QUATERNION"
    fg.rotation_quaternion = Matrix((across, upl, ax)).transposed().to_quaternion()
    fg.location = (GX, GY, 0)
    bpy.context.view_layer.update()
    fg.location.z = top - zmin(glass_meshes) + .0004                # resting on the barrels and the prism housings
    bpy.context.view_layer.update()
    eye_guess = eye_c.matrix_world.translation.copy()
    t_ = (PANE[0] - eye_guess.x) / LOOK.x
    hit_ = eye_guess + LOOK * t_
    GY += PANE[1] - hit_.y                                           # slide it so the line of sight crosses the pane's middle
EYE = eye_c.matrix_world.translation.copy()
print("GLASSES", tuple(round(v, 3) for v in EYE), "look", tuple(round(v, 4) for v in LOOK), "pane hit", tuple(round(v, 3) for v in hit_))
# the leather neck strap: out of the lugs, in a loose loop on the desk behind the eyepieces
la, lb_ = fg.matrix_world @ fg_obs["lug_l"], fg.matrix_world @ fg_obs["lug_r"]
G.strap_curve("fg_strap", [la, la + Vector((.02, -.04, -.035)), Vector((la.x + .12, la.y - .07, top + .0012)),
                           Vector((la.x + .26, la.y + .02, top + .0012)), Vector((lb_.x + .2, lb_.y + .07, top + .0012)),
                           lb_ + Vector((.02, .04, -.035)), lb_], link, GM["strap"])

# ------------------------------------------------------------------ his chair at the desk
ch = empty("desk_chair", (D["x1"] + .42, -1.0, 0), "chair")
ch.rotation_euler = (0, 0, math.radians(-12))
lbox("desk_chair_seat", ch, -.22, -.22, .43, .22, .22, .47, "chair")
for i, (x, y_) in enumerate(((-.19, -.19), (.19, -.19), (-.19, .19), (.19, .19))):
    c = cyl(f"desk_chair_leg_{i}", .016, (x * 1.1, y_ * 1.1, 0), (x, y_, .43), 8, "chair")
    c.parent = ch
for i in range(5):                                                # a spindle back on the far (east) side
    y_ = -.16 + i * .08
    c = cyl(f"desk_chair_spindle_{i}", .009, (.2, y_, .47), (.24, y_ * 1.05, .92), 8, "chair")
    c.parent = ch
c = cyl("desk_chair_crest", .022, (.245, -.23, .93), (.245, .23, .93), 10, "chair")
c.parent = ch
for i, y_ in enumerate((-.2, .2)):
    c = cyl(f"desk_chair_stretch_{i}", .009, (-.2, y_, .15), (.2, y_, .15), 6, "chair")
    c.parent = ch

# ------------------------------------------------------------------ the longcase clock between the west windows (hover: the pendulum swings)
ck = empty("clock", (X0 + .14, .2, 0), "clock")
lbox("clock_plinth", ck, -.14, -.25, 0, .14, .25, .12, "clock")
lbox("clock_base", ck, -.12, -.22, .12, .12, .22, .55, "clock")
lbox("clock_trunk", ck, -.11, -.17, .55, .11, .17, 1.55, "clock")
lbox("clock_door_l", ck, .11, -.15, .62, .125, -.12, 1.5, "clock")
lbox("clock_door_r", ck, .11, .12, .62, .125, .15, 1.5, "clock")
lbox("clock_door_t", ck, .11, -.15, 1.47, .125, .15, 1.5, "clock")
lbox("clock_door_b", ck, .11, -.15, .62, .125, .15, .65, "clock")
lbox("clock_trunk_back", ck, -.11, -.15, .62, -.08, .15, 1.5, "clock")
lbox("clock_waist_cap", ck, -.13, -.21, 1.55, .13, .21, 1.6, "clock")
lbox("clock_hood", ck, -.12, -.2, 1.6, .13, .2, 2.02, "clock")
lbox("clock_cornice", ck, -.14, -.23, 2.02, .15, .23, 2.07, "clock")
for i, y_ in enumerate((-.12, 0, .12)):
    lathe(f"clock_finial_{i}", [(0, 0), (.025, 0), (.03, .03), (.012, .06), (.016, .085), (0, .1)],
          (0, y_, 2.07), (0, y_, 3.07), 12, "clock").parent = ck
dial = cyl("clock_dial", .14, (.13, 0, 1.81), (.135, 0, 1.81), 32, "clock")
dial.parent = ck
for i, (ln, ang) in enumerate(((.07, 40), (.1, 150))):
    hd = lbox(f"clock_hand_{i}", ck, .135, -.004, 0, .139, .004, ln, "clock")
    hd.location = (0, 0, 1.81)
    hd.rotation_euler = (math.radians(ang), 0, 0)
pend = empty("clock_pendulum", (.02, 0, 1.52), "hover", ck)                      # origin at the pivot
pr_ = cyl("clock_pendulum_rod", .004, (0, 0, 0), (0, 0, -.74), 6, "hover")
pr_.parent = pend
pr_.location = (0, 0, 0)
pr_.rotation_quaternion = Quaternion((1, 0, 0), math.pi)
bob = cyl("clock_pendulum_bob", .055, (-.006, 0, -.74), (.006, 0, -.74), 24, "hover")
bob.parent = pend
bob.rotation_quaternion = Quaternion((0, 1, 0), math.pi / 2)
bob.location = (-.006, 0, -.74)
for i in range(2):
    cyl(f"clock_weight_{i}", .022, (-.03, -.06 + .12 * i, 1.05 - .12 * i), (-.03, -.06 + .12 * i, 1.28 - .12 * i), 14, "clock").parent = ck

# ------------------------------------------------------------------ painting: the easel by the second west window, the taboret, stacked canvases
ez = empty("easel", (X0 + 1.05, 1.28, 0), "easel")
ez.rotation_euler = (0, 0, math.radians(150))                       # canvas faces the room (north-east), the window light behind it
for i, x in enumerate((-.28, .28)):
    c = cyl(f"easel_leg_{i}", .016, (x, -.05, 0), (x * .25, .02, 1.85), 8, "easel")
    c.parent = ez
c = cyl("easel_back_leg", .016, (0, .55, 0), (0, .04, 1.7), 8, "easel")
c.parent = ez
c = cyl("easel_mast", .02, (0, -.03, .3), (0, .02, 1.95), 8, "easel")
c.parent = ez
lbox("easel_tray", ez, -.36, -.12, .83, .36, -.02, .86, "easel")
lbox("easel_tray_lip", ez, -.36, -.13, .86, .36, -.12, .88, "easel")
lbox("easel_tray_low", ez, -.3, -.12, .38, .3, -.02, .41, "easel")
cv2 = empty("easel_canvas_2", (0, -.1, .6), "art", ez)                # a second, small canvas below: 500 x 400
cv2.rotation_euler = (math.radians(-8), 0, 0)
frame("easel_canvas_2_w", cv2, .5, .38, .022, .001, "art")
lbox("easel_clamp", ez, -.05, -.07, 1.55, .05, -.02, 1.6, "easel")
cv = empty("easel_canvas", (0, -.09, 1.24), "art", ez)
cv.rotation_euler = (math.radians(-4), 0, 0)
frame("easel_canvas_w", cv, .61, .76, .025, .001, "art")             # 610 x 760 on its stretcher, half done
# palette and brushes on the taboret
tb = empty("taboret", (X0 + 1.55, 1.85, 0), "easel")
tb.rotation_euler = (0, 0, math.radians(20))
lbox("taboret_top", tb, -.25, -.2, .68, .25, .2, .71, "easel")
lbox("taboret_body", tb, -.22, -.18, .06, .22, .18, .68, "easel")
for r in range(3):
    lbox(f"taboret_drawer_{r}", tb, -.2, -.19, .1 + r * .19, .2, -.18, .27 + r * .19, "easel")
pal = lathe("palette", [(0, 0), (.16, 0), (.16, .004), (0, .004)], (0, 0, 0), (0, 0, 1), 28, "easel")
pal.parent = tb
pal.location, pal.scale = (-.05, .02, .71), (1, .7, 1)
for i in range(7):
    a = math.radians(-60 + i * 30)
    ball(f"paint_blob_{i}", .012, (-.05 + .12 * math.cos(a), .02 + .085 * math.sin(a), .717), (1, 1, .5), "easel", 10).parent = tb
jar = lathe("brush_jar", [(0, 0), (.04, 0), (.042, .13), (.038, .13), (.036, .005), (0, .005)], (.16, -.08, .71), (.16, -.08, 1.71), 16, "easel", cap=False)
jar.parent = tb
for i in range(7):
    a = 2 * math.pi * i / 7
    p = Vector((.16 + .018 * math.cos(a), -.08 + .018 * math.sin(a), .72))
    c = cyl(f"brush_{i}", .004, p, p + Vector((.03 * math.cos(a), .03 * math.sin(a), .26 + .03 * (i % 3))), 6, "easel")
    c.parent = tb
for i in range(5):
    t_ = cyl(f"paint_tube_{i}", .01, (.0, 0, 0), (.09, 0, 0), 8, "easel")
    t_.parent = tb
    t_.location = (.02 + .005 * i, .1 + .022 * i - .05, .72)
    t_.rotation_quaternion = Quaternion((0, 0, 1), math.radians(10 * i)) @ Quaternion((0, 1, 0), math.pi / 2)
# stacked canvases: leaning on the west wall north of the second window, and under the south window
STACKS = [((X0 + .02, 1.98), 90, [(.76, .61), (.9, .7), (.61, .5), (1.0, .8), (.5, .4)]),
          ((-1.1, Y0 + .02), 0, [(.6, .5), (.7, .55), (.5, .4)])]
for si, ((sx, sy), rot, sizes) in enumerate(STACKS):
    for i, (w, h_) in enumerate(sizes):
        e = empty(f"canvas_stack_{si}_{i}", (sx, sy, 0), "art")
        lean = math.radians(10 + 2 * i)
        if rot == 90:
            e.location = (sx + .02 + .045 * i, sy + rng.uniform(-.08, .08), 0)
            e.rotation_euler = (0, -lean, 0)
            e.rotation_mode = "XYZ"
            lbox(f"canvas_stack_{si}_{i}_board", e, 0, -h_ / 2, 0, .022, h_ / 2, w, "art")
        else:
            e.location = (sx + rng.uniform(-.1, .1), sy + .02 + .045 * i, 0)
            e.rotation_euler = (lean, 0, 0)
            lbox(f"canvas_stack_{si}_{i}_board", e, -w / 2, 0, 0, w / 2, .022, h_, "art")
# two finished canvases hung on the south wall west of the chimney breast
for i, (x, z, w, h_) in enumerate(((-.62, 1.65, .46, .58), (-.25, 1.45, .3, .38))):
    e = empty(f"hung_canvas_{i}", (x, Y0, z), "art")
    e.rotation_euler = (0, 0, math.radians(180))
    frame(f"hung_canvas_{i}_f", e, w, h_, .035, .04, "art")

# ------------------------------------------------------------------ the radiator under the second west window
rx = X0 + .02
for i in range(18):
    y_ = WIN_W[1] - .36 + i * .042
    cube(f"radiator_col_{i}", rx + .02, y_, .12, rx + .17, y_ + .03, .72, "radiator")
cube("radiator_top", rx + .02, WIN_W[1] - .36, .7, rx + .17, WIN_W[1] + .4, .73, "radiator")
cube("radiator_bot", rx + .02, WIN_W[1] - .36, .12, rx + .17, WIN_W[1] + .4, .16, "radiator")
for i, y_ in enumerate((WIN_W[1] - .33, WIN_W[1] + .36)):
    cube(f"radiator_foot_{i}", rx + .05, y_ - .02, 0, rx + .14, y_ + .02, .12, "radiator")
cyl("radiator_pipe", .016, (rx + .1, WIN_W[1] + .4, .2), (rx + .1, WIN_W[1] + .52, .2), 10, "radiator")
cyl("radiator_pipe_down", .016, (rx + .1, WIN_W[1] + .52, .2), (rx + .1, WIN_W[1] + .52, 0), 10, "radiator")

# ------------------------------------------------------------------ the bookcase on the south wall, east of the chimney, and books everywhere
BK = dict(x0=1.78, x1=2.7, d=.32, h=2.25)
bx0, bx1, byf = BK["x0"], BK["x1"], Y0 + BK["d"]
cube("bookcase_side_w", bx0, Y0, 0, bx0 + .025, byf, BK["h"], "books")
cube("bookcase_side_e", bx1 - .025, Y0, 0, bx1, byf, BK["h"], "books")
cube("bookcase_back", bx0, Y0, 0, bx1, Y0 + .01, BK["h"], "books")
cube("bookcase_cornice", bx0 - .03, Y0, BK["h"], bx1 + .03, byf + .04, BK["h"] + .06, "books")
cube("bookcase_plinth", bx0, Y0, 0, bx1, byf + .01, .1, "books")
shelves = [.1, .48, .82, 1.14, 1.46, 1.78, 2.1]
for s, z in enumerate(shelves):
    cube(f"bookcase_shelf_{s}", bx0 + .025, Y0 + .01, z, bx1 - .025, byf, z + .022, "books")


def fill_books(name, x0, x1, y_back, y_front, z, hmax, axis="x", tag="books"):
    x = x0
    n = 0
    while x < x1 - .02:
        if rng.random() < .07:                                       # a gap, or a leaning book
            x += rng.uniform(.03, .08)
            continue
        w = rng.uniform(.018, .05)
        h_ = rng.uniform(.6, 1.0) * hmax
        dpt = rng.uniform(.6, .95) * (y_front - y_back)
        if x + w > x1:
            break
        yb_ = y_front - dpt - .004
        book(f"{name}_{n}", w, dpt, h_, (x + w / 2, yb_ + dpt / 2, z + h_ / 2), (0, 0, 0), tag)   # noqa: F821
        x += w + .002
        n += 1
        if rng.random() < .05 and x < x1 - .25:                     # a short horizontal pile
            for j in range(rng.randint(2, 4)):
                hh = rng.uniform(.025, .045)
                book(f"{name}_{n}_lie{j}", hh, dpt * .9, .2 - .01 * j, (x + .1, y_back + .02 + dpt * .45, z + j * .04 + hh / 2),
                     (0, 0, math.radians(90) + rng.uniform(-.05, .05)), tag, lying=True)              # noqa: F821
            x += .21


for s, z in enumerate(shelves[:-1]):
    fill_books(f"book_s{s}", bx0 + .03, bx1 - .03, Y0, byf, z + .022, min(.3, shelves[s + 1] - z - .04))
# piles of books on the floor by the desk and by the chair
for p_i, (px, py, n) in enumerate(((X0 + .25, .02 - .02, 5), (D["x1"] + .2, -1.88, 4), (1.75, .55, 6))):
    zz = 0
    for j in range(n):
        w, d_, h_ = rng.uniform(.14, .2), rng.uniform(.2, .28), rng.uniform(.025, .055)
        book(f"floor_books_{p_i}_{j}", h_, d_, w, (px + rng.uniform(-.015, .015), py + rng.uniform(-.015, .015), zz + h_ / 2),
             (0, 0, rng.uniform(-.4, .4)), "books", lying=True)                                      # noqa: F821
        zz += h_

# ------------------------------------------------------------------ the fireside: rug, wing armchair, side table, floor lamp, cat, globe, chest
RUG = (-1.85, 1.75, -1.75, 1.05)                                        # 3600 x 2800, under the desk chair and the fireside
cube("rug", RUG[0], RUG[2], 0, RUG[1], RUG[3], .014, "rug")
for i, (x0, y0, x1, y1) in enumerate(((RUG[0], RUG[2], RUG[1], RUG[2] + .12), (RUG[0], RUG[3] - .12, RUG[1], RUG[3]),
                                      (RUG[0], RUG[2], RUG[0] + .12, RUG[3]), (RUG[1] - .12, RUG[2], RUG[1], RUG[3]))):
    cube(f"rug_border_{i}", x0, y0, .014, x1, y1, .02, "rug")
for side, x_ in enumerate((RUG[0], RUG[1])):
    for i in range(int((RUG[3] - RUG[2]) / .05)):
        y_ = RUG[2] + .02 + i * .05
        cube(f"rug_fringe_{side}_{i}", x_ - .05 if side == 0 else x_, y_, 0, x_ if side == 0 else x_ + .05, y_ + .012, .004, "rug")
ac = empty("armchair", (.62, -.62, 0), "chair")
ac.rotation_euler = (0, 0, math.radians(10))                            # facing the fire (south)
wing_armchair(ac)                                                   # noqa: F821
# the side table with his pipe (hover: smoke from the bowl), tobacco tin, a book
stp = Vector((1.3, -.55, 0))
lathe("side_table", [(0, 0), (.16, 0), (.16, .025), (.03, .05), (.025, .55), (.03, .6), (.27, .6), (.27, .63), (0, .63)],
      stp, stp + Vector((0, 0, 1)), 24, "fireside")
pipe = empty("pipe", stp + Vector((-.08, .06, .63)), "hover")
p1 = lathe("pipe_bowl", [(0, 0), (.016, 0), (.019, .045), (.014, .045), (.012, .008), (0, .008)], (0, 0, 0), (0, 0, 1), 14, "hover", cap=False)
p1.parent = pipe
p2 = cyl("pipe_stem", .0055, (0, 0, .008), (.13, .03, .02), 8, "hover")
p2.parent = pipe
empty("pipe_smoke_origin", (0, 0, .05), "node", pipe)
lathe("ashtray_side", [(0, 0), (.055, 0), (.06, .018), (.05, .02), (.04, .006), (0, .006)], stp + Vector((-.06, .05, .63)), stp + Vector((-.06, .05, 1.63)), 18, "fireside")
cube("tobacco_tin", stp.x + .05, stp.y - .1, .63, stp.x + .15, stp.y - .02, .65, "fireside")
book("side_table_book", .035, .24, .16, stp + Vector((.07, .08, .63 + .0175)), (0, 0, .5 + math.pi / 2), "fireside", lying=True)   # noqa: F821
# floor lamp behind the chair
fl = Vector((1.05, -.1, 0))
lathe("floor_lamp_base", [(0, 0), (.15, 0), (.15, .02), (.05, .04), (0, .04)], fl, fl + Vector((0, 0, 1)), 20, "fireside")
cyl("floor_lamp_pole", .012, fl + Vector((0, 0, .04)), fl + Vector((0, 0, 1.45)), 10, "fireside")
lathe("floor_lamp_shade", [(.1, 0), (.21, -.0), (.12, .28), (.11, .28)], fl + Vector((0, 0, 1.32)), fl + Vector((0, 0, 2.32)), 24, "fireside", cap=False)
bpy.data.objects["floor_lamp_shade"].modifiers.new("t", "SOLIDIFY").thickness = .004
# the cat, curled asleep on the rug between the chair and the hearth (hover: tail flicks, head lifts)
cat = empty("cat", (-.15, -.3, .012), "hover")
cat.rotation_euler = (0, 0, math.radians(30))
cb = ball("cat_body", .16, (0, 0, .085), (1.0, .72, .55), "hover", 24)
cb.parent = cat
chd = empty("cat_head", (.13, .07, .08), "hover", cat)                          # origin at the neck
hb = ball("cat_head_ball", .058, (0, 0, .0), (1, .92, .85), "hover", 18)
hb.parent = chd
hb.location = (.035, .02, .0)
for s in (-1, 1):
    c = cyl(f"cat_ear_{'lr'[s > 0]}", .022, (0, 0, 0), (0, 0, .035), 6, "hover", r2=.002)
    c.parent = chd
    c.location = (.03, .02 + s * .03, .04)
    c.rotation_quaternion = Quaternion((1, 0, 0), s * .35)
ball("cat_muzzle", .022, (.085, .025, -.01), (1, 1, .8), "hover", 12).parent = chd
for s in (-1, 1):
    ball(f"cat_paw_{'lr'[s > 0]}", .025, (.12 + .02 * s, -.02 + .05 * s, .02), (1.6, .9, .6), "hover", 12).parent = cat
tail = empty("cat_tail", (-.15, -.02, .04), "hover", cat)                      # origin at its root
tc = curve("cat_tail_curve", [(0, 0, 0), (-.03, -.1, -.01), (.06, -.18, -.015), (.18, -.15, -.02), (.24, -.08, -.02)], .018, "hover", 10)
tc.parent = tail
tc.data.bevel_factor_mapping_end = "SPLINE"
# the stand-in above stays only as the page's hover node (exported in GLB=1); the renders show the real cat: console 15's
# rigged cat (models/study_cat.glb, already placed at this spot), in its 'wake' action's first frame, which is exactly
# where the page's live cat starts when it wakes, baked to a static mesh
CAT_STANDIN = {o.name for o in [cat] + list(cat.children_recursive)}
_before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(ROOT / "study_cat.glb"))
_imp = [o for o in bpy.data.objects if o not in _before]
_rig = next(o for o in _imp if o.type == "ARMATURE")
_wake = next(a for a in bpy.data.actions if a.name.split("_")[0] == "wake" or a.name.startswith("wake"))
_rig.animation_data_create()
_rig.animation_data.action = _wake
if getattr(_rig.animation_data, "action_slot", None) is None and getattr(_wake, "slots", None):
    _rig.animation_data.action_slot = _wake.slots[0]
bpy.context.scene.frame_set(int(round(_wake.frame_range[0])))
bpy.context.view_layer.update()
_dg = bpy.context.evaluated_depsgraph_get()
_cm = next(o for o in _imp if o.type == "MESH")
_me = bpy.data.meshes.new_from_object(_cm.evaluated_get(_dg), preserve_all_data_layers=False, depsgraph=_dg)
cat_real = bpy.data.objects.new("cat_real", _me)
bpy.context.scene.collection.objects.link(cat_real)
cat_real.matrix_world = _cm.matrix_world.copy()
cat_real["tag"] = "hover"
_wake_name = _wake.name
for o in _imp:
    bpy.data.objects.remove(o, do_unlink=True)
for a in [a for a in bpy.data.actions if a.users == 0]:
    bpy.data.actions.remove(a)
bpy.context.scene.frame_set(1)
_cz = [cat_real.matrix_world @ v.co for v in _me.vertices]
print("CAT_REAL", len(_me.vertices), "verts, action", _wake_name, "bbox",
      tuple(round(min(p[i] for p in _cz), 3) for i in range(3)), tuple(round(max(p[i] for p in _cz), 3) for i in range(3)))
# the globe on its stand by the bookcase
gl = Vector((2.25, -1.25, 0))
for i in range(3):
    a = 2 * math.pi * i / 3 + .3
    cyl(f"globe_leg_{i}", .014, gl + Vector((.22 * math.cos(a), .22 * math.sin(a), 0)), gl + Vector((.06 * math.cos(a), .06 * math.sin(a), .6)), 8, "fireside")
lathe("globe_cup", [(0, 0), (.03, 0), (.06, .02), (.06, .03), (0, .03)], gl + Vector((0, 0, .6)), gl + Vector((0, 0, 1.6)), 16, "fireside")
ball("globe", .155, gl + Vector((0, 0, .8)), (1, 1, 1), "fireside", 32)
gm = lathe("globe_meridian", [(.165, -.01), (.172, -.01), (.172, .01), (.165, .01)], gl + Vector((0, 0, .8)), gl + Vector((0, 1, .8 + math.tan(math.radians(23.4)))), 40, "fireside")
# the blanket chest under the south window, with books and a hat on it
cube("chest", -1.95, Y0 + .02, 0, -.95, Y0 + .5, .46, "fireside")
cube("chest_lid", -1.97, Y0 + .0, .46, -.93, Y0 + .52, .5, "fireside")
cube("chest_plinth", -1.97, Y0 + .0, 0, -.93, Y0 + .52, .06, "fireside")
for i in range(3):
    book(f"chest_book_{i}", .04, .28, .2, (-1.25, Y0 + .26, .5 + .04 * i + .02), (0, 0, .2 * i - .3 + math.pi / 2), "fireside", lying=True)   # noqa: F821
lathe("hat", [(0, 0), (.17, 0), (.17, .008), (.09, .012), (.085, .1), (.07, .12), (0, .125)],
      (-1.7, Y0 + .27, .5), (-1.7, Y0 + .27, 1.5), 24, "fireside")
# a wastebasket by the desk with crumpled sheets
wb = Vector((D["x1"] + .12, -.15, 0))
lathe("wastebasket", [(0, 0), (.12, 0), (.15, .32), (.145, .32), (.115, .005), (0, .005)], wb, wb + Vector((0, 0, 1)), 20, "desk", cap=False)
for i in range(4):
    ball(f"crumpled_{i}", .035, wb + Vector((rng.uniform(-.06, .06), rng.uniform(-.06, .06), .29 + .02 * i)), (1, .9, .8), "desk", 8)
ball("crumpled_floor", .035, wb + Vector((.22, -.12, .03)), (1, .9, .8), "desk", 8)

# a footstool before the armchair and a low tea table on the rug
lathe("footstool", [(0, 0), (.2, 0), (.2, .02), (.23, .06), (.23, .3), (.2, .34), (0, .35)], (.62, -.05, 0), (.62, -.05, 1), 24, "fireside")
tt = Vector((.2, .5, 0))
cube("tea_table_top", tt.x - .4, tt.y - .25, .42, tt.x + .4, tt.y + .25, .45, "fireside")
for i, (x, y_) in enumerate(((-.35, -.2), (.35, -.2), (-.35, .2), (.35, .2))):
    cyl(f"tea_table_leg_{i}", .018, (tt.x + x, tt.y + y_, 0), (tt.x + x, tt.y + y_, .42), 8, "fireside")
cube("tea_tray", tt.x - .22, tt.y - .15, .45, tt.x + .12, tt.y + .12, .465, "fireside")
lathe("teapot", [(0, 0), (.05, 0), (.07, .05), (.065, .1), (.03, .12), (.035, .14), (0, .15)], tt + Vector((-.1, 0, .465)), tt + Vector((-.1, 0, 1.465)), 18, "fireside")
cyl("teapot_spout", .01, tt + Vector((-.04, 0, .5)), tt + Vector((.02, .0, .58)), 8, "fireside", r2=.006)
lathe("tea_cup", [(0, 0), (.025, 0), (.035, .055), (.032, .055), (.024, .005), (0, .005)], tt + Vector((.04, .05, .465)), tt + Vector((.04, .05, 1.465)), 14, "fireside", cap=False)
for i in range(2):
    book(f"tea_table_book_{i}", .03, .3, .22, tt + Vector((.25, .0, .45 + .03 * i + .015)), (0, 0, .3 - .5 * i + math.pi / 2), "fireside", lying=True)   # noqa: F821
# a pile of manuscripts on the floor by the settee: boxes and tied bundles of typescript
for i in range(4):
    b = cube(f"manuscript_box_{i}", -.16, -.12, 0, .16, .12, .09, "books")
    b.location, b.rotation_euler = (-1.25 + rng.uniform(-.02, .02), .62, i * .09), (0, 0, rng.uniform(-.25, .25))
for i in range(3):
    b = cube(f"manuscript_bundle_{i}", -.11, -.14, 0, .11, .14, .05, "books")
    b.location, b.rotation_euler = (-.88 + .05 * i, .5 + .12 * i, .0 + .05 * (i == 2) * 0), (0, 0, rng.uniform(-.6, .6))
    cube(f"manuscript_string_{i}", -.112, -.006, -.001, .112, .006, .052, "books").parent = b
# the pipe stand on the side table: a turned base, a rack, three pipes
ps = Vector((1.42, -.62, .63))
lathe("pipe_stand_base", [(0, 0), (.06, 0), (.06, .015), (0, .015)], ps, ps + Vector((0, 0, 1)), 18, "fireside")
cyl("pipe_stand_post", .008, ps, ps + Vector((0, 0, .11)), 8, "fireside")
lathe("pipe_stand_rack", [(0, .09), (.05, .09), (.05, .1), (0, .1)], ps, ps + Vector((0, 0, 1)), 18, "fireside")
for i in range(3):
    a = 2 * math.pi * i / 3
    bowl = ps + Vector((.045 * math.cos(a), .045 * math.sin(a), .015))
    lathe(f"stand_pipe_bowl_{i}", [(0, 0), (.014, 0), (.016, .04), (0, .04)], bowl, bowl + Vector((0, 0, 1)), 10, "fireside")
    cyl(f"stand_pipe_stem_{i}", .004, bowl + Vector((0, 0, .02)), bowl + Vector((.01 * math.cos(a), .01 * math.sin(a), .14)), 6, "fireside")
# his overcoat on a hook on the south wall, west of the window, the hat's brother on the peg above
cyl("coat_hook", .012, (-2.42, Y0, 1.78), (-2.42, Y0 + .1, 1.8), 8, "fireside")
coat = lathe("coat", [(0, 0), (.25, 0), (.24, .2), (.2, .45), (.19, .62), (.21, .7), (.12, .78), (0, .79)],
             (-2.42, Y0 + .13, .95), (-2.42, Y0 + .13, 1.95), 24, "fireside")
coat.scale = (1, .38, 1)
cyl("coat_collar", .1, (-2.42, Y0 + .1, 1.72), (-2.42, Y0 + .1, 1.82), 12, "fireside", r2=.04)
for s_ in (-1, 1):
    cyl(f"coat_sleeve_{'lr'[s_ > 0]}", .055, (-2.42 + s_ * .19, Y0 + .14, 1.62), (-2.42 + s_ * .23, Y0 + .17, 1.05), 10, "fireside", r2=.045)
cyl("scarf", .03, (-2.38, Y0 + .17, 1.7), (-2.34, Y0 + .2, 1.0), 8, "fireside")
# more of his weird paintings, framed: west wall south of the desk window, west wall north of the radiator window
for i, (y_, z, w, h_) in enumerate(((-1.93, 1.62, .42, .55), (1.98, 1.72, .34, .44), (1.98, 1.2, .3, .24))):
    e = empty(f"west_painting_{i}", (X0, y_, z), "art")
    e.rotation_euler = (0, 0, math.radians(90))
    frame(f"west_painting_{i}_f", e, w, h_, .035, .04, "art")
for i, (x, z, w, h_) in enumerate(((-.4, 2.25, .5, .3),)):
    e = empty(f"south_painting_{i}", (x, Y0, z), "art")
    e.rotation_euler = (0, 0, math.radians(180))
    frame(f"south_painting_{i}_f", e, w, h_, .035, .04, "art")

# ------------------------------------------------------------------ outside: the brow of College Hill, the garden, the roofs of the lower town
cube("ground_near", X0 - WT - 4.62, -400, GROUND - .2, 400, 400, GROUND, "ext")    # the brow: west of the garden wall the hill drops to the town
cube("brow_retaining_wall", X0 - WT - 4.62, -60, GROUND - 6.4, X0 - WT - 4.3, 60, GROUND + .02, "ext")
cube("brow_slope", X0 - WT - 10.0, -400, GROUND - 6.2, X0 - WT - 4.62, 400, GROUND - 6.0, "ext")
cube("garden_wall_w", X0 - WT - 4.5, -14, GROUND, X0 - WT - 4.3, 14, GROUND + 1.4, "ext")
cube("garden_wall_s", X0 - WT - 4.5, Y0 - WT - 5.5, GROUND, 14, Y0 - WT - 5.3, GROUND + 1.4, "ext")
for i in range(9):                                                   # garden trees, bare in winter: trunk and a crown of clay
    tx, ty = rng.uniform(-8.5, -7), rng.uniform(-6.5, 8)
    if i < 4:
        tx, ty = rng.uniform(-4, 6), rng.uniform(-9, -7.5)
    th = rng.uniform(4.0, 5.5)
    cyl(f"tree_trunk_{i}", .13, (tx, ty, GROUND), (tx, ty, GROUND + th * .55), 8, "ext", r2=.09)
    for j in range(5):                                               # bare winter limbs
        a_ = 2 * math.pi * j / 5 + rng.uniform(-.4, .4)
        z0 = GROUND + th * rng.uniform(.4, .55)
        tip = (tx + 1.3 * math.cos(a_), ty + 1.3 * math.sin(a_), GROUND + th * rng.uniform(.85, 1.0))
        cyl(f"tree_limb_{i}_{j}", .06, (tx, ty, z0), tip, 6, "ext", r2=.015)


def house(name, x, y, z, w, d, h, rot):
    e = empty(name, (x, y, z), "ext")
    e.rotation_euler = (0, 0, rot)
    lbox(f"{name}_walls", e, -w / 2, -d / 2, 0, w / 2, d / 2, h, "ext")
    me_ = bpy.data.meshes.new(f"{name}_roof")
    rh = d * .38
    vs_ = [(-w / 2 - .2, -d / 2 - .25, h), (w / 2 + .2, -d / 2 - .25, h), (w / 2 + .2, d / 2 + .25, h),
           (-w / 2 - .2, d / 2 + .25, h), (-w / 2 - .2, 0, h + rh), (w / 2 + .2, 0, h + rh)]
    me_.from_pydata(vs_, [], [(0, 1, 5, 4), (2, 3, 4, 5), (0, 4, 3), (1, 2, 5), (0, 3, 2, 1)])
    r_ = link(bpy.data.objects.new(f"{name}_roof", me_), "ext")
    r_.parent = e
    cyl(f"{name}_chimney", .3, (w * .3, 0, h), (w * .3, 0, h + rh + .8), 4, "ext").parent = e


# the hill drops away west and south-west: three terraces of roofs, lower and lower
k = 0
for band, (dx, gz) in enumerate(((10, -6), (22, -11), (38, -17))):
    cube(f"terrace_{band}", -400, -400, GROUND + gz - .2, X0 - dx + 4, 400, GROUND + gz, "ext")
    for j in range(30):
        x = X0 - dx - rng.uniform(0, 12)
        y_ = rng.uniform(-40, 40)
        house(f"town_house_{k}", x, y_, GROUND + gz, rng.uniform(6, 9), rng.uniform(7, 10), rng.uniform(5, 8), rng.choice((0, math.pi / 2)) + rng.uniform(-.1, .1))
        k += 1
# neighbours on the brow to the south, beyond the garden wall
for j in range(6):
    house(f"brow_house_{j}", rng.uniform(-6, 18), Y0 - WT - 12 - rng.uniform(0, 8), GROUND, rng.uniform(7, 10), rng.uniform(8, 10), rng.uniform(6, 8.5), rng.uniform(-.1, .1))

for j in range(12):
    if j < 6:
        house(f"neighbour_n_{j}", rng_far.uniform(-10, 22), HY1 + 28 + rng_far.uniform(0, 6), GROUND, rng_far.uniform(7, 10), rng_far.uniform(8, 10), rng_far.uniform(6, 8.5), rng_far.uniform(-.1, .1))
    else:
        house(f"neighbour_e_{j}", HX1 + 31 + rng_far.uniform(0, 6), rng_far.uniform(-14, 18), GROUND, rng_far.uniform(7, 10), rng_far.uniform(8, 10), rng_far.uniform(6, 8.5), math.pi / 2 + rng_far.uniform(-.1, .1))
rng_fh = random.Random(1888)
LOW = GROUND - 6                                                     # the valley floor as the window sees it (the first terrace runs on west)
FH = Vector((-372.0, -40.0, LOW))
FHS = (160.0, 120.0, 14.0)
ball("fed_hill", 1.0, FH, FHS, "ext", 64)


def fh_z(x, y):
    u = ((x - FH.x) / FHS[0]) ** 2 + ((y - FH.y) / FHS[1]) ** 2
    return LOW + FHS[2] * math.sqrt(max(0.0, 1 - u))


for j in range(260):                                                 # the lower town, out to the foot of the hill
    x = rng_fh.uniform(-345, -50)
    y_ = rng_fh.uniform(-160, 90) * (.4 + .6 * (-x / 345))
    if ((x - FH.x) / FHS[0]) ** 2 + ((y_ - FH.y) / FHS[1]) ** 2 < 1.05:
        continue
    house(f"town_far_{j}", x, y_, LOW, rng_fh.uniform(7, 11), rng_fh.uniform(8, 12), rng_fh.uniform(6, 10), rng_fh.uniform(0, math.pi))
for j in range(90):                                                  # Federal Hill's houses, close-packed up its slope
    a_ = rng_fh.uniform(0, 2 * math.pi)
    r_ = rng_fh.uniform(.15, .95)
    x = FH.x + FHS[0] * r_ * math.cos(a_)
    y_ = FH.y + FHS[1] * r_ * math.sin(a_)
    if abs(x - (-352)) < 40 and abs(y_ - (-40)) < 32:
        continue
    house(f"fed_house_{j}", x, y_, fh_z(x, y_) - .5, rng_fh.uniform(7, 10), rng_fh.uniform(8, 11), rng_fh.uniform(6, 9), rng_fh.uniform(0, math.pi))
# the church: the church scene's own model (models/church.glb: the church, its plateau, fence and dead trees), on the
# crest of Federal Hill, its facade and tower to the east (towards this window), scaled to sit in the glasses' field
CB = Vector((-352.0, -40.0, 3.0))
_before = set(bpy.data.objects)
bpy.ops.import_scene.gltf(filepath=str(ROOT / "church.glb"))
KEEP = ("aisle", "cler", "belfry", "facade", "tower", "wall", "foundation", "portal", "great", "lucarne", "shutter", "spire",
        "nave", "apse", "corner", "retaining", "fence", "plateau", "dead", "bush", "gate", "door", "cellar")
_root = bpy.data.objects.new("church_root", None)
sc.collection.objects.link(_root)
_root["tag"] = "ext"
for o in [o for o in bpy.data.objects if o not in _before and o is not _root]:
    base_ = o.name.split("_")[0].split(".")[0]
    far_ = o.type == "MESH" and any(abs((o.matrix_world @ Vector(c))[i]) > 70 for c in o.bound_box for i in (0, 1))
    if base_ not in KEEP or far_ or o.type not in ("MESH", "EMPTY"):
        bpy.data.objects.remove(o, do_unlink=True)
        continue
    for cl in list(o.users_collection):
        cl.objects.unlink(o)
    sc.collection.objects.link(o)
    o["tag"] = "ext"
    if o.parent is None:
        mw = o.matrix_world.copy()
        o.parent = _root
        o.matrix_world = mw
    o.name = ("fed_hill_" if base_ == "plateau" else "church_") + o.name
_root.location = CB
_root.scale = (CHURCH_SCALE,) * 3
bpy.context.view_layer.update()
print("CHURCH", tuple(round(v, 1) for v in CB), "aim", tuple(CHURCH_AIM))
exec(compile((SRC_DIR / "study_outside.py").read_text(encoding="utf8"), "study_outside", "exec"))
if os.environ.get("HOUSES", "1") == "1":                            # the modelled neighbours, stone walls and portico (study_houses.py)
    exec(compile((SRC_DIR / "study_houses.py").read_text(encoding="utf8"), "study_houses", "exec"))
exec(compile((SRC_DIR / "study_outside2.py").read_text(encoding="utf8"), "study_outside2", "exec"))
# ------------------------------------------------------------------ the view out: a clay picture of the lower town, Federal Hill and the church,
# set up behind each window square to the camera ray, and seen only through the glass (Light Path: transparent depth > 0)
CAM_FWD = fwd
TARGET = Vector((-.5, -.45, 1.0))                                   # the room's middle, a little up: the room fills the frame
DIST = float(os.environ.get("DIST", 14.0))
CAM_POS = TARGET - fwd * DIST
BACKDROP_MAT = {}


def gated(name, emit=None, colour=(.46, .46, .46)):
    if name in BACKDROP_MAT:
        return BACKDROP_MAT[name]
    mt = bpy.data.materials.new(name)
    mt.use_nodes = True
    nt = mt.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputMaterial")
    lp = nt.nodes.new("ShaderNodeLightPath")
    gt = nt.nodes.new("ShaderNodeMath")
    gt.operation = "GREATER_THAN"
    gt.inputs[1].default_value = .5
    nt.links.new(lp.outputs["Transparent Depth"], gt.inputs[0])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    if emit:
        sh = nt.nodes.new("ShaderNodeEmission")
        sh.inputs["Color"].default_value = (*colour, 1)
        sh.inputs["Strength"].default_value = emit
    else:
        sh = nt.nodes.new("ShaderNodeBsdfPrincipled")
        sh.inputs["Base Color"].default_value = (*colour, 1)
        sh.inputs["Roughness"].default_value = .8
    mx = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(gt.outputs[0], mx.inputs[0])
    nt.links.new(tr.outputs[0], mx.inputs[1])
    nt.links.new(sh.outputs[0], mx.inputs[2])
    nt.links.new(mx.outputs[0], out.inputs[0])
    BACKDROP_MAT[name] = mt
    return mt


def poly(name, parent, pts, w0, w1, mat):
    """A flat silhouette in the card's (u, v) plane, extruded from w0 to w1 towards the camera."""
    me_ = bpy.data.meshes.new(name)
    bm_ = bmesh.new()
    a_ = [bm_.verts.new((u, v, w0)) for u, v in pts]
    b_ = [bm_.verts.new((u, v, w1)) for u, v in pts]
    bm_.faces.new(a_[::-1])
    bm_.faces.new(b_)
    n_ = len(pts)
    for i in range(n_):
        j = (i + 1) % n_
        bm_.faces.new((a_[i], a_[j], b_[j], b_[i]))
    bm_.normal_update()
    bm_.to_mesh(me_)
    bm_.free()
    ob_ = bpy.data.objects.new(name, me_)
    sc.collection.objects.link(ob_)
    ob_["tag"] = "view"
    ob_.data.materials.append(mat)
    ob_.parent = parent
    ob_.visible_shadow = False
    return ob_


def view_card(name, window_centre, inward):
    """inward: the wall's unit normal into the room. The card sits 1.3 m outside the outer face, on the camera ray."""
    g_ = Vector(window_centre) - inward * (WT - .136)                 # the glass
    ray = (g_ - CAM_POS).normalized()
    t = (WT + 1.3) / abs(ray.dot(inward))
    c = g_ + ray * t                                                     # on the camera's ray through the middle of the pane
    e = empty(name, c, "view")
    wv = -CAM_FWD
    uu = Vector((0, 0, 1)).cross(wv).normalized()
    vv = wv.cross(uu).normalized()
    e.rotation_mode = "QUATERNION"
    e.rotation_quaternion = Matrix((uu, vv, wv)).transposed().to_quaternion()
    S = 1.35
    sky, sunm, land = gated("view_sky", .95, (1, .9, .78)), gated("view_sun", 8, (1, .88, .66)), gated("view_land", None, (.13, .13, .13))
    poly(f"{name}_sky", e, [(-S, -S), (S, -S), (S, S), (-S, S)], -.01, 0, sky)
    sun_u, sun_v = -.14, .14
    sun_pts = [(sun_u + .1 * math.cos(2 * math.pi * i / 24), sun_v + .1 * math.sin(2 * math.pi * i / 24)) for i in range(24)]
    poly(f"{name}_sun", e, sun_pts, 0, .004, sunm)
    hill = [(-S, -.08), (-.9, -.04), (-.5, .02), (-.25, .05), (0, .04), (.35, -.01), (.8, -.06), (S, -.08), (S, -S), (-S, -S)]
    poly(f"{name}_hill", e, hill, .006, .02, land)
    cu_, cb_, k = -.08, .03, 1.0                                    # the church on the crest, the steeple over the sun
    P_ = lambda pts: [(cu_ + k * a, cb_ + k * b) for a, b in pts]
    poly(f"{name}_church_nave", e, P_([(.0, 0), (.24, 0), (.24, .1), (.12, .17), (.0, .1)]), .02, .03, land)
    poly(f"{name}_church_tower", e, P_([(-.07, 0), (.0, 0), (.0, .24), (-.07, .24)]), .02, .034, land)
    poly(f"{name}_church_belfry", e, P_([(-.075, .24), (.005, .24), (-.005, .285), (-.065, .285)]), .02, .036, land)
    poly(f"{name}_church_steeple", e, P_([(-.065, .285), (-.005, .285), (-.035, .7)]), .02, .036, land)
    for i, du in enumerate((.04, .12, .2)):
        poly(f"{name}_church_buttress_{i}", e, P_([(du - .007, 0), (du + .007, 0), (du + .007, .08), (du - .007, .1)]), .02, .033, land)
    rr = random.Random(sum(map(ord, name)))
    for row, (vb, hgt, wid, w0) in enumerate(((-.14, .06, .06, .03), (-.28, .09, .09, .045), (-.48, .13, .13, .06),
                                              (-.75, .19, .19, .075), (-1.1, .27, .27, .09))):
        u = -S - rr.uniform(0, wid)
        k_ = 0
        while u < S:
            w_ = wid * rr.uniform(.8, 1.4)
            h_ = hgt * rr.uniform(.7, 1.1)
            ridge = h_ * rr.uniform(.35, .55)
            pts = [(u, vb - .5), (u + w_, vb - .5), (u + w_, vb + h_), (u + w_ / 2, vb + h_ + ridge), (u, vb + h_)]
            if rr.random() < .5:
                pts = [(u, vb - .5), (u + w_, vb - .5), (u + w_, vb + h_ + ridge * .4), (u, vb + h_ + ridge * .4)]
            poly(f"{name}_roof_{row}_{k_}", e, pts, w0, w0 + .012, land)
            if rr.random() < .6:
                cx_ = u + w_ * rr.uniform(.2, .8)
                poly(f"{name}_chimney_{row}_{k_}", e, [(cx_, vb + h_), (cx_ + wid * .08, vb + h_), (cx_ + wid * .08, vb + h_ + ridge * 1.2), (cx_, vb + h_ + ridge * 1.2)], w0, w0 + .012, land)
            u += w_ + rr.uniform(-.01, .02)
            k_ += 1
    return e


for c in WIN_W:
    view_card(f"view_w{WIN_W.index(c)}", (X0, c, (SILL + HEAD) / 2), Vector((1, 0, 0)))
for c in WIN_S:
    view_card(f"view_s{WIN_S.index(c)}", (c, Y0, (SILL + HEAD) / 2), Vector((0, 1, 0)))
GLASS = bpy.data.materials.new("glass")
GLASS.use_nodes = True
GLASS.node_tree.nodes.clear()
_o = GLASS.node_tree.nodes.new("ShaderNodeOutputMaterial")
_t = GLASS.node_tree.nodes.new("ShaderNodeBsdfTransparent")
GLASS.node_tree.links.new(_t.outputs[0], _o.inputs[0])
for o in bpy.data.objects:
    if o.get("tag") == "glass":
        o.data.materials[0] = GLASS
        o.visible_shadow = False

# ------------------------------------------------------------------ render setup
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
sc.cycles.samples = int(os.environ.get("SAMPLES", 128))
sc.render.resolution_percentage = int(os.environ.get("PCT", 100))          # PCT: a smaller test render
sc.cycles.use_denoising = True
sc.view_settings.view_transform = "AgX"
sc.cycles.transparent_max_bounces = 16
world = bpy.data.worlds.new("w")
sc.world = world
world.use_nodes = True
bg = world.node_tree.nodes["Background"]
bg.inputs["Color"].default_value = (.36, .36, .37, 1)
bg.inputs["Strength"].default_value = .7
# the sunset: low in the west-south-west, in through the windows
SUN_AZ, SUN_EL = math.radians(float(os.environ.get("SUN_AZ", 238))), math.radians(float(os.environ.get("SUN_EL", 20)))
sun_pos = Vector((math.sin(SUN_AZ) * math.cos(SUN_EL), math.cos(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_EL)))
sd = bpy.data.lights.new("sunset", "SUN")
sd.energy, sd.angle = 4.5, math.radians(1.2)
sun = bpy.data.objects.new("sunset", sd)
sun.rotation_euler = (-sun_pos).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(sun)
fd = bpy.data.lights.new("fill", "SUN")
fd.energy, fd.angle = .5, math.radians(40)
fill = bpy.data.objects.new("fill", fd)
fill.rotation_euler = Vector((-.4, -.6, -1)).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(fill)
for o in bpy.data.objects:                                          # the town never shades the room
    if o.get("tag") == "ext" and not o.name.startswith("house_"):
        o.visible_shadow = False
for o in [o for o in bpy.data.objects if o.name.startswith("rug_border_")]:
    bpy.data.objects.remove(o, do_unlink=True)                       # the rug's border is in its weave now
RUG_M = m_rug("rug_field")                                          # noqa: F821
RUG_B = RUG_M
exec(compile((SRC_DIR / "study_beauty.py").read_text(encoding="utf8"), "study_beauty", "exec"))
if os.environ.get("RAYTEST"):
    dg_ = bpy.context.evaluated_depsgraph_get()
    _rot = fwd.to_track_quat("-Z", "Y")
    _fp = Vector((15.669256, 16.423681, 16.321613))
    _t = math.tan(math.radians(21.2) / 2)
    for (u_, v_) in [(-.9, .9), (-.7, .8), (-.95, .5), (-.6, .95), (.4, .9), (.7, .8), (.9, .5), (.6, .6), (-.9, 0)]:
        d_ = _rot @ Vector((u_ * _t * 16 / 9, v_ * _t, -1)).normalized()
        hit_, loc_, nrm_, idx_, ob_, mx_ = sc.ray_cast(dg_, _fp, d_)
        print("PICK", (u_, v_), ob_.name if ob_ else None, ob_.data.materials[0].name if ob_ and ob_.type == "MESH" and ob_.data.materials else None, tuple(round(v, 1) for v in loc_))
    raise SystemExit

# ------------------------------------------------------------------ cameras
W, Hh = 2560, 1440
FOV_Y = math.radians(21.2)
WIDE_POS = TARGET - fwd * DIST
CLOSE_FIT = .92                                                     # the eyecup's outer ring fills 92 % of the frame height
CLOSE_DIST = (2 * G.CUP_R) / CLOSE_FIT / (2 * math.tan(FOV_Y / 2))
CLOSE_POS = EYE - LOOK * CLOSE_DIST
CLOSE_ROT = LOOK.to_track_quat("-Z", "Y")
ROT = fwd.to_track_quat("-Z", "Y")
FAR_POS = Vector((6.042576, 6.989348, 8.039291))                    # the page's resting camera (owner: "zoomed in more by default", then "if u already did do more"): on its close->wide line at 0.88x the wide camera's distance from the eyepiece


def make_cam(pos, fov_y=FOV_Y, ortho=None, w=W, h=Hh, rot=ROT, near=.005):
    sc.render.resolution_x, sc.render.resolution_y = w, h
    cd = bpy.data.cameras.new("cam")
    if ortho:
        cd.type, cd.ortho_scale = "ORTHO", ortho
    else:
        cd.sensor_fit, cd.angle_y = "VERTICAL", fov_y
    cd.clip_start, cd.clip_end = near, 1000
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
    views = [o for o in bpy.data.objects if o.get("tag") == "view" and not o.hide_render]
    for o in views:
        o.hide_render = True
    st_ = (sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.filter_width, sc.view_settings.view_transform,
           tuple(bg.inputs["Color"].default_value))
    sc.cycles.samples, sc.cycles.use_denoising, sc.cycles.filter_width = 1, False, .01
    sc.view_settings.view_transform = "Standard"
    bg.inputs["Color"].default_value = (0, 0, 0, 1)
    _bgs = bg.inputs["Strength"].default_value
    bg.inputs["Strength"].default_value = 0.0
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
    bg.inputs["Strength"].default_value = _bgs
    sc.view_layers[0].material_override = None
    for o in views:
        o.hide_render = False
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "8"
    return a


def passes_and_json(k, cam, focus_pt, note):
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
    voids = int((~hit).sum())
    cvi = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))       # Blender Z-up -> three.js Y-up
    mt = cvi @ cam.matrix_world
    hy = math.tan(FOV_Y / 2)
    Wr, Hr = sc.render.resolution_x, sc.render.resolution_y
    hx = hy * Wr / Hr
    Pn = [0.0] * 16
    Pn[0], Pn[5] = 1 / hx, 1 / hy
    Pn[10], Pn[11], Pn[14] = -(far + near) / (far - near), -1, -2 * far * near / (far - near)
    qn = mt.to_quaternion()
    j = {"position": list(mt.translation), "quaternion": [qn.x, qn.y, qn.z, qn.w], "fov": math.degrees(FOV_Y),
         "aspect": Wr / Hr, "near": near, "far": far, "view": None, "projectionMatrix": Pn,
         "matrixWorld": [mt[r][c] for c in range(4) for r in range(4)], "width": Wr, "height": Hr,
         "depthRange": [near, far], "focus": [round(v) for v in proj(cam, focus_pt)], "core": [0, 0, Wr, Hr],
         "note": note, "shiftSign": "three"}
    (OUT / f"{k}_camera.json").write_text(json.dumps(j))
    return near, far, voids


def hide_for(view, nocat=False):
    for o in bpy.data.objects:
        o.hide_render = o.name in CAT_STANDIN or (nocat and o.name == "cat_real")
    if view == "side":                                               # from the east, the town and the near floor go
        for o in bpy.data.objects:
            if o.get("tag") in ("ext", "view") or o.name.startswith("board_") or o.name == "floor_slab":
                o.hide_render = True
    if view in ("top", "far", "close", "church", "fire", "check"):             # the view cards only work square-on from the wide camera
        for o in bpy.data.objects:
            if o.get("tag") == "view":
                o.hide_render = True


PTS = {
    "w_y0": (X0, Y0, 0), "w_y1": (X0, Y1, 0), "s_x0": (X0, Y0, 0), "s_x1": (X1, Y0, 0),
    "nw_floor": (X0, Y1, 0), "nw_ceil": (X0, Y1, H),
    "desk_h0": (D["x1"], D["y1"], 0), "desk_h1": (D["x1"], D["y1"], dz),
    "desk_w0": (D["x1"], D["y0"], dz), "desk_w1": (D["x1"], D["y1"], dz),
    "win_y0": (X0, WIN_W[1] - WW / 2, SILL), "win_y1": (X0, WIN_W[1] + WW / 2, SILL),
    "win_z0": (X0, WIN_W[1] + WW / 2, SILL), "win_z1": (X0, WIN_W[1] + WW / 2, HEAD),
    "sill0": (X0, WIN_W[1] + WW / 2 + .15, 0), "sill1": (X0, WIN_W[1] + WW / 2 + .15, SILL),
    "clock0": (X0 + .28, .2 + .25, 0), "clock1": (X0 + .28, .2 + .25, 2.17),
    "mantel0": (CH1 + .06, by + .12, 0), "mantel1": (CH1 + .06, by + .12, 1.23),
    "book0": (bx1, byf, 0), "book1": (bx1, byf, BK["h"] + .06),
    "easel1": (X0 + 1.05, 1.28, 1.95), "easel0": (X0 + 1.05, 1.28, 0),
    "person0": (1.2, -.05, 0), "person1": (1.2, -.05, 1.75),
    "eye": tuple(EYE), "cat": tuple(cat.location), "pendulum": tuple(pend.matrix_world.translation),
    "page": tuple(pg.location), "chain": tuple(chain.location), "pipe": tuple(pipe.location),
    "fg_a": tuple(fg.matrix_world @ Vector((-OBJ / 2 - .022, -.012, 0))), "fg_b": tuple(fg.matrix_world @ Vector((OBJ / 2 + .022, -.012, 0))),
}
stats = {"units": "metres", "room_inside_m": [X1 - X0, Y1 - Y0, H], "outer_wall_m": WT,
         "window_m": {"w": WW, "h": HEAD - SILL, "sill": SILL, "panes": "12 over 12", "west": len(WIN_W), "south": len(WIN_S)},
         "desk_m": [round(D["x1"] - D["x0"], 3), round(D["y1"] - D["y0"], 3), dz],
         "field_glasses": {"eyepiece_m": [round(c, 4) for c in EYE], "ipd_m": IPD, "objective_spacing_m": OBJ,
                           "length_m": .142, "eyecup_d_m": .033, "axis_up_deg": round(math.degrees(CAM_EL), 1)},
         "camera": {"fov_y_deg": math.degrees(FOV_Y), "elev_deg": math.degrees(CAM_EL), "az_deg": math.degrees(CAM_AZ),
                    "wide_dist_m": DIST, "close_dist_m": round(CLOSE_DIST, 4), "zoom_ratio": round(DIST / CLOSE_DIST, 1)},
         "sun": {"az_deg": math.degrees(SUN_AZ), "elev_deg": math.degrees(SUN_EL)}, "proj": {}, "passes": {}}

VIEWS = {
    "wide": dict(pos=WIDE_POS, **(dict(w=5120, h=2880) if os.environ.get("WIDE2X") == "1" else {})),
    "close": dict(pos=CLOSE_POS, rot=CLOSE_ROT),
    "far": dict(pos=FAR_POS, w=5120, h=2880),
    "church": dict(pos=EYE + LOOK * (G.EYE_Z + .03), rot=CLOSE_ROT, fov=math.radians(7.2), w=1440, h=1440),
    "fire": dict(pos=Vector(((FB0 + FB1) / 2 + .5, Y0 + 2.4, 1.1)), rot=(Vector(((FB0 + FB1) / 2, Y0 + .25, .3)) - Vector(((FB0 + FB1) / 2 + .5, Y0 + 2.4, 1.1))).to_track_quat("-Z", "Y"), fov=math.radians(30), w=1280, h=720),
    "top": dict(pos=Vector((0, 0, 30)), ortho=7.8, rot=Vector((0, 0, -1)).to_track_quat("-Z", "Y"), w=1500, h=1000),
    "side": dict(pos=Vector((30, 0, 1.45)), ortho=7.2, rot=Vector((-1, 0, 0)).to_track_quat("-Z", "Y"), w=1500, h=1000),
}
if os.environ.get("CHECKCAM"):                                        # a look at anything: CHECKCAM="x,y,z;tx,ty,tz;fov_deg" (Blender coords)
    _a, _t, _f = os.environ["CHECKCAM"].split(";")
    _pa, _pt = Vector([float(v) for v in _a.split(",")]), Vector([float(v) for v in _t.split(",")])
    VIEWS["check"] = dict(pos=_pa, rot=(_pt - _pa).to_track_quat("-Z", "Y"), fov=math.radians(float(_f)), w=1600, h=900)
ONLY = os.environ.get("ONLY", "close,wide,far").split(",")
for name in [n_ for n_ in ONLY if n_ in VIEWS]:
    v = VIEWS[name]
    hide_for(name)
    cam = make_cam(v["pos"], fov_y=v.get("fov", FOV_Y), ortho=v.get("ortho"), w=v.get("w", W), h=v.get("h", Hh), rot=v.get("rot", ROT),
                   near=.005 if name == "close" else (.02 if name == "church" else .1))
    stats["proj"][name] = {kk: proj(cam, p) for kk, p in PTS.items()}
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "8"
    sc.render.filepath = str(OUT / (f"{name}_render.png" if name in ("wide", "close", "far", "church", "fire") else f"{name}.png"))   # check -> check.png
    bpy.ops.render.render(write_still=True)
    if name in ("wide", "close", "far"):
        fp = EYE if name == "close" else Vector((D["x1"] - .3, -1.0, dz))
        note = ("study2 render: the diorama camera, NE, 35 deg down; same rotation as close" if name == "wide" else
                "study2 render: the far camera, same rotation, on the line close -> wide at 1.9x (the room about half the frame wide)" if name == "far" else
                "study2 render: the eyepiece camera, behind the left eyepiece, looking west along the field glasses out of the "
                "window at the church (its own rotation: the move out turns from it to the wide camera's)")
        if name in ("wide", "far") and os.environ.get("NOCAT", "1") == "1":
            # the same frame with the cat gone (the page shows it while the live cat is up), rendered only in a box round the
            # cat and its shadow; models/src/study_nocat.py lays that box into the full render, so all else is the same pixels
            from bpy_extras.object_utils import world_to_camera_view
            hide_for(name, nocat=True)
            _c = [cat_real.matrix_world @ Vector(c_) for c_ in cat_real.bound_box]
            _c += [p_ + Vector((dx_, dy_, 0)) for p_ in _c for dx_ in (-.25, .25) for dy_ in (-.25, .25)]
            _uv = [world_to_camera_view(sc, cam, p_) for p_ in _c]
            bx_ = [max(0.0, min(u.x for u in _uv) - .02), min(1.0, max(u.x for u in _uv) + .02),
                   max(0.0, min(u.y for u in _uv) - .03), min(1.0, max(u.y for u in _uv) + .03)]
            sc.render.use_border, sc.render.use_crop_to_border = True, True
            sc.render.border_min_x, sc.render.border_max_x, sc.render.border_min_y, sc.render.border_max_y = bx_
            sc.render.filepath = str(OUT / f"{name}_nocat_patch.png")
            bpy.ops.render.render(write_still=True)
            sc.render.use_border = False
            stats.setdefault("nocat_border", {})[name] = bx_
            (OUT / f"{name}_nocat_border.json").write_text(json.dumps(bx_))
            hide_for(name)
        near, far, voids = passes_and_json(name, cam, fp, note)
        stats["passes"][name] = {"near": near, "far": far, "void_px": voids}
    bpy.data.objects.remove(cam, do_unlink=True)
for o in bpy.data.objects:
    o.hide_render = False

dg = bpy.context.evaluated_depsgraph_get()
tris = 0
for o in bpy.data.objects:
    if o.type in ("MESH", "CURVE") and o.get("tag") != "ext":
        m = o.evaluated_get(dg).to_mesh()
        tris += sum(len(p.vertices) - 2 for p in m.polygons)
stats["room_triangles"] = tris
stats["parts"] = len([o for o in bpy.data.objects if o.type in ("MESH", "CURVE") and o.get("tag") != "ext"])
stats["hover_objects"] = ["cat (cat_head, cat_tail)", "clock_pendulum", "desk_page", "lamp_chain", "pipe (pipe_smoke_origin)"]
stats["wide_pos"], stats["close_pos"] = list(WIDE_POS), list(CLOSE_POS)
if (OUT / "stats.json").exists():                                     # a partial run (ONLY=...) keeps the other views' numbers
    old = json.loads((OUT / "stats.json").read_text())
    for kk in ("proj", "passes"):
        stats[kk] = {**old.get(kk, {}), **stats[kk]}
(OUT / "stats.json").write_text(json.dumps(stats, indent=1))
if os.environ.get("GLB", "0") == "1":
    # the page's projection model: the room, the house and its garden (what the renders' cameras see near), no town, no hill,
    # no view cards or lights; one flat material; node names kept (field_glasses, eyepiece_center, cat, clock, desk_page)
    for o in [o for o in bpy.data.objects if o.type in ("LIGHT", "CAMERA") or o.name == "cat_real"]:
        bpy.data.objects.remove(o, do_unlink=True)                   # the page has the real cat as its own model
    FARN = ("town_far_", "fed_house_", "church_", "fed_hill", "terrace_", "flame_")

    def _parents(o):
        while o.parent:
            o = o.parent
            yield o

    def drop_(o):
        if o.get("tag") == "view" or o.name.startswith(FARN) or "_tw" in o.name:
            return True
        if o.type in ("MESH", "CURVE") and max(o.dimensions) < .06 and not any(p_.name.startswith(("field_glasses", "cat", "clock", "desk_page"))
                                                                    for p_ in [o] + list(_parents(o))):
            return True                                              # too small to carry the painting: it lands on what is under it
        if o.type == "MESH" and o.name not in ("ground_near",):
            bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
            return any(abs(p_.x) > 90 or abs(p_.y) > 90 for p_ in bb)   # the neighbours across the streets stay: the far painting shows them
        return False
    KEEPN = ("field_glasses", "eyepiece_center", "cat", "clock", "desk_page")
    gone = set()
    for o in [o for o in bpy.data.objects if drop_(o)]:
        gone |= {q.name for q in list(o.children_recursive) + [o] if not q.name.startswith(KEEPN)}
    for nm_ in gone:
        q = bpy.data.objects.get(nm_)
        if q is not None:
            bpy.data.objects.remove(q, do_unlink=True)
    gn = bpy.data.objects.get("ground_near")
    if gn:                                                           # the ground cut down to 180 m round the house
        for v in gn.data.vertices:
            v.co.x = max(-90, min(90, v.co.x))
            v.co.y = max(-90, min(90, v.co.y))
    for o in [o for o in bpy.data.objects if o.name.startswith(("out_weeds", "out_print_", "out_icicle", "out_tree_", "gwall_stones_", "house_clapboards", "house_trim__", "house_shutters__")) or any(t_ in o.name for t_ in ("__ntrim", "__nshut", "__nglass", "__nlit", "__ncurt", "__nchim", "__nfound", "__ndoor", "_coping", "house_found__", "house_porch_column_set"))]:
        bpy.data.objects.remove(o, do_unlink=True)                   # in the renders only: too fine to carry the painting (the trees,
        # 19k vertices each, land on the snow behind them: from the resting camera, the far render's own, that is exact)
    for o in bpy.data.objects:
        if o.type in ("MESH", "CURVE"):
            o.data.materials.clear()
            o.data.materials.append(CLAY)
    # everything the page never names is one mesh (it only wears the painting): fewer nodes, far smaller and one draw
    # call; the named pieces (the glasses, the cat, the clock, the desk page) keep their own nodes. Positions stay exact
    # floats (joining bakes each object's transform into its vertices, as the exporter would)
    def _kept(o):
        return any(q.name.startswith(KEEPN) for q in [o] + list(_parents(o)))
    _dg = bpy.context.evaluated_depsgraph_get()
    for o in [o for o in bpy.data.objects if o.type == "CURVE" and not _kept(o)]:
        me_ = bpy.data.meshes.new_from_object(o.evaluated_get(_dg))
        mo = bpy.data.objects.new(o.name + "_m", me_)
        sc.collection.objects.link(mo)
        mo.matrix_world = o.matrix_world.copy()
        bpy.data.objects.remove(o, do_unlink=True)
    _static = [o for o in bpy.data.objects if o.type == "MESH" and not _kept(o)]
    if os.environ.get("GLBSTATS"):
        _grp = {}
        for o in _static:
            g_ = "".join(c for c in o.name.split(".")[0] if not c.isdigit()).rstrip("_")
            _grp[g_] = _grp.get(g_, 0) + len(o.data.vertices)
        for g_, n_ in sorted(_grp.items(), key=lambda t: -t[1])[:25]:
            print("GLBGRP", g_, n_)
        _dg2 = bpy.context.evaluated_depsgraph_get()
        for o in [o for o in bpy.data.objects if o.type == "MESH"]:
            n_ = len(o.evaluated_get(_dg2).data.vertices)
            if n_ > 3000:
                print("GLBBIG", o.name, len(o.data.vertices), "evaluated", n_, "kept" if _kept(o) else "", [m.type for m in o.modifiers])
    for o in _static:
        mw = o.matrix_world.copy()
        o.parent = None
        o.matrix_world = mw
        o.modifiers.clear()                                          # the export never applied them (export_apply=False)
        if o.data.users > 1:
            o.data = o.data.copy()
    bpy.ops.object.select_all(action="DESELECT")
    for o in _static:
        o.select_set(True)
    bpy.context.view_layer.objects.active = _static[0]
    bpy.ops.object.transform_apply(location=True, rotation=True, scale=True)
    bpy.ops.object.join()
    bpy.context.view_layer.objects.active.name = "room"
    for o in [o for o in bpy.data.objects if o.type == "EMPTY" and not _kept(o) and not o.children]:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.ops.export_scene.gltf(filepath=str(ROOT / "study_render.glb"), export_format="GLB", export_apply=False, export_yup=True,
                              export_materials="NONE", export_normals=False, export_texcoords=False, export_vertex_color="NONE")   # positions only: the page needs nothing else
    print("GLB", sum(1 for o in bpy.data.objects if o.type == "MESH"), "meshes")
print("=== STUDY RENDER ===", json.dumps({k: v for k, v in stats.items() if k != "proj"}))
