"""The Starry Wisdom church's open cellar window at sunset, rendered (no painting): the way in's close plate.

Builds the church clay scene (build_church_clay.py, nothing rendered or exported), then around the open cellar window
at x -8 in the north foundation: dressed weathered stone, a deep stone reveal with a steep inner sill dropping into the
cellar, an old wooden sash hinged at its top and swung fully in and up under the head, the cellar beyond (rubble and a
crate heap under the window, a broken stair, joists, slits of sunset through the boarded windows), dry weeds, rubble and
glass at the sill, the sunset light low from the west-north-west.

Cameras: cellar (models/web/church2/cellar_camera.json, as it is) and cellar2 (60% of the way from cellar toward the
window opening, same turn and lens).

Run:  blender -b -P models/src/build_church_cellar.py   (ONLY=cellar,cellar2 SAMPLES=1024 RES=100)
Writes models/preview/church2/beauty/<k>_render.png and <k>_camera.json.
"""
import json
import math
import os
import random
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parent
BEAUTY = ROOT / "preview" / "church2" / "beauty"
BEAUTY.mkdir(parents=True, exist_ok=True)
ONLY_C = os.environ.get("ONLY", "cellar,cellar2").split(",")
import bpy                                     # noqa: E402
import bmesh                                   # noqa: E402
import numpy as np                             # noqa: E402
from mathutils import Matrix, Vector, Quaternion  # noqa: E402

CW, PZ, FZ, CX = 9.5, 3.0, 4.2, -8.0          # build_church_clay.py's CW, PZ, FZ, CELLAR_OPEN_X
YF = CW + .3                    # the foundation's north face
WW, WH, Z0 = .9, .76, PZ + .32   # the opening (build_church_clay.py's OPEN_W, OPEN_H, OPEN_Z0)
ZT = Z0 + WH
YI = YF - .62                   # the cellar wall's inner face
SASH_DEG = float(os.environ.get("SASH_DEG", 170.0))   # the casement about its west hinge (Z), as the clay build has it
RX0, RX1, RY0, RZ0, RZ1 = CX - 4.6, CX + 3.4, YF - 7.0, PZ - 1.75, FZ - .04
R = random.Random(1926)
GEO = BEAUTY / "_cellar_geo.blend"            # the built scene, so looks can be redone without the 6-minute clay build
REUSE = os.environ.get("REUSE", "0") == "1" and GEO.exists()
if REUSE:
    bpy.ops.wm.open_mainfile(filepath=str(GEO))
else:
    os.environ["ONLY"], os.environ["GLB"] = "none", "0"
    STATS = ROOT / "preview" / "church2" / "stats.json"
    _bak = STATS.read_bytes() if STATS.exists() else None
    G = {"__file__": str(HERE / "build_church_clay.py"), "__name__": "__clay__"}
    exec(compile((HERE / "build_church_clay.py").read_text(encoding="utf-8"), str(HERE / "build_church_clay.py"), "exec"), G)
    if _bak:
        STATS.write_bytes(_bak)


    sc = bpy.context.scene
    cube, prism, frame, link = G["cube"], G["prism"], G["frame"], G["link"]
    NEW_PATH, near_path = G["NEW_PATH"], G["near_path"]

    # ------------------------------------------------------------------ out with the clay sash and the black card
    for o in list(bpy.data.objects):
        if o.name in ("cellar_dark_inside",):
            bpy.data.objects.remove(o, do_unlink=True)


    def boolean(target, cutter, op="DIFFERENCE"):
        md = target.modifiers.new("cut", "BOOLEAN")
        md.operation, md.object, md.solver = op, cutter, "EXACT"
        with bpy.context.temp_override(object=target, active_object=target):
            bpy.ops.object.modifier_apply(modifier=md.name)


    def box_ob(name, x0, y0, z0, x1, y1, z1, tag="cellar_in"):
        return cube(name, x0, y0, z0, x1, y1, z1, tag)


    # the cellar room and the splayed reveal are cut by build_church_clay.py (the page's model has them too)
    for o in list(bpy.data.objects):                 # clay weeds and rubble that would stand inside the cellar now
        if o.type == "MESH" and o.get("tag") in ("weeds",) and RX0 < o.location.x < RX1 and RY0 < o.location.y < YI:
            bpy.data.objects.remove(o, do_unlink=True)

    # the room's own walls (the cut faces are the foundation's; the cellar floor and the far wall are new)
    box_ob("cellar_floor", RX0 - .2, RY0 - .2, RZ0 - .2, RX1 + .2, YI + .2, RZ0, "cellar_floor")
    box_ob("cellar_ceiling", RX0 - .2, RY0 - .2, RZ1, RX1 + .2, YI + .2, RZ1 + .12, "cellar_wood")
    for k in range(14):                               # joists N-S under the floor above, clear of the window
        x = RX0 + .35 + k * .58
        if abs(x - CX) < .62:
            continue
        box_ob(f"cellar_joist_{k}", x - .06, RY0, RZ1 - .24, x + .06, YI, RZ1, "cellar_wood")
    box_ob("cellar_header", CX - .9, YI - .14, RZ1 - .24, CX + .9, YI, RZ1, "cellar_wood")
    box_ob("cellar_beam", RX0, YI - 3.2, RZ1 - .5, RX1, YI - 2.9, RZ1 - .24, "cellar_wood")
    for x in (CX - 2.6, CX + 1.8):
        box_ob(f"cellar_post_{x:.1f}", x - .11, YI - 3.16, RZ0, x + .11, YI - 2.94, RZ1 - .5, "cellar_wood")

    # the heap under the window: coal and rubble, broken crates, a plank leaned up to the sill (how one gets down)
    heap_c = Vector((CX - 1.6, YI - .75, RZ0))
    for i in range(90):
        a, r = R.uniform(0, 6.283), R.uniform(0, 1) ** .6 * 1.2
        p = heap_c + Vector((math.cos(a) * r * 1.9, math.sin(a) * r * .7, 0))
        hgt = max(0, .85 * (1 - r / 1.2))
        s = R.uniform(.05, .17)
        b = G["ball"](f"cellar_rubble_{i}", s, (p.x, min(p.y, YI - s), RZ0 + hgt * R.uniform(.5, 1) + s * .4),
                      (R.uniform(.8, 1.3), R.uniform(.7, 1.1), R.uniform(.5, .8)), "cellar_rubble", 7)
        b.rotation_euler = (R.uniform(0, 3), R.uniform(0, 3), R.uniform(0, 3))
    for i, (dx, dy, dz, rz, rx) in enumerate(((-.75, -.9, 0, .3, 0), (.6, -1.3, 0, -.5, 0), (-.2, -1.6, .42, .9, .15))):
        c = box_ob(f"cellar_crate_{i}", -.3, -.22, 0, .3, .22, .42, "cellar_crate")
        c.location = (heap_c.x + dx, heap_c.y + dy, RZ0 + dz)
        c.rotation_euler = (rx, 0, rz)
    pl = box_ob("cellar_plank", -.12, -.015, 0, .12, .015, 2.15, "cellar_wood")
    pl.location = (CX - .35, YI - 1.05, RZ0 + .05)
    pl.rotation_euler = (math.radians(-26), 0, math.radians(-8))
    # the old stair at the far west end going up to the church floor, half its treads gone
    for k in range(11):
        if k in (3, 6, 7):
            continue
        z = RZ0 + (k + 1) * (RZ1 - RZ0 - .3) / 11
        box_ob(f"cellar_tread_{k}", RX0 + .15, RY0 + 1.2 + k * .26, z - .04, RX0 + 1.05, RY0 + 1.2 + k * .26 + .28, z, "cellar_wood")
    for s in (RX0 + .12, RX0 + 1.05):
        st = box_ob(f"cellar_stringer_{s:.1f}", -.03, 0, -.13, .03, 3.6, .13, "cellar_wood")
        st.location = (s, RY0 + 1.1, RZ0 + .1)
        st.rotation_euler = (math.atan2(RZ1 - RZ0 - .3, 2.86), 0, 0)
    # junk along the walls: a barrel, a heap of old hymnals' crates, a fallen pew back
    bar = G["cyl"]("cellar_barrel", .28, Vector((RX1 - .7, YI - .6, RZ0)), Vector((RX1 - .7, YI - .6, RZ0 + .85)), 16, "cellar_crate", r2=.28)
    pw = box_ob("cellar_pew", 0, 0, 0, 2.2, .06, .55, "cellar_wood")
    pw.location = (CX - 3.4, YI - 1.9, RZ0)
    pw.rotation_euler = (math.radians(70), 0, math.radians(12))

    # the window's frame and its casement are the clay build's (cellar_frame_*, cellar_window_sash and its parts)
    # glass and rubble at the sill, weeds pressing in
    for i in range(26):
        x, y = CX + R.uniform(-.8, .8), YF + R.uniform(.05, .75)
        s = R.uniform(.03, .11)
        b = G["ball"](f"cellar_sill_rubble_{i}", s, (x, y, PZ + s * .35), (R.uniform(.8, 1.4), R.uniform(.7, 1.1), R.uniform(.4, .7)), "cellar_rubble_out", 7)
        b.rotation_euler = (R.uniform(0, 3), R.uniform(0, 3), R.uniform(0, 3))
    for i in range(14):
        x, y = CX + R.uniform(-.6, .6), YF + R.uniform(.05, .6)
        a = R.uniform(0, 6.28)
        s_ = prism(f"cellar_glass_sill_{i}", [(0, 0), (R.uniform(.03, .08), R.uniform(-.01, .02)), (R.uniform(0, .03), R.uniform(.03, .07))], .003,
                   Matrix.Translation((x, y, PZ + .006)) @ Matrix.Rotation(a, 4, "Z"), "cellar_glass")
    for i in range(9):                                # glass on the inner sill's slope
        t = R.uniform(.15, .9)
        y = (YF - .14) + (YI - .05 - (YF - .14)) * t
        z = Z0 - .62 * t
        s_ = prism(f"cellar_glass_in_{i}", [(0, 0), (.05, .01), (.015, .05)], .003,
                   Matrix.Translation((CX + R.uniform(-.35, .35), y, z + .01)) @ Matrix.Rotation(math.radians(-40), 4, "X"), "cellar_glass")

    # ------------------------------------------------------------------ dry grass: hair on a patch round the window (the clay cones out)
    for o in list(bpy.data.objects):
        if o.type == "MESH" and o.name.startswith("weed") and (o.location.xy - Vector((CX, YF + 2))).length < 9:
            bpy.data.objects.remove(o, do_unlink=True)
    bm = bmesh.new()
    GX0, GX1, GY0, GY1 = CX - 7, CX + 9, YF + .02, YF + 8.5
    nx_, ny_ = 96, 52
    vid = {}
    for j in range(ny_ + 1):
        for i in range(nx_ + 1):
            x, y = GX0 + (GX1 - GX0) * i / nx_, GY0 + (GY1 - GY0) * j / ny_
            vid[i, j] = bm.verts.new((x, y, G["ground_z"](x, y) + .005))
    for j in range(ny_):
        for i in range(nx_):
            bm.faces.new((vid[i, j], vid[i + 1, j], vid[i + 1, j + 1], vid[i, j + 1]))
    me = bpy.data.meshes.new("grass_patch")
    bm.to_mesh(me)
    gp = link(bpy.data.objects.new("grass_patch", me), "grass_patch")
    vg = gp.vertex_groups.new(name="density")
    vg_tall = gp.vertex_groups.new(name="length")
    for v in me.vertices:
        x, y = v.co.x, v.co.y
        d_path = min((Vector((x, y)) - (a.xy + (b - a).xy * max(0, min(1, (Vector((x, y)) - a.xy).dot((b - a).xy) / max((b - a).xy.length_squared, 1e-6))))).length
                     for a, b in zip(NEW_PATH, NEW_PATH[1:]))
        d_win = (Vector((x, y)) - Vector((CX, YF + .35))).length
        w = min(1, max(0, (d_path - .3) / .7)) * min(1, max(0, (d_win - .45) / .6))
        wall = y - YF                                  # thick along the wall's foot, either side of the window
        if wall < .9 and abs(x - CX) > .7:
            w = max(w, .9)
        if wall < .25 and abs(x - CX) < .55:
            w = 0                                      # the sill is clear where he climbs in
        if G["in_church"](x, y) and y < YF + .02:
            w = 0
        vg.add([v.index], w, "REPLACE")
        vg_tall.add([v.index], .55 + .45 * min(1, max(0, (d_path - .3) / 1.6)), "REPLACE")
    ps = gp.modifiers.new("grass", "PARTICLE_SYSTEM").particle_system
    pset = ps.settings
    pset.type = "HAIR"
    pset.count = 26000
    pset.hair_length = .75
    pset.hair_step = 6
    pset.render_step = 5
    pset.use_advanced_hair = True
    pset.child_type = "INTERPOLATED"
    pset.child_percent = 3
    pset.rendered_child_count = 5
    pset.child_radius = .07
    pset.child_length = .85
    pset.child_length_threshold = .3
    pset.roughness_1, pset.roughness_1_size = .06, 1.0
    pset.roughness_2, pset.roughness_2_size = .05, 2.0
    pset.roughness_endpoint = .12
    pset.clump_factor = .35
    pset.kink = "NO"
    pset.factor_random = .08
    pset.normal_factor = 1.0
    pset.tangent_factor = .0
    pset.brownian_factor = .02
    pset.use_rotations = True
    pset.root_radius = .006
    pset.tip_radius = 0.0
    pset.radius_scale = .5
    pset.use_close_tip = True
    ps.vertex_group_density = "density"
    ps.vertex_group_length = "length"
    ps.seed = 7
    # the hairs lean: a little gravity and a wind push (simulated set via the "rough" fields and a uniform lean)
    pset.physics_type = "NO"
    pset.object_align_factor = (.12, -.05, 1.0)

    # seed heads: little ears at the tips of some taller stalks (a separate sparse system of instanced oat-like heads)
    ear_me = bpy.data.meshes.new("ear")
    ebm = bmesh.new()
    bmesh.ops.create_uvsphere(ebm, u_segments=6, v_segments=5, radius=.012)
    bmesh.ops.scale(ebm, vec=(.7, .7, 3.5), verts=ebm.verts)
    bmesh.ops.translate(ebm, vec=(0, 0, .04), verts=ebm.verts)
    ebm.to_mesh(ear_me)
    ear = link(bpy.data.objects.new("grass_ear", ear_me), "grass_ear")
    ear.hide_render = True
    ear.location = (0, 0, -50)
    ps2m = gp.modifiers.new("stalks", "PARTICLE_SYSTEM")
    ps2 = ps2m.particle_system
    p2 = bpy.data.particles.new("stalks")
    ps2.settings = p2
    p2.type = "HAIR"
    p2.count = 2400
    p2.hair_length = 1.05
    p2.hair_step = 6
    p2.use_advanced_hair = True
    p2.roughness_1, p2.roughness_1_size = .04, 1.0
    p2.roughness_endpoint = .1
    p2.factor_random = .1
    p2.object_align_factor = (.2, -.08, 1.0)
    p2.root_radius, p2.tip_radius, p2.radius_scale = .004, .0005, .5
    ps2.vertex_group_density = "density"
    ps2.vertex_group_length = "length"
    ps2.seed = 11
    gp.show_instancer_for_render = True
    assert (G["CW"], G["PZ"], G["FZ"], G["CELLAR_OPEN_X"]) == (CW, PZ, FZ, CX)
    bpy.ops.wm.save_as_mainfile(filepath=str(GEO), copy=True)
sc = bpy.context.scene
gp = bpy.data.objects["grass_patch"]


# ------------------------------------------------------------------ dry grass as mesh clumps (the hair read as rain): curved tapered blades, seed stalks
for md in list(gp.modifiers):
    gp.modifiers.remove(md)
_vg = gp.vertex_groups["density"]
_vl = gp.vertex_groups["length"]
_pts = np.array([v.co[:] for v in gp.data.vertices])
_w = np.array([_vg.weight(v.index) for v in gp.data.vertices])
_wl = np.array([_vl.weight(v.index) for v in gp.data.vertices])
_gx0, _gy0 = _pts[:, 0].min(), _pts[:, 1].min()
_gx1, _gy1 = _pts[:, 0].max(), _pts[:, 1].max()
_nx = int(round(np.sqrt(len(_pts) * (_gx1 - _gx0) / (_gy1 - _gy0)))) if False else 96
def _wt(x, y):
    i = int(round((x - _gx0) / (_gx1 - _gx0) * 96))
    j = int(round((y - _gy0) / (_gy1 - _gy0) * 52))
    k = min(max(j, 0), 52) * 97 + min(max(i, 0), 96)
    return _w[k], _wl[k]
RG = random.Random(4)
bv, bf, brnd, buv = [], [], [], []
def blade(base, ang, tilt, h, wid, segs, rnd, droop):
    d = Vector((math.cos(ang), math.sin(ang), 0))
    side = Vector((-d.y, d.x, 0))
    i0 = len(bv)
    for k in range(segs + 1):
        t = k / segs
        a = tilt + droop * t * t                  # bends more toward the tip
        p = base + d * (h * (math.sin(a) * t)) + Vector((0, 0, h * math.cos(a) * t))
        # integrate a little: the curve's horizontal reach grows with the bend
        p = base + d * (h * t * math.sin(tilt + droop * t * t * .5)) + Vector((0, 0, h * t * math.cos(tilt + droop * t * t * .5)))
        wk = wid * (1 - t) ** .8
        for s_ in (-1, 1):
            bv.append(tuple(p + side * (s_ * wk)))
            brnd.append(rnd)
            buv.append(((s_ + 1) / 2, t))
        if k:
            b = i0 + 2 * k
            bf.append((b - 2, b - 1, b + 1, b))
def stalk(base, ang, tilt, h, rnd):
    blade(base, ang, tilt, h, .0025, 6, rnd, .25)
    d = Vector((math.cos(ang), math.sin(ang), 0))
    tip = base + d * (h * math.sin(tilt + .125)) + Vector((0, 0, h * math.cos(tilt + .125)))
    for e in range(RG.randint(5, 9)):            # the seed head: little spikelets hanging off the top
        q = tip - Vector((0, 0, e * .018)) + d * (e * .004)
        a2 = ang + RG.uniform(-1.5, 1.5)
        blade(q, a2, RG.uniform(.6, 1.3), RG.uniform(.025, .045), .005, 2, rnd, .3)
VIEW = (CX - 4.5, CX + 6.5, YF, YF + 6.0)
n_cl = 0
for _ in range(int(os.environ.get("CLUMPS", 5200))):
    inview = RG.random() < .8
    if inview:
        x, y = RG.uniform(VIEW[0], VIEW[1]), RG.uniform(VIEW[2], VIEW[3])
    else:
        x, y = RG.uniform(_gx0, _gx1), RG.uniform(_gy0, _gy1)
    w, wl = _wt(x, y)
    if RG.random() > w:
        continue
    n_cl += 1
    base = Vector((x, y, PZ + .004))
    H = RG.uniform(.3, .85) * (.55 + .6 * wl)
    for b_ in range(RG.randint(10, 26)):
        a = RG.uniform(0, 6.283)
        rr = RG.uniform(0, .07)
        p = base + Vector((math.cos(a) * rr, math.sin(a) * rr, 0))
        rnd = RG.random()
        blade(p, a + RG.uniform(-.5, .5), RG.uniform(.05, .45), H * RG.uniform(.55, 1.1), RG.uniform(.003, .006), 5, rnd, RG.uniform(.2, 1.4))
    for b_ in range(RG.randint(0, 3)):
        a = RG.uniform(0, 6.283)
        stalk(base + Vector((RG.uniform(-.04, .04), RG.uniform(-.04, .04), 0)), a, RG.uniform(.03, .3), H * RG.uniform(1.1, 1.5), RG.random())
gme = bpy.data.meshes.new("grass_blades")
gme.from_pydata(bv, [], bf)
at = gme.attributes.new("rnd", "FLOAT", "POINT")
at.data.foreach_set("value", brnd)
uvl = gme.uv_layers.new(name="UVMap")
for poly in gme.polygons:
    for li in poly.loop_indices:
        uvl.data[li].uv = buv[gme.loops[li].vertex_index]
gob = bpy.data.objects.new("grass_blades", gme)
sc.collection.objects.link(gob)
gob["tag"] = "grass_blades"
print("GRASS", n_cl, "clumps", len(bf), "quads")


# ------------------------------------------------------------------ materials
def mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    return m, m.node_tree.nodes, m.node_tree.links, m.node_tree.nodes["Principled BSDF"]


def noise(nt, lk, scale, detail=6, rough=.6, vec=None, dim="3D"):
    n = nt.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
    if vec is not None:
        lk.new(vec, n.inputs["Vector"])
    return n


def ramp(nt, lk, src, stops):
    r = nt.new("ShaderNodeValToRGB")
    cr = r.color_ramp
    cr.elements[0].position, cr.elements[0].color = stops[0][0], stops[0][1]
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], stops[-1][1]
    for p, c in stops[1:-1]:
        e = cr.elements.new(p)
        e.color = c
    lk.new(src, r.inputs[0])
    return r


def mix(nt, lk, a, b, fac, mode="MIX"):
    m = nt.new("ShaderNodeMix")
    m.data_type, m.blend_type = "RGBA", mode
    lk.new(fac, m.inputs["Factor"]) if not isinstance(fac, float) else None
    if isinstance(fac, float):
        m.inputs["Factor"].default_value = fac
    lk.new(a, m.inputs[6])
    lk.new(b, m.inputs[7])
    return m


def stone_mat(name, base=(.16, .145, .13), var=.35, scale=1.0, streaks=True, moss=True, ashlar=None):
    m, nt, lk, bs = mat(name)
    tc = nt.new("ShaderNodeTexCoord")
    geo = nt.new("ShaderNodeNewGeometry")
    W = tc.outputs["Object"] if False else geo.outputs["Position"]
    n1 = noise(nt, lk, 3.0 * scale, 8, .62, W)
    n2 = noise(nt, lk, 28 * scale, 6, .7, W)
    vor = nt.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 60 * scale
    lk.new(W, vor.inputs["Vector"])
    b0 = Vector(base)
    col = ramp(nt, lk, n1.outputs["Fac"], [(.3, (*(b0 * (1 - var)), 1)), (.5, (*b0, 1)), (.72, (*(b0 * (1 + var) + Vector((.02, .015, .01))), 1))])
    speck = ramp(nt, lk, n2.outputs["Fac"], [(.3, (.7, .7, .7, 1)), (.7, (1.2, 1.18, 1.15, 1))])
    c = mix(nt, lk, col.outputs[0], speck.outputs[0], 1.0, "MULTIPLY")
    out = c.outputs[2]
    # grime up from the ground and in from edges (AO), water streaks down the face
    ao = nt.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = .25
    sep = nt.new("ShaderNodeSeparateXYZ")
    lk.new(W, sep.inputs[0])
    gr = nt.new("ShaderNodeMapRange")
    gr.inputs["From Min"].default_value, gr.inputs["From Max"].default_value = PZ + .9, PZ - .1
    lk.new(sep.outputs["Z"], gr.inputs["Value"])
    aor = ramp(nt, lk, ao.outputs["AO"], [(0.0, (.35, .32, .28, 1)), (.9, (1, 1, 1, 1))])
    c2 = mix(nt, lk, out, aor.outputs[0], 1.0, "MULTIPLY")
    dirt = mix(nt, lk, c2.outputs[2], nt.new("ShaderNodeRGB").outputs[0], gr.outputs[0], "MIX")
    dirt.inputs["Factor"].default_value = 0
    rgbn = dirt.inputs[7].links[0].from_node
    rgbn.outputs[0].default_value = (.07, .055, .04, 1)
    fac_m = nt.new("ShaderNodeMath")
    fac_m.operation = "MULTIPLY"
    fac_m.inputs[1].default_value = .7
    lk.new(gr.outputs[0], fac_m.inputs[0])
    lk.new(fac_m.outputs[0], dirt.inputs["Factor"])
    out = dirt.outputs[2]
    if streaks:
        mp = nt.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (14 * scale, 14 * scale, .9 * scale)
        lk.new(W, mp.inputs["Vector"])
        ns = noise(nt, lk, 1.0, 4, .5, mp.outputs[0])
        sr = ramp(nt, lk, ns.outputs["Fac"], [(.5, (1, 1, 1, 1)), (.68, (.45, .43, .4, 1))])
        c3 = mix(nt, lk, out, sr.outputs[0], 1.0, "MULTIPLY")
        out = c3.outputs[2]
    big = noise(nt, lk, 1.3, 5, .62, W)          # broad soot and weather patches
    bigr = ramp(nt, lk, big.outputs["Fac"], [(.4, (.35, .34, .33, 1)), (.5, (.8, .8, .8, 1)), (.6, (1.2, 1.17, 1.13, 1))])
    cb = mix(nt, lk, out, bigr.outputs[0], 1.0, "MULTIPLY")
    out = cb.outputs[2]
    if moss:
        nm = noise(nt, lk, 7 * scale, 6, .65, W)
        mr = nt.new("ShaderNodeMapRange")
        mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = .64, .8
        lk.new(nm.outputs["Fac"], mr.inputs["Value"])
        up = nt.new("ShaderNodeSeparateXYZ")
        lk.new(geo.outputs["Normal"], up.inputs[0])
        mm = nt.new("ShaderNodeMath")
        mm.operation = "MULTIPLY"
        lk.new(mr.outputs[0], mm.inputs[0])
        lk.new(gr.outputs[0], mm.inputs[1])
        mmax = nt.new("ShaderNodeMath")
        mmax.operation = "MAXIMUM"
        lk.new(mm.outputs[0], mmax.inputs[0])
        mm2 = nt.new("ShaderNodeMath")
        mm2.operation = "MULTIPLY"
        lk.new(mr.outputs[0], mm2.inputs[0])
        lk.new(up.outputs["Z"], mm2.inputs[1])
        lk.new(mm2.outputs[0], mmax.inputs[1])
        mossc = nt.new("ShaderNodeRGB")
        mossc.outputs[0].default_value = (.04, .045, .025, 1)
        c4 = mix(nt, lk, out, mossc.outputs[0], mmax.outputs[0])
        out = c4.outputs[2]
    joint = None
    if ashlar:                                     # dressed ashlar courses: joints on the faces (u = x + y runs along both wall directions)
        sx = nt.new("ShaderNodeSeparateXYZ")
        lk.new(W, sx.inputs[0])
        uu = nt.new("ShaderNodeMath")
        uu.operation = "ADD"
        lk.new(sx.outputs["X"], uu.inputs[0])
        lk.new(sx.outputs["Y"], uu.inputs[1])
        cv = nt.new("ShaderNodeCombineXYZ")
        lk.new(uu.outputs[0], cv.inputs["X"])
        lk.new(sx.outputs["Z"], cv.inputs["Y"])
        br = nt.new("ShaderNodeTexBrick")
        br.offset, br.squash, br.squash_frequency = .5, 1.0, 2
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value = ashlar
        br.inputs["Mortar Size"].default_value, br.inputs["Mortar Smooth"].default_value = .012, .4
        br.inputs["Bias"].default_value = 0
        br.inputs["Color1"].default_value, br.inputs["Color2"].default_value = (1.12, 1.1, 1.06, 1), (.7, .69, .67, 1)
        br.inputs["Mortar"].default_value = (.2, .19, .17, 1)
        lk.new(cv.outputs[0], br.inputs["Vector"])
        cj_ = mix(nt, lk, out, br.outputs["Color"], 1.0, "MULTIPLY")
        out = cj_.outputs[2]
        # each block its own tone: block id from the course and the half-block offset on odd courses, hashed
        def mth(op, a, b=None, v=None):
            n_ = nt.new("ShaderNodeMath")
            n_.operation = op
            for i_, x_ in enumerate((a, b)):
                if x_ is None:
                    continue
                if isinstance(x_, float):
                    n_.inputs[i_].default_value = x_
                else:
                    lk.new(x_, n_.inputs[i_])
            return n_.outputs[0]
        row = mth("FLOOR", mth("DIVIDE", sx.outputs["Z"], float(ashlar[1])))
        odd = mth("MULTIPLY", mth("MODULO", mth("ABSOLUTE", row), 2.0), .5)
        col_ = mth("FLOOR", mth("ADD", mth("DIVIDE", uu.outputs[0], float(ashlar[0])), odd))
        idv = nt.new("ShaderNodeCombineXYZ")
        lk.new(col_, idv.inputs["X"])
        lk.new(row, idv.inputs["Y"])
        wn = nt.new("ShaderNodeTexWhiteNoise")
        wn.noise_dimensions = "3D"
        lk.new(idv.outputs[0], wn.inputs["Vector"])
        tone = ramp(nt, lk, wn.outputs["Value"], [(0.0, (.62, .6, .58, 1)), (.5, (.95, .93, .9, 1)), (1.0, (1.25, 1.22, 1.18, 1))])
        ct_ = mix(nt, lk, out, tone.outputs[0], 1.0, "MULTIPLY")
        out = ct_.outputs[2]
        joint = br.outputs["Fac"]
    # close up: the sandstone's grain and pitting (mm), the pitching tool's scars (cm, along one way), dirt in the hollows
    fine = noise(nt, lk, 260 * scale, 4, .75, W)
    pits = nt.new("ShaderNodeTexVoronoi")
    pits.inputs["Scale"].default_value = 90 * scale
    lk.new(W, pits.inputs["Vector"])
    mpt = nt.new("ShaderNodeMapping")
    mpt.inputs["Scale"].default_value = (55 * scale, 55 * scale, 6 * scale)
    mpt.inputs["Rotation"].default_value = (0, .5, .3)
    lk.new(W, mpt.inputs["Vector"])
    tool = noise(nt, lk, 1.0, 3, .6, mpt.outputs[0])
    fr_ = ramp(nt, lk, fine.outputs["Fac"], [(.35, (.72, .7, .68, 1)), (.65, (1.18, 1.15, 1.1, 1))])
    pr_ = ramp(nt, lk, pits.outputs["Distance"], [(.04, (.35, .33, .3, 1)), (.12, (1, 1, 1, 1))])
    tr_ = ramp(nt, lk, tool.outputs["Fac"], [(.42, (.8, .78, .75, 1)), (.58, (1.1, 1.08, 1.05, 1))])
    for rgb_ in (fr_, pr_, tr_):
        cm_ = mix(nt, lk, out, rgb_.outputs[0], 1.0, "MULTIPLY")
        out = cm_.outputs[2]
    lk.new(out, bs.inputs["Base Color"])
    rr = ramp(nt, lk, n2.outputs["Fac"], [(.3, (.78, .78, .78, 1)), (.7, (.95, .95, .95, 1))])
    lk.new(rr.outputs[0], bs.inputs["Roughness"])
    bump = nt.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value = .75                 # the tooling, pits and grain read up close
    bump.inputs["Distance"].default_value = .008
    bmx = nt.new("ShaderNodeMath")
    bmx.operation = "ADD"
    lk.new(n1.outputs["Fac"], bmx.inputs[0])
    vm = nt.new("ShaderNodeMath")
    vm.operation = "MULTIPLY"
    vm.inputs[1].default_value = .08
    lk.new(vor.outputs["Distance"], vm.inputs[0])
    lk.new(vm.outputs[0], bmx.inputs[1])
    n2m = nt.new("ShaderNodeMath")
    n2m.operation = "MULTIPLY_ADD"
    n2m.inputs[1].default_value = .6
    lk.new(n2.outputs["Fac"], n2m.inputs[0])
    lk.new(bmx.outputs[0], n2m.inputs[2])
    hgt = n2m.outputs[0]
    if joint is not None:
        jm = nt.new("ShaderNodeMath")
        jm.operation = "MULTIPLY_ADD"
        jm.inputs[1].default_value = -1.5
        lk.new(joint, jm.inputs[0])
        lk.new(hgt, jm.inputs[2])
        hgt = jm.outputs[0]
        bump.inputs["Distance"].default_value = .02
    hf = nt.new("ShaderNodeMath")                                # fine relief: grain, pits, tool scars
    hf.operation = "MULTIPLY_ADD"
    hf.inputs[1].default_value = .35
    lk.new(fine.outputs["Fac"], hf.inputs[0])
    lk.new(hgt, hf.inputs[2])
    hp = nt.new("ShaderNodeMath")
    hp.operation = "MULTIPLY_ADD"
    hp.inputs[1].default_value = .6
    lk.new(pits.outputs["Distance"], hp.inputs[0])
    lk.new(hf.outputs[0], hp.inputs[2])
    ht = nt.new("ShaderNodeMath")
    ht.operation = "MULTIPLY_ADD"
    ht.inputs[1].default_value = .5
    lk.new(tool.outputs["Fac"], ht.inputs[0])
    lk.new(hp.outputs[0], ht.inputs[2])
    lk.new(ht.outputs[0], bump.inputs["Height"])
    lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def wood_mat(name, base=(.13, .1, .075), paint=None, rot=1.0, axis="Z"):
    """axis: the member's long axis in its own coordinates; the grain runs along it (fine bands across it)."""
    m, nt, lk, bs = mat(name)
    geo = nt.new("ShaderNodeNewGeometry")
    tc = nt.new("ShaderNodeTexCoord")
    mp = nt.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = tuple(2.5 if a_ == axis else 40 for a_ in "XYZ")
    lk.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = nt.new("ShaderNodeTexWave")
    wv.wave_type, wv.bands_direction = "BANDS", ("X" if axis != "X" else "Y")
    wv.inputs["Scale"].default_value, wv.inputs["Distortion"].default_value, wv.inputs["Detail"].default_value = .8, 6, 6
    lk.new(mp.outputs[0], wv.inputs["Vector"])
    b0 = Vector(base)
    col = ramp(nt, lk, wv.outputs["Fac"], [(.2, (*(b0 * .55), 1)), (.6, (*b0, 1)), (1.0, (*(b0 * 1.35), 1))])
    out = col.outputs[0]
    n = noise(nt, lk, 18, 6, .65, geo.outputs["Position"])
    ao = nt.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = .08
    aor = ramp(nt, lk, ao.outputs["AO"], [(0.0, (.3, .28, .25, 1)), (.85, (1, 1, 1, 1))])
    c2 = mix(nt, lk, out, aor.outputs[0], 1.0, "MULTIPLY")
    out = c2.outputs[2]
    if paint:
        pm = nt.new("ShaderNodeMapRange")
        pm.inputs["From Min"].default_value, pm.inputs["From Max"].default_value = .52, .56
        lk.new(n.outputs["Fac"], pm.inputs["Value"])
        pc = nt.new("ShaderNodeRGB")
        pc.outputs[0].default_value = (*paint, 1)
        c3 = mix(nt, lk, out, pc.outputs[0], pm.outputs[0])
        out = c3.outputs[2]
    lk.new(out, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = .88
    bump = nt.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .4, .004
    lk.new(wv.outputs["Fac"], bump.inputs["Height"])
    lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def lead_paint_mat(name):
    """Old white lead paint on pine, 40 years unpainted: grey-white, alligatored into small flakes and cracked in long
    lines along the grain, flaked off in patches to silver-grey bare wood, dirt in the corners, a breath of lichen on
    the tops."""
    m, nt, lk, bs = mat(name)
    geo = nt.new("ShaderNodeNewGeometry")
    P = geo.outputs["Position"]
    # the grain runs along each member: stiles along Z, rails along X; take the longer of the two stretched patterns
    def stretched(sx, sy, sz, kind="noise", sc_=1.0, det=4):
        mp_ = nt.new("ShaderNodeMapping")
        mp_.inputs["Scale"].default_value = (sx, sy, sz)
        lk.new(P, mp_.inputs["Vector"])
        if kind == "noise":
            n_ = nt.new("ShaderNodeTexNoise")
            n_.inputs["Scale"].default_value, n_.inputs["Detail"].default_value, n_.inputs["Roughness"].default_value = sc_, det, .6
            lk.new(mp_.outputs[0], n_.inputs["Vector"])
            return n_.outputs["Fac"]
        v_ = nt.new("ShaderNodeTexVoronoi")
        v_.feature = "DISTANCE_TO_EDGE"
        v_.inputs["Scale"].default_value = sc_
        lk.new(mp_.outputs[0], v_.inputs["Vector"])
        return v_.outputs["Distance"]
    def mx(a, b, op="MAXIMUM", v=None):
        n_ = nt.new("ShaderNodeMath"); n_.operation = op
        lk.new(a, n_.inputs[0])
        if b is not None:
            lk.new(b, n_.inputs[1])
        else:
            n_.inputs[1].default_value = v
        return n_.outputs[0]
    patch = mx(stretched(7, 7, 2.6, sc_=1.3, det=6), stretched(2.6, 7, 7, sc_=1.3, det=6))   # where whole patches have gone
    crack = mx(stretched(30, 30, 3, "vor", 1.0), stretched(3, 30, 30, "vor", 1.0), "MINIMUM")   # long cracks along the grain
    alli = nt.new("ShaderNodeTexVoronoi"); alli.feature = "DISTANCE_TO_EDGE"; alli.inputs["Scale"].default_value = 160
    lk.new(P, alli.inputs["Vector"])                                          # the small alligator flakes
    chipv = nt.new("ShaderNodeTexVoronoi"); chipv.inputs["Scale"].default_value = 110
    lk.new(P, chipv.inputs["Vector"])
    keep = nt.new("ShaderNodeMapRange"); keep.inputs["From Min"].default_value, keep.inputs["From Max"].default_value = .36, .4
    lk.new(patch, keep.inputs["Value"])
    chip = nt.new("ShaderNodeMapRange"); chip.inputs["From Min"].default_value, chip.inputs["From Max"].default_value = .62, .66
    lk.new(chipv.outputs["Color"], chip.inputs["Value"])
    paintm = mx(keep.outputs[0], mx(chip.outputs[0], None, "SUBTRACT", None) if False else chip.outputs[0], "SUBTRACT")
    paintm = mx(paintm, None, "MAXIMUM", 0.0)
    wv = nt.new("ShaderNodeTexWave"); wv.wave_type, wv.bands_direction = "BANDS", "Z"
    wv.inputs["Scale"].default_value, wv.inputs["Distortion"].default_value, wv.inputs["Detail"].default_value = 30, 9, 8
    lk.new(P, wv.inputs["Vector"])
    wood = ramp(nt, lk, wv.outputs["Fac"], [(.2, (.11, .105, .095, 1)), (.6, (.2, .19, .17, 1)), (1.0, (.27, .26, .235, 1))])
    pn = noise(nt, lk, 25, 4, .6, P)
    paint = ramp(nt, lk, pn.outputs["Fac"], [(.35, (.42, .41, .37, 1)), (.65, (.6, .58, .52, 1))])
    crk = ramp(nt, lk, crack, [(.0, (.08, .07, .06, 1)), (.04, (1, 1, 1, 1))])
    al = ramp(nt, lk, alli.outputs["Distance"], [(.0, (.45, .43, .4, 1)), (.08, (1, 1, 1, 1))])
    pc = mix(nt, lk, paint.outputs[0], crk.outputs[0], 1.0, "MULTIPLY")
    pc = mix(nt, lk, pc.outputs[2], al.outputs[0], 1.0, "MULTIPLY")
    c = mix(nt, lk, wood.outputs[0], pc.outputs[2], paintm)
    out = c.outputs[2]
    ao = nt.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = .05
    aor = ramp(nt, lk, ao.outputs["AO"], [(0.0, (.18, .16, .13, 1)), (.85, (1, 1, 1, 1))])
    out = mix(nt, lk, out, aor.outputs[0], 1.0, "MULTIPLY").outputs[2]
    up = nt.new("ShaderNodeSeparateXYZ"); lk.new(geo.outputs["Normal"], up.inputs[0])
    ln = noise(nt, lk, 14, 5, .6, P)
    lm = nt.new("ShaderNodeMapRange"); lm.inputs["From Min"].default_value, lm.inputs["From Max"].default_value = .6, .75
    lk.new(ln.outputs["Fac"], lm.inputs["Value"])
    lichen = mx(lm.outputs[0], mx(up.outputs["Z"], None, "MULTIPLY", .35) if False else up.outputs["Z"], "MULTIPLY")
    lc = nt.new("ShaderNodeRGB"); lc.outputs[0].default_value = (.5, .56, .42, 1)
    lmix = nt.new("ShaderNodeMath"); lmix.operation = "MULTIPLY"; lmix.inputs[1].default_value = .3
    lk.new(lichen, lmix.inputs[0])
    out = mix(nt, lk, out, lc.outputs[0], lmix.outputs[0]).outputs[2]
    lk.new(out, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = .85
    bump = nt.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .6, .0015
    hsum = nt.new("ShaderNodeMath"); hsum.operation = "ADD"
    lk.new(paintm, hsum.inputs[0]); lk.new(wv.outputs["Fac"], hsum.inputs[1])
    lk.new(hsum.outputs[0], bump.inputs["Height"])
    lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def ground_mat(name):
    m, nt, lk, bs = mat(name)
    geo = nt.new("ShaderNodeNewGeometry")
    W = geo.outputs["Position"]
    n1 = noise(nt, lk, 2.5, 8, .6, W)
    n2 = noise(nt, lk, 40, 4, .7, W)
    vor = nt.new("ShaderNodeTexVoronoi")
    vor.inputs["Scale"].default_value = 70
    lk.new(W, vor.inputs["Vector"])
    col = ramp(nt, lk, n1.outputs["Fac"], [(.3, (.075, .058, .042, 1)), (.55, (.12, .095, .07, 1)), (.75, (.16, .13, .095, 1))])
    peb = ramp(nt, lk, vor.outputs["Distance"], [(.05, (1.5, 1.45, 1.35, 1)), (.18, (1, 1, 1, 1))])
    c = mix(nt, lk, col.outputs[0], peb.outputs[0], 1.0, "MULTIPLY")
    leaf = ramp(nt, lk, n2.outputs["Fac"], [(.6, (1, 1, 1, 1)), (.68, (1.35, 1.1, .8, 1))])
    c2 = mix(nt, lk, c.outputs[2], leaf.outputs[0], 1.0, "MULTIPLY")
    lk.new(c2.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = .95
    bump = nt.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .8, .02
    vi = nt.new("ShaderNodeMath")
    vi.operation = "SUBTRACT"
    vi.inputs[0].default_value = 1
    lk.new(vor.outputs["Distance"], vi.inputs[1])
    ad = nt.new("ShaderNodeMath")
    ad.operation = "MULTIPLY_ADD"
    ad.inputs[1].default_value = .4
    lk.new(vi.outputs[0], ad.inputs[0])
    lk.new(n1.outputs["Fac"], ad.inputs[2])
    lk.new(ad.outputs[0], bump.inputs["Height"])
    lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def grass_mat(name):
    m, nt, lk, bs = mat(name)
    atn = nt.new("ShaderNodeAttribute")
    atn.attribute_name = "rnd"
    uv = nt.new("ShaderNodeUVMap")
    sp = nt.new("ShaderNodeSeparateXYZ")
    lk.new(uv.outputs[0], sp.inputs[0])
    ra = nt.new("ShaderNodeValToRGB")
    cr = ra.color_ramp
    cr.elements[0].position, cr.elements[0].color = 0, (.3, .2, .09, 1)
    cr.elements[1].position, cr.elements[1].color = 1, (.62, .45, .24, 1)
    e = cr.elements.new(.35)
    e.color = (.16, .11, .06, 1)
    e = cr.elements.new(.7)
    e.color = (.48, .33, .15, 1)
    lk.new(atn.outputs["Fac"], ra.inputs[0])
    gr = nt.new("ShaderNodeValToRGB")
    g = gr.color_ramp
    g.elements[0].position, g.elements[0].color = 0, (.22, .2, .16, 1)
    g.elements[1].position, g.elements[1].color = .4, (1, 1, 1, 1)
    lk.new(sp.outputs["Y"], gr.inputs[0])
    c = mix(nt, lk, ra.outputs[0], gr.outputs[0], 1.0, "MULTIPLY")
    lk.new(c.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = .55
    bs.inputs["Specular IOR Level"].default_value = .4
    tr = nt.new("ShaderNodeBsdfTranslucent")
    lk.new(c.outputs[2], tr.inputs["Color"])
    mx = nt.new("ShaderNodeMixShader")
    mx.inputs[0].default_value = .3
    out = nt["Material Output"]
    lk.new(bs.outputs[0], mx.inputs[1])
    lk.new(tr.outputs[0], mx.inputs[2])
    lk.new(mx.outputs[0], out.inputs["Surface"])
    return m


def glass_mat(name):
    m, nt, lk, bs = mat(name)
    geo = nt.new("ShaderNodeNewGeometry")
    n = noise(nt, lk, 30, 6, .7, geo.outputs["Position"])
    bs.inputs["Base Color"].default_value = (.045, .05, .042, 1)     # old green-black glass, grimed: dark, with the sky in it
    bs.inputs["Transmission Weight"].default_value = .45
    rr = ramp(nt, lk, n.outputs["Fac"], [(.3, (.06, .06, .06, 1)), (.7, (.42, .42, .42, 1))])
    lk.new(rr.outputs[0], bs.inputs["Roughness"])
    return m


def flat(name, rgb, rough=.9, metal=0.0):
    m, nt, lk, bs = mat(name)
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    return m


M = {
    "stone": stone_mat("brownstone", (.058, .038, .031), .5, 1.3),               # rock-faced Portland brownstone, as All Saints: dark, soot-streaked
    "found": stone_mat("brownstone_found", (.052, .035, .029), .45, 1.4, moss=False),
    "church": stone_mat("stone_church", (.11, .078, .062), .4, .8, ashlar=(.9, .42)),
    "plateau": stone_mat("stone_wall", (.13, .12, .105), .4, 1.2, streaks=False, ashlar=(.7, .38)),
    "ground": ground_mat("dirt"),
    "path": ground_mat("dirt_path"),
    "in": stone_mat("stone_cellar", (.09, .085, .08), .35, 1.6, streaks=False, moss=False, ashlar=(.62, .34)),   # (no soot streaks indoors: they read as wood grain)
    "floor": ground_mat("cellar_floor"),
    "wood": wood_mat("wood_old", (.09, .07, .05)),
    "sash": lead_paint_mat("lead_paint_pine"),
    "crate": wood_mat("wood_crate", (.12, .095, .065)),
    "rubble": stone_mat("rubble", (.1, .095, .09), .5, 3.0, streaks=False, moss=False),
    "coal": flat("coal", (.025, .024, .023), .55),
    "glass": glass_mat("glass_old"),
    "iron": flat("iron_rust", (.12, .06, .03), .8, .3),
    "putty": flat("putty_old", (.16, .15, .13), .85),
    "grass": grass_mat("grass_dry"),
    "weed": flat("weed_dry", (.3, .2, .1), .8),
}
for o in bpy.data.objects:
    if o.type not in ("MESH", "CURVE"):
        continue
    t = o.get("tag", "")
    nm = o.name
    key = {"stone": "stone", "foundation": "found", "church": "church", "plateau": "plateau", "ground": "ground",
           "cellar_floor": "floor", "cellar_wood": "wood", "cellar_sashwood": "sash", "cellar_crate": "crate",
           "cellar_rubble": "rubble", "cellar_rubble_out": "rubble", "cellar_glass": "glass", "cellar_iron": "iron",
           "weeds": "weed", "grass_patch": "ground", "cellar": "glass", "cellar_putty": "putty"}.get(t)
    if nm.startswith("cellar_glass_ground"):
        key = "glass"
    if nm == "trodden_path":
        key = "path"
    if t == "cellar_rubble" and R.random() < .55:
        key = "coal"
    if key is None:
        continue
    o.data.materials.clear()
    o.data.materials.append(M[key])
# the cellar's cut faces are the foundation's: give the foundation the cellar stone where its faces look inward (by normal/pos)
fo = bpy.data.objects["foundation"]
fo.data.materials.append(M["in"])
for p in fo.data.polygons:
    c = fo.matrix_world @ p.center
    if RX0 - .01 < c.x < RX1 + .01 and RY0 - .01 < c.y < YI + .01 and c.z < RZ1 + .01:
        p.material_index = 1
    elif CX - 1.95 < c.x < CX + .7 and YI - .1 < c.y < YF + .005 and RZ0 < c.z < ZT + .12:
        p.material_index = 1
pl_ = bpy.data.objects.get("plateau")
if pl_:
    pl_.data.materials.append(M["in"])
    for p in pl_.data.polygons:
        c = pl_.matrix_world @ p.center
        if RX0 - .01 < c.x < RX1 + .01 and RY0 - .01 < c.y < YI + .01 or CX - 1.95 < c.x < CX + .7 and YI - .1 < c.y < YF - .11:
            p.material_index = len(pl_.data.materials) - 1
    pp_ = bpy.data.objects.get("foundation_plinth")
    if pp_:
        pp_.data.materials.append(M["in"])
        for p in pp_.data.polygons:
            c = pp_.matrix_world @ p.center
            if CX - 1.95 < c.x < CX + .7 and YI - .1 < c.y < YF - .11:
                p.material_index = len(pp_.data.materials) - 1
gp.data.materials.clear()
gp.data.materials.append(M["ground"])
gp.data.materials.append(M["grass"])
gob.data.materials.append(M["grass"])
# (the owner: "did you make a new fucking room for the cellar") the cellar seen from inside: the wood's grain along
# each member's length (one shared grain along Z made zigzags across the joists), the crates slatted boards with gaps,
# the rubble rounded, lumpy stones (not faceted blobs)
WOODS = {}
for o in list(bpy.data.objects):
    if o.type != "MESH" or o.get("tag") not in ("cellar_wood", "cellar_crate"):
        continue
    ax = "XYZ"[max(range(3), key=lambda i: o.dimensions[i])]
    kk = (o.get("tag"), ax)
    if kk not in WOODS:
        WOODS[kk] = wood_mat(f"wood_{kk[0]}_{ax}", (.09, .07, .05) if kk[0] == "cellar_wood" else (.12, .095, .065), axis=ax)
    o.data.materials.clear()
    o.data.materials.append(WOODS[kk])


def slat_crate(o):
    """A packing crate of boards: four sides of three boards each with gaps, a bottom, corner battens; in place of the
    plain box o (its local box -.3..-.22..0 to .3,.22,.42)."""
    bm = bmesh.new()
    def bx(x0, y0, z0, x1, y1, z1):
        r = bmesh.ops.create_cube(bm, size=1)["verts"]
        for v in r:
            v.co = Vector((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
    X, Y, Z, T, gap = .3, .22, .42, .018, .025
    bh = (Z - 2 * gap) / 3
    for i in range(3):
        z0 = i * (bh + gap)
        bx(-X, -Y, z0, X, -Y + T, z0 + bh); bx(-X, Y - T, z0, X, Y, z0 + bh)
        bx(-X, -Y + T, z0, -X + T, Y - T, z0 + bh); bx(X - T, -Y + T, z0, X, Y - T, z0 + bh)
    bx(-X + T, -Y + T, 0, X - T, Y - T, T)
    for sx in (-1, 1):
        for sy in (-1, 1):
            xa, ya = (X - T - .04, X - T) if sx > 0 else (-X + T, -X + T + .04), (Y - T - .04, Y - T) if sy > 0 else (-Y + T, -Y + T + .04)
            bx(xa[0], ya[0], 0, xa[1], ya[1], Z)
    me = bpy.data.meshes.new(o.name + "_slats")
    bm.to_mesh(me); bm.free()
    n = bpy.data.objects.new(o.name + "_slats", me)
    sc.collection.objects.link(n)
    n.matrix_world = o.matrix_world.copy()
    n.data.materials.append(WOODS.get(("cellar_crate", "X")) or wood_mat("wood_crate_X", (.12, .095, .065), axis="X"))
    bv = n.modifiers.new("bevel", "BEVEL"); bv.width, bv.segments = .004, 1
    bpy.data.objects.remove(o, do_unlink=True)


for o in [o for o in bpy.data.objects if o.name.startswith("cellar_crate_") and o.type == "MESH" and not o.name.endswith("_slats")]:
    slat_crate(o)
_rl = bpy.data.textures.new("rubble_lumps", "CLOUDS"); _rl.noise_scale, _rl.noise_depth = .035, 3
for o in bpy.data.objects:
    if o.type == "MESH" and o.get("tag") in ("cellar_rubble", "cellar_rubble_out") and not o.modifiers.get("round"):
        sd_ = o.modifiers.new("round", "SUBSURF"); sd_.levels = sd_.render_levels = 2
        dp_ = o.modifiers.new("lumps", "DISPLACE"); dp_.texture, dp_.strength, dp_.texture_coords = _rl, .07, "GLOBAL"
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
# the coursing blocks get rounded arrises and a little chipping
for o in bpy.data.objects:
    if o.type == "MESH" and o.get("tag") in ("stone", "foundation", "plateau") and len(o.data.polygons) <= 12:
        bv = o.modifiers.new("bevel", "BEVEL")
        bv.width, bv.segments, bv.limit_method = .018, 2, "ANGLE"
for o in bpy.data.objects:
    if o.type == "MESH" and o.name.startswith(("cellar_sash_", "cellar_frame_", "cellar_crate_", "cellar_tread_", "cellar_joist_", "cellar_lintel", "cellar_sill")):
        bv = o.modifiers.new("bevel", "BEVEL")
        bv.width, bv.segments = .006 if "sash" in o.name or "frame" in o.name else .01, 2

# the stones round the window, true relief: dense, then displaced by two scales of noise (the pitching's lumps and the
# sandstone's grit), render only
_tx0 = bpy.data.textures.new("lumps", "CLOUDS"); _tx0.noise_scale, _tx0.noise_depth = .2, 2
_tx1 = bpy.data.textures.new("pitch", "CLOUDS"); _tx1.noise_scale, _tx1.noise_depth = .06, 3
_tx2 = bpy.data.textures.new("grit", "CLOUDS"); _tx2.noise_scale, _tx2.noise_depth = .015, 2
for o in bpy.data.objects:
    if o.type != "MESH" or o.get("tag") not in ("stone", "foundation") or o.name in ("foundation", "foundation_plinth", "foundation_tower"):
        continue
    bb = [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo, hi = Vector([min(b[i] for b in bb) for i in range(3)]), Vector([max(b[i] for b in bb) for i in range(3)])
    near = max(lo.x - (CX + 4), (CX - 4) - hi.x, 0) == 0 and lo.y < YF + 3 and hi.y > YF - 3 and lo.z < Z0 + 4
    if not near:
        continue
    sd_ = o.modifiers.new("dense", "SUBSURF")
    sd_.subdivision_type, sd_.levels, sd_.render_levels = "SIMPLE", 3, 3
    for tx_, st_ in ((_tx0, .03), (_tx1, .028), (_tx2, .008)):            # lumpy, layered, split, gritty
        dp_ = o.modifiers.new("disp", "DISPLACE")
        dp_.texture, dp_.strength, dp_.mid_level, dp_.texture_coords = tx_, st_, .5, "GLOBAL"
    print("RELIEF", o.name)

# ------------------------------------------------------------------ light: the sunset low in the west-north-west, the dusk sky, slits inside
for o in list(bpy.data.objects):
    if o.type == "LIGHT":
        bpy.data.objects.remove(o, do_unlink=True)
world = sc.world
nt = world.node_tree
nt.nodes.clear()
wo = nt.nodes.new("ShaderNodeOutputWorld")
bgn = nt.nodes.new("ShaderNodeBackground")
nt.links.new(bgn.outputs[0], wo.inputs[0])
tc = nt.nodes.new("ShaderNodeTexCoord")
sep = nt.nodes.new("ShaderNodeSeparateXYZ")
nt.links.new(tc.outputs["Generated"], sep.inputs[0])
sky = nt.nodes.new("ShaderNodeValToRGB")
cr = sky.color_ramp
cr.elements[0].position, cr.elements[0].color = .0, (.55, .26, .1, 1)    # horizon glow (warm)
cr.elements[1].position, cr.elements[1].color = .45, (.05, .065, .13, 1)  # dusk blue overhead
nt.links.new(sep.outputs["Z"], sky.inputs[0])
bgn.inputs["Strength"].default_value = float(os.environ.get("SKY", 1.0))
nt.links.new(sky.outputs[0], bgn.inputs["Color"])
SUN_AZ, SUN_EL = math.radians(float(os.environ.get("SUN_AZ", 338))), math.radians(float(os.environ.get("SUN_EL", 13)))
sp = Vector((math.sin(SUN_AZ) * math.cos(SUN_EL), math.cos(SUN_AZ) * math.cos(SUN_EL), math.sin(SUN_EL)))
sd = bpy.data.lights.new("sunset", "SUN")
sd.energy, sd.angle = float(os.environ.get("SUN", 6.5)), math.radians(1.2)
sd.color = (1.0, .66, .45)
sun = bpy.data.objects.new("sunset", sd)
sun.rotation_euler = (-sp).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(sun)
# the warm bounce off the lit street fronts to the north-east and the cool fill from the sky's dark side
for nm, (vec, e, colr, ang) in {"bounce": ((.5, .8, -.15), .35, (1, .6, .35), 60), "skyfill": ((-.2, -.5, -1), .3, (.45, .55, .9), 80)}.items():
    ld = bpy.data.lights.new(nm, "SUN")
    ld.energy, ld.color, ld.angle = e, colr, math.radians(ang)
    lo = bpy.data.objects.new(nm, ld)
    lo.rotation_euler = (-Vector(vec)).to_track_quat("-Z", "Y").to_euler()
    sc.collection.objects.link(lo)
# inside: thin slits of sunset through the boarded window to the west (x -11) and a faint glow at the stair head
for i in range(3):
    ld = bpy.data.lights.new(f"slit_{i}", "AREA")
    ld.shape, ld.size, ld.size_y = "RECTANGLE", .8, .025
    ld.energy, ld.color = float(os.environ.get("SLIT", 6.0)), (1, .45, .18)
    ld.spread = math.radians(12)
    lo = bpy.data.objects.new(f"slit_{i}", ld)
    lo.location = (-11.0, YI + .05, Z0 + .12 + i * .2)
    lo.rotation_euler = (math.radians(-52), 0, math.radians(18))
    sc.collection.objects.link(lo)
ld = bpy.data.lights.new("stairhead", "AREA")
ld.shape, ld.size, ld.size_y, ld.energy, ld.color = "RECTANGLE", .9, .5, float(os.environ.get("STAIR", 2.0)), (1, .55, .3)
lo = bpy.data.objects.new("stairhead", ld)
lo.location = (RX0 + .6, RY0 + 4.2, RZ1 - .05)
lo.rotation_euler = (0, 0, 0)
sc.collection.objects.link(lo)
# a faint warm glow down on the heap and the plank (sunset bounced in off the far boarded window), so the dark keeps shapes
ld = bpy.data.lights.new("cellar_glow", "POINT")
ld.energy, ld.color, ld.shadow_soft_size = float(os.environ.get("INLIGHT", .35)), (1, .5, .25), .4
lo = bpy.data.objects.new("cellar_glow", ld)
lo.location = (CX - 2.2, YI - 1.3, RZ0 + 1.6)
sc.collection.objects.link(lo)
# light through the window itself onto the heap: the sky seen through the opening, a soft warm card
ld = bpy.data.lights.new("window_sky", "AREA")
ld.shape, ld.size, ld.size_y, ld.energy, ld.color = "RECTANGLE", WW, WH, float(os.environ.get("WIN", 0.0)), (.9, .62, .45)
lo = bpy.data.objects.new("window_sky", ld)
lo.location = (CX, YF - .2, Z0 + WH / 2)
lo.rotation_euler = (math.radians(-62), 0, 0)
sc.collection.objects.link(lo)

# the street's glow bounced back onto the open casement and the jamb (soft, warm), so the sash reads as it does in the wide
ld = bpy.data.lights.new("sash_fill", "AREA")
ld.shape, ld.size, ld.energy, ld.color = "DISK", 2.5, float(os.environ.get("FILL", 40.0)), (1, .6, .35)
lo = bpy.data.objects.new("sash_fill", ld)
lo.location = (CX + 2.2, YF + 3.0, Z0 + 1.8)
lo.rotation_euler = (Vector((CX - .3, YF + .4, Z0 + .4)) - lo.location).to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(lo)

if os.environ.get("INSPECT"):
    exec(open(os.environ["INSPECT"]).read())
    raise SystemExit
# ------------------------------------------------------------------ render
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
sc.view_settings.exposure = float(os.environ.get("EXPO", 0.7))
sc.render.film_transparent = False
pct = int(os.environ.get("RES", 100))
sc.render.resolution_percentage = pct

cj = json.loads((ROOT / "web" / "church2" / "cellar_camera.json").read_text())
CVI = Matrix(((1, 0, 0, 0), (0, 0, 1, 0), (0, -1, 0, 0), (0, 0, 0, 1)))   # three (Y up) -> Blender (Z up) is its inverse
WIN3 = Vector((CX, Z0 + WH / 2, -YF))                                    # the opening's centre, three.js


def cam_from(j):
    q = Quaternion((j["quaternion"][3], j["quaternion"][0], j["quaternion"][1], j["quaternion"][2]))
    m3 = q.to_matrix().to_4x4()
    m3.translation = Vector(j["position"])
    cd = bpy.data.cameras.new("cam")
    cd.sensor_fit, cd.angle_y = "VERTICAL", math.radians(j["fov"])
    cd.clip_start, cd.clip_end = .02, 200
    cam = bpy.data.objects.new("cam", cd)
    sc.collection.objects.link(cam)
    cam.matrix_world = CVI.inverted() @ m3
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y = j["width"], j["height"]
    bpy.context.view_layer.update()
    return cam


def depth_range(cam):
    """near/far from a depth pass of what this camera sees."""
    em = bpy.data.materials.new("pass_depth")
    em.use_nodes = True
    n_ = em.node_tree.nodes
    n_.clear()
    o_ = n_.new("ShaderNodeOutputMaterial")
    e_ = n_.new("ShaderNodeEmission")
    cdn = n_.new("ShaderNodeCameraData")
    em.node_tree.links.new(cdn.outputs["View Z Depth"], e_.inputs[0])
    em.node_tree.links.new(e_.outputs[0], o_.inputs[0])
    vl = sc.view_layers[0]
    vl.material_override = em
    keep = (sc.cycles.samples, sc.cycles.use_denoising, sc.view_settings.view_transform, sc.view_settings.look, bgn.inputs["Strength"].default_value,
            sc.render.resolution_percentage, sc.cycles.filter_width)
    sc.cycles.samples, sc.cycles.use_denoising, sc.view_settings.view_transform, sc.view_settings.look = 1, False, "Standard", "None"
    bgn.inputs["Strength"].default_value = 0
    sc.render.resolution_percentage, sc.cycles.filter_width = 25, .01
    p_ = BEAUTY / "_depth.exr"
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "OPEN_EXR", "32"
    sc.render.filepath = str(p_)
    bpy.ops.render.render(write_still=True)
    im = bpy.data.images.load(str(p_))
    a = np.array(im.pixels[:], np.float32).reshape(im.size[1], im.size[0], 4)[..., 0]
    bpy.data.images.remove(im)
    p_.unlink()
    (sc.cycles.samples, sc.cycles.use_denoising, sc.view_settings.view_transform, sc.view_settings.look, bgn.inputs["Strength"].default_value,
     sc.render.resolution_percentage, sc.cycles.filter_width) = keep
    vl.material_override = None
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "8"
    hit = a > 1e-5
    return float(a[hit].min()) * .98, float(a[hit].max()) * 1.02


def write_json(k, cam, j0, note):
    near, far = depth_range(cam)
    mt = CVI @ cam.matrix_world
    qn = mt.to_quaternion()
    Pn = list(j0["projectionMatrix"])
    Pn[10], Pn[14] = -(far + near) / (far - near), -2 * far * near / (far - near)
    j = dict(j0)
    j.update({"position": list(mt.translation), "quaternion": [qn.x, qn.y, qn.z, qn.w], "near": near, "far": far, "depthRange": [near, far],
              "projectionMatrix": Pn, "matrixWorld": [mt[r][c] for c in range(4) for r in range(4)], "note": note,
              "sash": {"node": "cellar_window_sash", "rotation_z_deg": SASH_DEG, "note": "open in the render and in the page model; no live swing"}})
    (BEAUTY / f"{k}_camera.json").write_text(json.dumps(j))


def iron_mat(name):
    """Old wrought iron, 90 years unpainted: black-brown scale, rust blooms running down from the joints and the coping."""
    m, nt, lk, bs = mat(name)
    geo = nt.new("ShaderNodeNewGeometry")
    W = geo.outputs["Position"]
    n1 = noise(nt, lk, 9.0, 6, .65, W)
    n2 = noise(nt, lk, 60.0, 4, .7, W)
    col = ramp(nt, lk, n1.outputs["Fac"], [(.35, (.018, .014, .012, 1)), (.55, (.035, .022, .015, 1)), (.72, (.1, .045, .022, 1))])
    sp = ramp(nt, lk, n2.outputs["Fac"], [(.4, (.8, .8, .8, 1)), (.65, (1.2, 1.1, 1.0, 1))])
    c = mix(nt, lk, col.outputs[0], sp.outputs[0], 1.0, "MULTIPLY")
    lk.new(c.outputs[2], bs.inputs["Base Color"])
    rr = ramp(nt, lk, n1.outputs["Fac"], [(.4, (.55, .55, .55, 1)), (.7, (.9, .9, .9, 1))])
    lk.new(rr.outputs[0], bs.inputs["Roughness"])
    bs.inputs["Metallic"].default_value = .35
    return m


def turf_mat(name):
    """The churchyard's grass, gone to seed: dry olive and straw over dark earth."""
    m, nt, lk, bs = mat(name)
    geo = nt.new("ShaderNodeNewGeometry")
    W = geo.outputs["Position"]
    n1 = noise(nt, lk, 1.6, 8, .62, W)
    n2 = noise(nt, lk, 18.0, 6, .7, W)
    col = ramp(nt, lk, n1.outputs["Fac"], [(.3, (.05, .045, .022, 1)), (.5, (.1, .085, .035, 1)), (.7, (.17, .13, .055, 1))])
    sp = ramp(nt, lk, n2.outputs["Fac"], [(.35, (.6, .6, .6, 1)), (.6, (1.25, 1.15, .95, 1))])
    c = mix(nt, lk, col.outputs[0], sp.outputs[0], 1.0, "MULTIPLY")
    lk.new(c.outputs[2], bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = .95
    bump = nt.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .6, .03
    lk.new(n2.outputs["Fac"], bump.inputs["Height"])
    lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def band_holdout(keep_tags, ring):
    """Hold out everything but the churchyard's ring (railings, coping, bank, retaining wall, sidewalk, a strip of the
    plateau): objects not in keep_tags are holdouts outright; kept objects are held out past the ring's edges, by world
    position, so the wide painting keeps its church, houses and streets."""
    (ox0, ox1, oy0, oy1), (ix0, ix1, iy0, iy1) = ring
    done = set()
    for o in bpy.data.objects:
        if o.type not in ("MESH", "CURVE"):
            continue
        if o.get("tag") not in keep_tags:
            o.is_holdout = True
            continue
        for ms in o.material_slots:
            m_ = ms.material
            if not m_ or m_.name in done:
                continue
            done.add(m_.name)
            nt_, lk_ = m_.node_tree.nodes, m_.node_tree.links
            out = next(n_ for n_ in nt_ if n_.type == "OUTPUT_MATERIAL")
            src = out.inputs["Surface"].links[0].from_socket if out.inputs["Surface"].links else None
            if src is None:
                continue
            geo_ = nt_.new("ShaderNodeNewGeometry")
            sep_ = nt_.new("ShaderNodeSeparateXYZ")
            lk_.new(geo_.outputs["Position"], sep_.inputs[0])

            def inside(axis, a, b):
                g1 = nt_.new("ShaderNodeMath"); g1.operation = "GREATER_THAN"; g1.inputs[1].default_value = a
                g2 = nt_.new("ShaderNodeMath"); g2.operation = "LESS_THAN"; g2.inputs[1].default_value = b
                lk_.new(sep_.outputs[axis], g1.inputs[0]); lk_.new(sep_.outputs[axis], g2.inputs[0])
                mm = nt_.new("ShaderNodeMath"); mm.operation = "MULTIPLY"
                lk_.new(g1.outputs[0], mm.inputs[0]); lk_.new(g2.outputs[0], mm.inputs[1])
                return mm.outputs[0]

            def mul(a, b):
                mm = nt_.new("ShaderNodeMath"); mm.operation = "MULTIPLY"
                lk_.new(a, mm.inputs[0]); lk_.new(b, mm.inputs[1])
                return mm.outputs[0]
            outer = mul(inside("X", ox0, ox1), inside("Y", oy0, oy1))
            inner = mul(inside("X", ix0, ix1), inside("Y", iy0, iy1))
            sub = nt_.new("ShaderNodeMath"); sub.operation = "SUBTRACT"
            lk_.new(outer, sub.inputs[0]); lk_.new(inner, sub.inputs[1])
            hold = nt_.new("ShaderNodeHoldout")
            mx_ = nt_.new("ShaderNodeMixShader")
            lk_.new(sub.outputs[0], mx_.inputs[0])
            lk_.new(hold.outputs[0], mx_.inputs[1])
            lk_.new(src, mx_.inputs[2])
            lk_.new(mx_.outputs[0], out.inputs["Surface"])


for o in bpy.data.objects:                                       # the clay's stand-in bushes are in no picture
    if o.name.startswith("bush_"):
        o.hide_render = True
for k in ONLY_C:
    if k == "wide":
        # the churchyard ring from the wide camera, for compositing into the wide painting (church_wide_fence.py)
        M["iron_old"] = iron_mat("iron_old")
        M["turf"] = turf_mat("turf")
        M["flags"] = stone_mat("flags", (.06, .057, .053), .3, 2.0, streaks=False, ashlar=(.9, .75))
        M["coping"] = stone_mat("brownstone_coping", (.07, .046, .037), .45, 1.6)
        for o in bpy.data.objects:
            if o.type != "MESH":
                continue
            t_ = o.get("tag", "")
            key = {"fence_iron": "iron_old", "fence_stone": "coping", "street": "flags", "weeds": "weed"}.get(t_)
            if o.name in ("bank", "bank_base") or o.name == "ground":
                key = "turf"
            if key:
                o.data.materials.clear()
                o.data.materials.append(M[key])
            if o.name == "plateau":                                   # its top is the churchyard's grass, its sides the wall
                o.data.materials.append(M["turf"])
                ti = len(o.data.materials) - 1
                for p_ in o.data.polygons:
                    if p_.normal.z > .7:
                        p_.material_index = ti
        import sys as _sys
        _sys.path.insert(0, str(HERE))
        import church_parts as cpw
        F_ = (-46.0, 15.5, -22.5, 22.5)                             # build_church_clay.py FENCE
        P_ = (-42.0, 12.0, -19.0, 19.0)                             # PLAT
        RING = ((F_[0] - 2.6, F_[1] + 2.6, F_[2] - 2.6, F_[3] + 2.6), (P_[0] + 4.0, P_[1] - 4.0, P_[2] + 4.0, P_[3] - 4.0))
        (ox0, ox1, oy0, oy1), (ix0, ix1, iy0, iy1) = RING
        in_ring = lambda x, y: ox0 < x < ox1 and oy0 < y < oy1 and not (ix0 < x < ix1 and iy0 < y < iy1)
        for o in bpy.data.objects:                                   # the clay's stand-ins in the ring are no part of the picture
            if o.type != "MESH":
                continue
            if o.name.startswith(("bush_", "wall_pier_", "retaining_stone", "retaining_coping", "grass_blades", "grass_patch")):
                o.hide_render = True
            if o.get("tag") == "weeds" and o.name.startswith("weed") and in_ring(o.location.x, o.location.y):
                o.hide_render = True
        # the retaining wall faced in rock-faced brownstone, its coping weathered (the stair and the slump left clear)
        RB_ = 7.22 - 1.4
        faces = [(Matrix.Translation((0, P_[3], 0)), P_[0], P_[1], [(RB_ - 2.0, 0, RB_ + 2.0, 9)]),
                 (Matrix.Translation((0, P_[2], 0)) @ Matrix.Rotation(math.pi, 4, "Z"), -P_[1], -P_[0], []),
                 (Matrix.Translation((P_[1], 0, 0)) @ Matrix.Rotation(-math.pi / 2, 4, "Z"), -P_[3], -P_[2], [(-2.1, 0, 2.1, 9)]),
                 (Matrix.Translation((P_[0], 0, 0)) @ Matrix.Rotation(math.pi / 2, 4, "Z"), P_[2], P_[3], [])]
        for i_, (Mf, a_, b_, holes_) in enumerate(faces):
            w_ = cpw.ashlar(Mf, a_, b_, .4, PZ - .05, .1, holes=holes_, seed=300 + i_, name=f"retaining_ashlar_{i_}", tag="stone",
                            courses=(.36, .3, .4, .33))
            w_.data.materials.append(M["stone"])
            c_ = cpw.rock_course(Mf @ Matrix.Translation((0, .12, 0)), a_ - .1, b_ + .1, PZ - .06, PZ + .2, .52,
                                 holes=[(h[0], 0, h[2], 0) for h in holes_], seed=320 + i_, name=f"retaining_coping_rock_{i_}", tag="stone", weather=.05)
            c_.data.materials.append(M["coping"])
        # dry grass in the ring: blade clumps on the bank and along the plateau's edge (the clay's weed spikes out)
        bv, bf, brnd, buv = [], [], [], []                          # (blade() appends to these module-level lists)
        globals().update(bv=bv, bf=bf, brnd=brnd, buv=buv)
        RW_ = random.Random(77)
        dg = bpy.context.evaluated_depsgraph_get()
        n_ok = 0
        for _ in range(int(os.environ.get("RING_CLUMPS", 9000))):
            x, y = RW_.uniform(F_[0] + .3, F_[1] - .3), RW_.uniform(F_[2] + .3, F_[3] - .3)
            if not in_ring(x, y) or (abs(x - F_[0]) < .35 or abs(x - F_[1]) < .35 or abs(y - F_[2]) < .35 or abs(y - F_[3]) < .35):
                continue
            on_wall = (P_[0] - .1 < x < P_[1] + .1 and P_[2] - .1 < y < P_[3] + .1) and not (P_[0] + .45 < x < P_[1] - .45 and P_[2] + .45 < y < P_[3] - .45)
            if on_wall:
                continue
            hit, loc, nrm, *_ = sc.ray_cast(dg, Vector((x, y, 20)), Vector((0, 0, -1)))
            if not hit or nrm.z < .5:
                continue
            n_ok += 1
            base = loc + Vector((0, 0, .003))
            H_ = RW_.uniform(.25, .7)
            for b_ in range(RW_.randint(8, 18)):
                a = RW_.uniform(0, 6.283)
                rr = RW_.uniform(0, .08)
                blade(base + Vector((math.cos(a) * rr, math.sin(a) * rr, 0)), a + RW_.uniform(-.5, .5), RW_.uniform(.05, .5), H_ * RW_.uniform(.55, 1.1),
                      RW_.uniform(.004, .008), 4, RW_.random(), RW_.uniform(.2, 1.3))
            if RW_.random() < .4:
                stalk(base, RW_.uniform(0, 6.283), RW_.uniform(.03, .3), H_ * RW_.uniform(1.1, 1.5), RW_.random())
        rme = bpy.data.meshes.new("ring_grass")
        rme.from_pydata(bv, [], bf)
        at_ = rme.attributes.new("rnd", "FLOAT", "POINT")
        at_.data.foreach_set("value", brnd)
        uvr = rme.uv_layers.new(name="UVMap")
        for poly in rme.polygons:
            for li in poly.loop_indices:
                uvr.data[li].uv = buv[rme.loops[li].vertex_index]
        rob = bpy.data.objects.new("ring_grass", rme)
        sc.collection.objects.link(rob)
        rob["tag"] = "weeds"
        rob.data.materials.append(M["grass"])
        print("RING GRASS", n_ok, "clumps", len(bf), "quads")
        if os.environ.get("WIDE_MODE", "fence") == "fence":
            # only the railings and their coping, with the shadows they throw on the ground caught: the painting keeps
            # its grass, wall and streets, and gets the one real fence
            for o in bpy.data.objects:
                if o.type not in ("MESH", "CURVE"):
                    continue
                t_ = o.get("tag", "")
                if t_ in ("fence_iron", "fence_stone"):
                    continue
                if t_ in ("ground", "plateau", "street", "stone") or o.name in ("bank", "bank_base", "ring_grass"):
                    o.is_shadow_catcher = True
                    if o.name == "ring_grass":
                        o.hide_render = True
                else:
                    o.is_holdout = True
                    o.visible_shadow = False                          # only the railings' own shadows are caught
        else:
            band_holdout({"fence_iron", "fence_stone", "plateau", "ground", "weeds", "street", "stone"}, RING)
        # the painting's light: warm and low, falling on the faces the wide camera sees, so the bars catch it
        az_, el_ = math.radians(float(os.environ.get("WIDE_SUN_AZ", 60))), math.radians(float(os.environ.get("WIDE_SUN_EL", 40)))
        sp_ = Vector((math.sin(az_) * math.cos(el_), math.cos(az_) * math.cos(el_), math.sin(el_)))
        sun.rotation_euler = (-sp_).to_track_quat("-Z", "Y").to_euler()
        sun.data.energy = float(os.environ.get("WIDE_SUN", 5.5))
        wj = json.loads((ROOT / "web" / "church2" / "wide_camera.json").read_text())
        cam = cam_from(wj)
        cam.data.clip_start, cam.data.clip_end = 1, 2000
        sc.render.resolution_x, sc.render.resolution_y = 5120, 2880
        sc.render.film_transparent = True
        sc.render.image_settings.file_format, sc.render.image_settings.color_mode = "PNG", "RGBA"
        sc.render.filepath = str(BEAUTY / ("wide_fence_render.png" if os.environ.get("WIDE_MODE", "fence") == "fence" else "wide_ring_render.png"))
        bpy.ops.render.render(write_still=True)
        continue
    if k == "cellarroom":
        # (the owner: "did you make a new fucking room for the cellar instead of putting me in the fucking ceiling") the
        # cellar itself, where one lands through the window: standing on the floor beside the heap under it, at a man's
        # eye, looking west down the cellar to the old stair going up to the church floor at its far end
        # (the owner: "this is ugly as fuck make it amazingly beautiful") the room's inside is cellar_room.py's
        _k = k
        exec(compile((HERE / "cellar_room.py").read_text(encoding="utf-8"), str(HERE / "cellar_room.py"), "exec"))
        k = _k
        eye = Vector([float(v) for v in os.environ.get("ROOM_EYE", f"{CX + .9},{YI - 1.4},{RZ0 + 1.6}").split(",")])
        tgt = Vector([float(v) for v in os.environ.get("ROOM_TGT", f"{RX0 + .6},{RY0 + 2.9},{RZ0 + 1.25}").split(",")])
        cd = bpy.data.cameras.new("cam")
        cd.sensor_fit, cd.angle_y = "VERTICAL", math.radians(float(os.environ.get("ROOM_FOV", 46)))
        cd.clip_start, cd.clip_end = .02, 60
        cam = bpy.data.objects.new("cam", cd)
        sc.collection.objects.link(cam)
        cam.location = eye
        cam.rotation_mode = "QUATERNION"
        cam.rotation_quaternion = (tgt - eye).to_track_quat("-Z", "Y")
        sc.camera = cam
        sc.render.resolution_x, sc.render.resolution_y = 2560, 1440
        bpy.context.view_layer.update()
        sc.view_settings.exposure = float(os.environ.get("ROOM_EXPO", 2.2))
        sc.render.filepath = str(BEAUTY / f"{k}_render.png")
        sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "8"
        bpy.ops.render.render(write_still=True)
        mt = CVI @ cam.matrix_world
        qn = mt.to_quaternion()
        stair = STAIR_PT                                        # the stair's upper treads, where it calls (cellar_room.py)
        from bpy_extras.object_utils import world_to_camera_view
        c_ = world_to_camera_view(sc, cam, stair)
        (BEAUTY / f"{k}_camera.json").write_text(json.dumps({"position": list(mt.translation), "quaternion": [qn.x, qn.y, qn.z, qn.w],
            "fov": math.degrees(cd.angle_y), "aspect": 16 / 9, "width": 2560, "height": 1440,
            "stair": [round(c_.x, 4), round(1 - c_.y, 4)],
            "note": "church2 the cellar: through the window, standing by the heap, looking west to the old stair up"}))
        sc.view_settings.exposure = float(os.environ.get("EXPO", 0.7))
        bpy.data.objects.remove(cam, do_unlink=True)
        continue
    # the way in's stops, all on the wide's turn and lens, on one line through the dark of the open window (a point
    # in the opening a little in from the face, so the hole sits mid-frame): far 18 m, mid 8 m, the rest 3.6 m, 1.8 m
    q_ = Quaternion((cj["quaternion"][3], cj["quaternion"][0], cj["quaternion"][1], cj["quaternion"][2]))
    fwd3_ = q_ @ Vector((0, 0, -1))
    HOLE3 = Vector((CX - .12, Z0 + WH * .45, -(YF - .18)))                   # three.js: x, y up, z = -north
    j0 = dict(cj)
    REST = 3.0                                                                # the rest: the window in a wall of many stones, the hole a quarter of the frame
    C3 = HOLE3 - fwd3_ * REST
    if k in ("cellarfar", "cellarmid"):                                       # on the straight glide from the wide camera to the rest
        Wp = Vector(json.loads((ROOT / "web" / "church2" / "wide_camera.json").read_text())["position"])
        dW, dK = (HOLE3 - Wp).dot(fwd3_), {"cellarfar": 18.0, "cellarmid": 8.0}[k]
        j0["position"] = list(Wp + (C3 - Wp) * ((dW - dK) / (dW - REST)))
    else:
        j0["position"] = list(HOLE3 - fwd3_ * {"cellar": REST, "cellar2": REST / 2}[k])
    cam = cam_from(j0)
    sc.render.filepath = str(BEAUTY / f"{k}_render.png")
    sc.render.image_settings.file_format, sc.render.image_settings.color_depth = "PNG", "8"
    bpy.ops.render.render(write_still=True)
    write_json(k, cam, j0, ("church2 way in: the open cellar window rendered from Blender (build_church_cellar.py), cellar_camera as it is"
                            .replace("cellar_camera as it is", f"{k}: on the wide's turn, aimed through the open window's dark")))
    bpy.data.objects.remove(cam, do_unlink=True)
print("CELLAR DONE", ONLY_C)
