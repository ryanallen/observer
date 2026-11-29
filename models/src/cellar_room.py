"""The Starry Wisdom church's cellar, inside (the owner: "ok at least im not in the atti c but this is ugly as fuck make it
amazingly beautiful"). Exec'd by build_church_cellar.py in its own namespace (bpy, bmesh, Vector, Matrix, math, sc, the
room's measures CX, YI, YF, RX0, RX1, RY0, RZ0, RZ1, Z0, WH; mat, noise, ramp, mix, iron_mat), replacing the clay
build's stand-in interior with modelled pieces: walls of coursed brownstone rubble in lime mortar (true relief), damp
rising from the floor with white salts at its line and the old limewash flaking off above; a floor of worn flags under
dust and coal grit; the church floor above on joists and boards; the old stair up the west end to the stairwell, two
treads gone and one hanging, the church's evening light pouring down it; barrels, slatted crates (one burst, its straw
spilling), two long pine boxes of the sect, a heap of broken chairs, coal and rubble under the window, the plank one
climbs down by, cobwebs in sheets and strands, and dust in the air so the light draws shafts: down the stair, and the
sunset in thin blades through the boarded window's gaps. Untouched since 1877.

Leaves STAIR_PT (the stair's upper treads, where it calls) in the namespace.
"""
import random as _random

RR = _random.Random(1877)
D = Vector  # noqa: F821


# ------------------------------------------------------------------ out with the stand-ins
for o in list(bpy.data.objects):  # noqa: F821
    if o.type == "MESH" and o.name.startswith("cellar_") and o.get("tag") in ("cellar_floor", "cellar_wood", "cellar_crate", "cellar_rubble") \
            and o.name != "cellar_header":
        bpy.data.objects.remove(o, do_unlink=True)  # noqa: F821
for o in list(bpy.data.objects):  # noqa: F821
    if o.type == "MESH" and o.name.startswith("cellar_crate_") and o.name.endswith("_slats"):   # the clay's crates, re-slatted
        bpy.data.objects.remove(o, do_unlink=True)  # noqa: F821
for o in list(bpy.data.objects):  # noqa: F821
    if o.type == "LIGHT" and o.name.startswith(("slit_", "stairhead", "cellar_glow", "window_sky")):
        bpy.data.objects.remove(o, do_unlink=True)  # noqa: F821


# ------------------------------------------------------------------ helpers
def ob_from(bm, name, m, smooth=False, bev=0.0, tag="cellar_room"):
    me = bpy.data.meshes.new(name)  # noqa: F821
    bm.to_mesh(me)
    bm.free()
    o = bpy.data.objects.new(name, me)  # noqa: F821
    sc.collection.objects.link(o)  # noqa: F821
    o["tag"] = tag
    if m is not None:
        o.data.materials.append(m)
    if smooth:
        o.data.polygons.foreach_set("use_smooth", [True] * len(o.data.polygons))
    if bev:
        b = o.modifiers.new("bevel", "BEVEL")
        b.width, b.segments, b.limit_method = bev, 2, "ANGLE"
    return o


def bx(bm, x0, y0, z0, x1, y1, z1, M=None):
    vs = bmesh.ops.create_cube(bm, size=1)["verts"]  # noqa: F821
    for v in vs:
        v.co = D((x0 if v.co.x < 0 else x1, y0 if v.co.y < 0 else y1, z0 if v.co.z < 0 else z1))
        if M is not None:
            v.co = M @ v.co
    return vs


def T(x, y, z, rz=0.0, rx=0.0, ry=0.0):
    return Matrix.Translation((x, y, z)) @ Matrix.Rotation(rz, 4, "Z") @ Matrix.Rotation(ry, 4, "Y") @ Matrix.Rotation(rx, 4, "X")  # noqa: F821


def node(nt, kind, **kw):
    n = nt.new(kind)
    for k, v in kw.items():
        setattr(n, k, v)
    return n


def mrange(nt, lk, src, a, b, c=0.0, d=1.0, smooth=True):
    n = nt.new("ShaderNodeMapRange")
    n.interpolation_type = "SMOOTHSTEP" if smooth else "LINEAR"
    n.inputs[1].default_value, n.inputs[2].default_value, n.inputs[3].default_value, n.inputs[4].default_value = a, b, c, d
    lk.new(src, n.inputs[0])
    return n.outputs[0]


def math_(nt, lk, op, a, b=None, c=None):
    n = nt.new("ShaderNodeMath")
    n.operation = op
    for i, s in enumerate((a, b, c)):
        if s is None:
            continue
        if isinstance(s, (int, float)):
            n.inputs[i].default_value = s
        else:
            lk.new(s, n.inputs[i])
    return n.outputs[0]


def rgb_mix(nt, lk, a, b, fac, mode="MIX"):
    m = nt.new("ShaderNodeMix")
    m.data_type, m.blend_type = "RGBA", mode
    for sock, val in ((m.inputs[6], a), (m.inputs[7], b)):
        if isinstance(val, tuple):
            sock.default_value = (*val, 1) if len(val) == 3 else val
        else:
            lk.new(val, sock)
    if isinstance(fac, (int, float)):
        m.inputs["Factor"].default_value = fac
    else:
        lk.new(fac, m.inputs["Factor"])
    return m.outputs[2]


# ------------------------------------------------------------------ materials
def wall_mat(name, disp=True):
    """Coursed brownstone rubble in lime mortar, from a cellar of the 1850s: stones of every size, wider than tall,
    domed out of deep raked joints; rising damp dark at the foot with white salts crusted at its line; old limewash
    clinging above in flakes; water run down from the window; soot and grime."""
    m, nt, lk, bs = mat(name)  # noqa: F821
    out = next(n for n in nt if n.type == "OUTPUT_MATERIAL")
    tc = nt.new("ShaderNodeTexCoord")
    geo = nt.new("ShaderNodeNewGeometry")
    sep = nt.new("ShaderNodeSeparateXYZ")
    lk.new(geo.outputs["Position"], sep.inputs[0])
    mp = nt.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1.0, 2.4, 1.0)              # stones laid flat: wider than tall
    lk.new(tc.outputs["UV"], mp.inputs[0])
    # a little wobble so the courses are never ruled
    wob = noise(nt, lk, 2.5, 3, .5, mp.outputs[0])  # noqa: F821
    wv = nt.new("ShaderNodeVectorMath"); wv.operation = "MULTIPLY_ADD"
    lk.new(wob.outputs["Color"], wv.inputs[0]); wv.inputs[1].default_value = (.06, .06, 0); lk.new(mp.outputs[0], wv.inputs[2])
    vor = nt.new("ShaderNodeTexVoronoi"); vor.voronoi_dimensions = "2D"; vor.feature = "F1"
    vor.inputs["Scale"].default_value, vor.inputs["Randomness"].default_value = 2.5, 1.0
    lk.new(wv.outputs[0], vor.inputs["Vector"])
    ved = nt.new("ShaderNodeTexVoronoi"); ved.voronoi_dimensions = "2D"; ved.feature = "DISTANCE_TO_EDGE"
    ved.inputs["Scale"].default_value, ved.inputs["Randomness"].default_value = 2.5, 1.0
    lk.new(wv.outputs[0], ved.inputs["Vector"])
    edge = ved.outputs["Distance"]
    jitter = noise(nt, lk, 14.0, 4, .6, tc.outputs["UV"])  # noqa: F821
    e2 = math_(nt, lk, "MULTIPLY_ADD", jitter.outputs["Fac"], .05, edge)          # ragged arrises
    mortar = mrange(nt, lk, e2, .04, .07)                                            # 0 in the joint, 1 on the stone
    dome = mrange(nt, lk, e2, .035, .16)
    lumps = noise(nt, lk, 9.0, 6, .65, wv.outputs[0])  # noqa: F821
    grit = noise(nt, lk, 70.0, 3, .7, tc.outputs["UV"])  # noqa: F821
    h_stone = math_(nt, lk, "MULTIPLY", dome, math_(nt, lk, "MULTIPLY_ADD", lumps.outputs["Fac"], .9, .55))
    height = math_(nt, lk, "MULTIPLY_ADD", grit.outputs["Fac"], .12, math_(nt, lk, "MULTIPLY", h_stone, mortar))
    # each stone its own: dark reddish brownstone, a few grey field stones, one in seven nearly black
    rnd = nt.new("ShaderNodeSeparateColor"); lk.new(vor.outputs["Color"], rnd.inputs[0])
    sc_ = ramp(nt, lk, rnd.outputs[0], [(.0, (.045, .03, .026, 1)), (.15, (.085, .052, .04, 1)), (.45, (.11, .068, .05, 1)),  # noqa: F821
                                        (.7, (.13, .1, .085, 1)), (.85, (.09, .075, .068, 1)), (1.0, (.15, .11, .085, 1))])
    tone = ramp(nt, lk, lumps.outputs["Fac"], [(.3, (.75, .75, .75, 1)), (.7, (1.2, 1.15, 1.1, 1))])  # noqa: F821
    stone = rgb_mix(nt, lk, sc_.outputs[0], tone.outputs[0], 1.0, "MULTIPLY")
    mort_c = ramp(nt, lk, grit.outputs["Fac"], [(.3, (.028, .024, .02, 1)), (.7, (.06, .054, .046, 1))])  # noqa: F821  deep, sooted joints
    col = rgb_mix(nt, lk, mort_c.outputs[0], stone, mortar)
    # old limewash: clinging in flakes on the upper wall, gone where the damp has been
    lw_n = noise(nt, lk, 4.0, 8, .7, tc.outputs["UV"])  # noqa: F821
    z = sep.outputs["Z"]
    up = mrange(nt, lk, z, RZ0 + .9, RZ0 + 1.8)  # noqa: F821
    flake = mrange(nt, lk, lw_n.outputs["Fac"], .5, .56)
    lw = math_(nt, lk, "MULTIPLY", math_(nt, lk, "MULTIPLY", flake, up), math_(nt, lk, "MULTIPLY_ADD", mortar, .5, .5))
    col = rgb_mix(nt, lk, col, (.34, .32, .28), math_(nt, lk, "MULTIPLY", lw, .85))
    # rising damp: dark and wet to about 0.8 m, a tide line of white salts above it, ragged
    tide_n = noise(nt, lk, 3.0, 6, .6, tc.outputs["UV"])  # noqa: F821
    tide_z = math_(nt, lk, "MULTIPLY_ADD", tide_n.outputs["Fac"], .5, RZ0 + .45)  # noqa: F821
    dz = math_(nt, lk, "SUBTRACT", z, tide_z)
    wet = mrange(nt, lk, dz, .05, -.25)
    col = rgb_mix(nt, lk, col, (0, 0, 0), math_(nt, lk, "MULTIPLY", wet, .5))
    salt_band = math_(nt, lk, "MULTIPLY", mrange(nt, lk, dz, -.06, .02), mrange(nt, lk, dz, .2, .04))
    salt_n = noise(nt, lk, 22.0, 6, .7, tc.outputs["UV"])  # noqa: F821
    salt = math_(nt, lk, "MULTIPLY", salt_band, mrange(nt, lk, salt_n.outputs["Fac"], .45, .62))
    col = rgb_mix(nt, lk, col, (.5, .48, .43), math_(nt, lk, "MULTIPLY", salt, .9))
    # streaks run down the stone (water, grime)
    smp = nt.new("ShaderNodeMapping"); smp.inputs["Scale"].default_value = (30.0, 1.2, 1.0)
    lk.new(tc.outputs["UV"], smp.inputs[0])
    st_n = noise(nt, lk, 1.0, 5, .6, smp.outputs[0])  # noqa: F821
    streak = mrange(nt, lk, st_n.outputs["Fac"], .55, .72)
    col = rgb_mix(nt, lk, col, (0, 0, 0), math_(nt, lk, "MULTIPLY", streak, .35))
    lk.new(col, bs.inputs["Base Color"])
    rough = math_(nt, lk, "MULTIPLY_ADD", wet, -.35, .9)
    lk.new(rough, bs.inputs["Roughness"])
    if disp:
        dn = nt.new("ShaderNodeDisplacement")
        dn.inputs["Scale"].default_value, dn.inputs["Midlevel"].default_value = .065, .0
        lk.new(height, dn.inputs["Height"])
        lk.new(dn.outputs[0], out.inputs["Displacement"])
        m.displacement_method = "BOTH"
    else:
        bump = nt.new("ShaderNodeBump")
        bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .8, .03
        lk.new(height, bump.inputs["Height"])
        lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def block_mat(name):
    """The cellar's stones, each its own (Random Per Island): dark reddish brownstone, some grey field stone, a few near
    black; gritty; damp and dark to about 0.8 m with white salts crusted at the tide line; flakes of old limewash
    above; the mortar beds behind sooted dark."""
    m, nt, lk, bs = mat(name)  # noqa: F821
    geo = nt.new("ShaderNodeNewGeometry")
    P = geo.outputs["Position"]
    sep = nt.new("ShaderNodeSeparateXYZ"); lk.new(P, sep.inputs[0])
    rpi = geo.outputs["Random Per Island"]
    pal = ramp(nt, lk, rpi, [(.0, (.03, .022, .02, 1)), (.12, (.075, .045, .035, 1)), (.4, (.105, .062, .046, 1)),  # noqa: F821
                             (.62, (.125, .085, .065, 1)), (.78, (.12, .108, .095, 1)), (.9, (.08, .07, .064, 1)), (1.0, (.15, .1, .075, 1))])
    gr = noise(nt, lk, 38.0, 6, .7, P)  # noqa: F821
    tone = ramp(nt, lk, gr.outputs["Fac"], [(.3, (.7, .7, .7, 1)), (.7, (1.25, 1.2, 1.15, 1))])  # noqa: F821
    blot = noise(nt, lk, 5.0, 6, .6, P)  # noqa: F821
    bt = ramp(nt, lk, blot.outputs["Fac"], [(.35, (.75, .75, .75, 1)), (.65, (1.1, 1.08, 1.05, 1))])  # noqa: F821
    col = rgb_mix(nt, lk, rgb_mix(nt, lk, pal.outputs[0], tone.outputs[0], 1.0, "MULTIPLY"), bt.outputs[0], 1.0, "MULTIPLY")
    # limewash flakes, upper wall
    lw_n = noise(nt, lk, 3.0, 8, .7, P)  # noqa: F821
    lw = math_(nt, lk, "MULTIPLY", mrange(nt, lk, lw_n.outputs["Fac"], .52, .57), mrange(nt, lk, sep.outputs["Z"], RZ0 + 1.0, RZ0 + 1.9))  # noqa: F821
    col = rgb_mix(nt, lk, col, (.3, .285, .25), math_(nt, lk, "MULTIPLY", lw, .8))
    # rising damp and its salts
    tide_n = noise(nt, lk, 1.6, 6, .6, P)  # noqa: F821
    dz = math_(nt, lk, "SUBTRACT", sep.outputs["Z"], math_(nt, lk, "MULTIPLY_ADD", tide_n.outputs["Fac"], .55, RZ0 + .45))  # noqa: F821
    wet = mrange(nt, lk, dz, .05, -.3)
    col = rgb_mix(nt, lk, col, (0, 0, 0), math_(nt, lk, "MULTIPLY", wet, .5))
    salt_n = noise(nt, lk, 18.0, 6, .7, P)  # noqa: F821
    salt = math_(nt, lk, "MULTIPLY", math_(nt, lk, "MULTIPLY", mrange(nt, lk, dz, -.08, .02), mrange(nt, lk, dz, .22, .05)),
                 mrange(nt, lk, salt_n.outputs["Fac"], .42, .6))
    col = rgb_mix(nt, lk, col, (.46, .44, .4), math_(nt, lk, "MULTIPLY", salt, .85))
    lk.new(col, bs.inputs["Base Color"])
    lk.new(math_(nt, lk, "MULTIPLY_ADD", wet, -.4, math_(nt, lk, "MULTIPLY_ADD", gr.outputs["Fac"], .2, .72)), bs.inputs["Roughness"])
    bump = nt.new("ShaderNodeBump"); bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .5, .006
    lk.new(gr.outputs["Fac"], bump.inputs["Height"]); lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def floor_mat(name, heap):
    """Old flags, worn and broken, the joints full of earth; dust laid over all of it, thicker in the corners, coal grit
    trodden out from the heap under the window, a damp patch shining by the north wall."""
    m, nt, lk, bs = mat(name)  # noqa: F821
    out = next(n for n in nt if n.type == "OUTPUT_MATERIAL")
    geo = nt.new("ShaderNodeNewGeometry")
    P = geo.outputs["Position"]
    sep = nt.new("ShaderNodeSeparateXYZ"); lk.new(P, sep.inputs[0])
    wob = noise(nt, lk, 1.2, 3, .5, P)  # noqa: F821
    wv = nt.new("ShaderNodeVectorMath"); wv.operation = "MULTIPLY_ADD"
    lk.new(wob.outputs["Color"], wv.inputs[0]); wv.inputs[1].default_value = (.15, .15, 0); lk.new(P, wv.inputs[2])
    ved = nt.new("ShaderNodeTexVoronoi"); ved.voronoi_dimensions = "2D"; ved.feature = "DISTANCE_TO_EDGE"
    ved.inputs["Scale"].default_value, ved.inputs["Randomness"].default_value = 1.4, .8
    lk.new(wv.outputs[0], ved.inputs["Vector"])
    vor = nt.new("ShaderNodeTexVoronoi"); vor.voronoi_dimensions = "2D"
    vor.inputs["Scale"].default_value, vor.inputs["Randomness"].default_value = 1.4, .8
    lk.new(wv.outputs[0], vor.inputs["Vector"])
    crack = noise(nt, lk, 6.0, 8, .7, P)  # noqa: F821
    joint = mrange(nt, lk, ved.outputs["Distance"], .015, .05)
    rnd = nt.new("ShaderNodeSeparateColor"); lk.new(vor.outputs["Color"], rnd.inputs[0])
    slab = ramp(nt, lk, rnd.outputs[1], [(0, (.035, .032, .03, 1)), (.5, (.06, .055, .05, 1)), (1, (.05, .042, .036, 1))])  # noqa: F821
    grain = noise(nt, lk, 40.0, 5, .7, P)  # noqa: F821
    gt = ramp(nt, lk, grain.outputs["Fac"], [(.3, (.8, .8, .8, 1)), (.7, (1.15, 1.12, 1.08, 1))])  # noqa: F821
    col = rgb_mix(nt, lk, slab.outputs[0], gt.outputs[0], 1.0, "MULTIPLY")
    col = rgb_mix(nt, lk, (.05, .04, .032), col, joint)
    # dust, thick in drifts and along the walls
    dn_ = noise(nt, lk, 2.2, 8, .65, P)  # noqa: F821
    dust = mrange(nt, lk, dn_.outputs["Fac"], .4, .65)
    col = rgb_mix(nt, lk, col, (.2, .185, .165), math_(nt, lk, "MULTIPLY", dust, .7))
    # coal grit trodden out from the heap
    dh = nt.new("ShaderNodeVectorMath"); dh.operation = "DISTANCE"; lk.new(P, dh.inputs[0]); dh.inputs[1].default_value = heap
    coal = math_(nt, lk, "MULTIPLY", mrange(nt, lk, dh.outputs["Value"], 2.4, .6), mrange(nt, lk, crack.outputs["Fac"], .35, .6))
    col = rgb_mix(nt, lk, col, (.015, .014, .013), math_(nt, lk, "MULTIPLY", coal, .85))
    # damp by the north wall: darker and shining a little
    damp = math_(nt, lk, "MULTIPLY", mrange(nt, lk, sep.outputs["Y"], YI - 2.2, YI - .2), mrange(nt, lk, dn_.outputs["Fac"], .5, .35))  # noqa: F821
    col = rgb_mix(nt, lk, col, (0, 0, 0), math_(nt, lk, "MULTIPLY", damp, .45))
    lk.new(col, bs.inputs["Base Color"])
    lk.new(math_(nt, lk, "MULTIPLY_ADD", damp, -.55, math_(nt, lk, "MULTIPLY_ADD", dust, .1, .82)), bs.inputs["Roughness"])
    h = math_(nt, lk, "MULTIPLY", joint, math_(nt, lk, "MULTIPLY_ADD", crack.outputs["Fac"], .5, .5))
    h = math_(nt, lk, "MULTIPLY_ADD", grain.outputs["Fac"], .15, h)
    dsp = nt.new("ShaderNodeDisplacement")
    dsp.inputs["Scale"].default_value, dsp.inputs["Midlevel"].default_value = .014, 0
    lk.new(h, dsp.inputs["Height"]); lk.new(dsp.outputs[0], out.inputs["Displacement"])
    m.displacement_method = "BOTH"
    return m


def wood_mat2(name, base=(.1, .08, .06), axis="X", dust=.8, grey=.35):
    """Old pine and oak gone grey-brown in the dark: grain streaked along the member, water stains, darker in the
    corners, dust laid thick on everything that faces up."""
    m, nt, lk, bs = mat(name)  # noqa: F821
    tc = nt.new("ShaderNodeTexCoord")
    geo = nt.new("ShaderNodeNewGeometry")
    mp = nt.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = {"X": (.05, 1.6, 1.6), "Y": (1.6, .05, 1.6), "Z": (1.6, 1.6, .05)}[axis]
    lk.new(tc.outputs["Object"], mp.inputs[0])
    g1 = noise(nt, lk, 22.0, 10, .62, mp.outputs[0])  # noqa: F821
    g2 = noise(nt, lk, 3.0, 4, .5, tc.outputs["Object"])  # noqa: F821
    b0 = tuple(c * .55 for c in base)
    b1 = tuple(c * 1.35 for c in base)
    gr = ramp(nt, lk, g1.outputs["Fac"], [(.32, (*b0, 1)), (.5, (*base, 1)), (.68, (*b1, 1))])  # noqa: F821
    col = rgb_mix(nt, lk, gr.outputs[0], (.16, .15, .14), grey)                       # silvered
    stain = mrange(nt, lk, g2.outputs["Fac"], .55, .7)
    col = rgb_mix(nt, lk, col, (0, 0, 0), math_(nt, lk, "MULTIPLY", stain, .45))
    ao = nt.new("ShaderNodeAmbientOcclusion"); ao.inputs["Distance"].default_value = .25
    col = rgb_mix(nt, lk, col, (0, 0, 0), math_(nt, lk, "MULTIPLY", math_(nt, lk, "SUBTRACT", 1.0, ao.outputs["AO"]), .35))
    sepn = nt.new("ShaderNodeSeparateXYZ"); lk.new(geo.outputs["Normal"], sepn.inputs[0])
    dn = noise(nt, lk, 9.0, 6, .6, geo.outputs["Position"])  # noqa: F821
    dmask = math_(nt, lk, "MULTIPLY", mrange(nt, lk, sepn.outputs["Z"], .35, .9), mrange(nt, lk, dn.outputs["Fac"], .3, .55))
    col = rgb_mix(nt, lk, col, (.27, .255, .23), math_(nt, lk, "MULTIPLY", dmask, dust))
    lk.new(col, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = .86
    bump = nt.new("ShaderNodeBump"); bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .35, .004
    lk.new(g1.outputs["Fac"], bump.inputs["Height"]); lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def plain(name, rgb, rough=.8, metal=0.0, sheen=0.0):
    m, nt, lk, bs = mat(name)  # noqa: F821
    bs.inputs["Base Color"].default_value = (*rgb, 1)
    bs.inputs["Roughness"].default_value = rough
    bs.inputs["Metallic"].default_value = metal
    return m


def coal_mat(name):
    m, nt, lk, bs = mat(name)  # noqa: F821
    geo = nt.new("ShaderNodeNewGeometry")
    n1 = noise(nt, lk, 30.0, 4, .7, geo.outputs["Position"])  # noqa: F821
    lk.new(mrange(nt, lk, n1.outputs["Fac"], .35, .65, .22, .7), bs.inputs["Roughness"])
    bs.inputs["Base Color"].default_value = (.018, .017, .017, 1)
    return m


def web_sheet_mat(name):
    """Old cobweb hung in sheets, grey with dust: fibrous, mostly holes."""
    m = bpy.data.materials.new(name)  # noqa: F821
    m.use_nodes = True
    nt, lk = m.node_tree.nodes, m.node_tree.links
    bs = nt["Principled BSDF"]
    bs.inputs["Base Color"].default_value = (.42, .41, .39, 1)
    bs.inputs["Roughness"].default_value = .9
    out = nt["Material Output"]
    tc = nt.new("ShaderNodeTexCoord")
    mp = nt.new("ShaderNodeMapping"); mp.inputs["Scale"].default_value = (60.0, 4.0, 1.0)
    lk.new(tc.outputs["UV"], mp.inputs[0])
    n1 = noise(nt, lk, 1.0, 8, .7, mp.outputs[0])  # noqa: F821
    n2 = noise(nt, lk, 5.0, 4, .6, tc.outputs["UV"])  # noqa: F821
    a = math_(nt, lk, "MULTIPLY", mrange(nt, lk, n1.outputs["Fac"], .5, .7), mrange(nt, lk, n2.outputs["Fac"], .3, .6))
    a = math_(nt, lk, "MULTIPLY", a, 1.0)
    tr = nt.new("ShaderNodeBsdfTransparent")
    mx = nt.new("ShaderNodeMixShader")
    lk.new(a, mx.inputs[0]); lk.new(tr.outputs[0], mx.inputs[1]); lk.new(bs.outputs[0], mx.inputs[2])
    lk.new(mx.outputs[0], out.inputs["Surface"])
    return m


WALL = wall_mat("cellar_wall_stone")
WALL_B = wall_mat("cellar_wall_stone_bump", disp=False)
HEAP = D((CX - 1.6, YI - .75, RZ0))  # noqa: F821
FLOOR = floor_mat("cellar_flags", HEAP)
WD = {ax: wood_mat2(f"cellar_wood_{ax}", (.105, .082, .06), ax) for ax in "XYZ"}
PINE = {ax: wood_mat2(f"cellar_pine_{ax}", (.16, .12, .08), ax, dust=.9, grey=.25) for ax in "XYZ"}
DARKW = {ax: wood_mat2(f"cellar_darkwood_{ax}", (.06, .04, .03), ax, dust=.7, grey=.15) for ax in "XYZ"}
IRON = iron_mat("cellar_iron_old")  # noqa: F821
COAL = coal_mat("cellar_coal")
BRICK = plain("cellar_brick", (.16, .07, .05), .9)
RUB = plain("cellar_rubble_stone", (.085, .06, .05), .9)
STRAW = plain("cellar_straw", (.33, .26, .13), .8)
WEB = plain("cellar_web", (.55, .54, .52), .6)
WEBS = web_sheet_mat("cellar_web_sheet")
LIGHTP = plain("cellar_plaster_up", (.32, .29, .25), .9)
# the cut faces that stay (the window's splay, the boarded window's reveal) in the same stone
for nm in ("foundation", "plateau", "foundation_plinth"):
    o = bpy.data.objects.get(nm)  # noqa: F821
    if o:
        for s in o.material_slots:
            if s.material and s.material.name.startswith("stone_cellar"):
                s.material = WALL_B


# ------------------------------------------------------------------ the walls: a relief lining just inside the cut faces
def wall(name, org, u, v, lu, lv, holes=(), step=.03):
    """A dense grid on the wall plane (org + a*u + b*v, metres), facing the room (u x v), with UVs in metres."""
    bm = bmesh.new()  # noqa: F821
    nu, nv = int(lu / step), int(lv / step)
    vid = {}
    for j in range(nv + 1):
        for i in range(nu + 1):
            a, b = lu * i / nu, lv * j / nv
            vid[i, j] = bm.verts.new(org + u * a + v * b)
    uvl = bm.loops.layers.uv.new("UVMap")
    for j in range(nv):
        for i in range(nu):
            a, b = lu * (i + .5) / nu, lv * (j + .5) / nv
            if any(h[0] < a < h[2] and h[1] < b < h[3] for h in holes):
                continue
            f = bm.faces.new((vid[i, j], vid[i + 1, j], vid[i + 1, j + 1], vid[i, j + 1]))
            for lo_, (ii, jj) in zip(f.loops, ((i, j), (i + 1, j), (i + 1, j + 1), (i, j + 1))):
                lo_[uvl].uv = (lu * ii / nu + org.x * .37 + org.y * .53, lv * jj / nv)
    loose = [v_ for v_ in bm.verts if not v_.link_faces]
    bmesh.ops.delete(bm, geom=loose, context="VERTS")  # noqa: F821
    o = ob_from(bm, name, WALL, smooth=True)
    sd = o.modifiers.new("dense", "SUBSURF"); sd.subdivision_type, sd.levels, sd.render_levels = "SIMPLE", 0, 1
    return o


import sys as _sys  # noqa: E402
_sys.path.insert(0, str(HERE))  # noqa: F821
import church_parts as _cp  # noqa: E402
BLOCK = block_mat("cellar_block_stone")


def stone_wall(name, org, ex, ey, length, holes=(), seed=1):
    """Coursed rubble of rock-faced stones (church_parts.ashlar at a cellar's sizes): local x along the wall from org,
    local +y out of the face into the room, z up; the mortar raked deep behind."""
    org = org + ey * .08                                  # proud of the cut face, so the joints go deep behind the arrises
    Mw = Matrix(((ex.x, ey.x, 0, org.x), (ex.y, ey.y, 0, org.y), (0, 0, 1, 0), (0, 0, 0, 1)))  # noqa: F821
    o = _cp.ashlar(Mw, 0, length, RZ0 - .02, RZ1 + .02, .22, holes=holes, seed=seed, name=name, tag="cellar_room",  # noqa: F821
                   courses=(.2, .15, .24, .17, .22, .13, .19), lens=(.2, .62))
    o.data.materials.append(BLOCK)
    return o


stone_wall("cellar_wall_n", D((RX1, YI, 0)), D((-1, 0, 0)), D((0, -1, 0)), RX1 - RX0, seed=41,  # noqa: F821
           holes=[(RX1 - (CX + .68), 2.38, RX1 - (CX - 1.94), RZ1 + 1),  # noqa: F821  the window's splay
                  (RX1 - (-11.0 + .48), 3.36, RX1 - (-11.0 - .48), 4.03)])  # noqa: F821  the boarded window
stone_wall("cellar_wall_s", D((RX0, RY0, 0)), D((1, 0, 0)), D((0, 1, 0)), RX1 - RX0, seed=42)  # noqa: F821
stone_wall("cellar_wall_w", D((RX0, YI, 0)), D((0, -1, 0)), D((1, 0, 0)), YI - RY0, seed=43)  # noqa: F821
stone_wall("cellar_wall_e", D((RX1, RY0, 0)), D((0, 1, 0)), D((-1, 0, 0)), YI - RY0, seed=44)  # noqa: F821
# the floor
bmf = bmesh.new()  # noqa: F821
nu, nv = int((RX1 - RX0) / .04), int((YI - RY0) / .04)  # noqa: F821
fv = {}
for j in range(nv + 1):
    for i in range(nu + 1):
        fv[i, j] = bmf.verts.new((RX0 + (RX1 - RX0) * i / nu, RY0 + (YI - RY0) * j / nv, RZ0 + .002))  # noqa: F821
for j in range(nv):
    for i in range(nu):
        bmf.faces.new((fv[i, j], fv[i + 1, j], fv[i + 1, j + 1], fv[i, j + 1]))
FL = ob_from(bmf, "cellar_floor_flags", FLOOR, smooth=True)
sd = FL.modifiers.new("dense", "SUBSURF"); sd.subdivision_type, sd.levels, sd.render_levels = "SIMPLE", 0, 1

# ------------------------------------------------------------------ the church floor above: joists, boards, the stairwell
SW = (RX0 + .02, 5.2, RX0 + 1.3, 7.35)          # the stairwell in the floor above: x0, y0, x1, y1  # noqa: F821
# cut it through the foundation slab over the room
_c = bpy.data.objects.new("_sw_cut", bpy.data.meshes.new("_sw_cut"))  # noqa: F821
_bm = bmesh.new()  # noqa: F821
bx(_bm, SW[0], SW[1], RZ1 - .2, SW[2], SW[3], RZ1 + .6)  # noqa: F821
_bm.to_mesh(_c.data); _bm.free()
sc.collection.objects.link(_c)  # noqa: F821
for nm in ("foundation",):
    t_ = bpy.data.objects[nm]  # noqa: F821
    md_ = t_.modifiers.new("sw", "BOOLEAN"); md_.operation, md_.object, md_.solver = "DIFFERENCE", _c, "EXACT"
    with bpy.context.temp_override(object=t_, active_object=t_):  # noqa: F821
        bpy.ops.object.modifier_apply(modifier=md_.name)  # noqa: F821
bpy.data.objects.remove(_c, do_unlink=True)  # noqa: F821
# joists, N-S, at 400 centres, 75 x 250; trimmed round the stairwell; the header over the window is the clay's
bm = bmesh.new()  # noqa: F821
x = RX0 + .2  # noqa: F821
k = 0
while x < RX1 - .1:  # noqa: F821
    if SW[0] - .05 < x < SW[2] + .05:
        bx(bm, x - .0375, RY0, RZ1 - .25, x + .0375, SW[1] - .08, RZ1)  # noqa: F821
        bx(bm, x - .0375, SW[3] + .08, RZ1 - .25, x + .0375, YI - .14, RZ1)  # noqa: F821
    else:
        bx(bm, x - .0375 + RR.uniform(-.01, .01), RY0, RZ1 - .25 + RR.uniform(-.015, .01), x + .0375, YI - .14, RZ1)  # noqa: F821
    x += .4
    k += 1
JO = ob_from(bm, "cellar_joists", WD["Y"], bev=.006)
bm = bmesh.new()  # noqa: F821
for yy in (SW[1] - .08, SW[3]):                        # the trimmers either side of the stairwell
    bx(bm, RX0, yy, RZ1 - .25, SW[2] + .1, yy + .08, RZ1)  # noqa: F821
bx(bm, SW[2] + .02, SW[1] - .08, RZ1 - .25, SW[2] + .1, SW[3] + .08, RZ1)  # noqa: F821
# the summer beam across the room on two posts, and its posts
bx(bm, RX0, 4.35, RZ1 - .55, RX1, 4.6, RZ1 - .25)  # noqa: F821
TR = ob_from(bm, "cellar_beams", DARKW["X"], bev=.008)
bm = bmesh.new()  # noqa: F821
for px in (-10.4, -6.6):
    bx(bm, px - .1, 4.37, RZ0, px + .1, 4.57, RZ1 - .55)  # noqa: F821
    bx(bm, px - .22, 4.42, RZ1 - .75, px + .22, 4.52, RZ1 - .55, T(0, 0, 0))  # noqa: F821  a bolster on top
PO = ob_from(bm, "cellar_posts", DARKW["Z"], bev=.01)
# the floorboards seen between the joists: 150 wide, E-W, with gaps, a few split; none over the stairwell
bm = bmesh.new()  # noqa: F821
y = RY0  # noqa: F821
while y < YI:  # noqa: F821
    w_ = RR.uniform(.13, .17)
    if SW[1] - .02 < y + w_ / 2 < SW[3] + .02:
        bx(bm, SW[2] + .1, y, RZ1 - .0, RX1, y + w_ - .006, RZ1 + .025)  # noqa: F821
    else:
        bx(bm, RX0, y, RZ1 - .0 + RR.uniform(-.004, 0), RX1, y + w_ - .006, RZ1 + .025)  # noqa: F821
    y += w_
BO = ob_from(bm, "cellar_boards", WD["X"])
# the boarded window from inside: four rough planks nailed across the opening, gapped, one split and sagging
bm = bmesh.new()  # noqa: F821
zb = 3.3
for i, hb in enumerate((.19, .16, .2, .17)):
    t_ = T(0, 0, 0, ry=(math.radians(3.5) if i == 2 else RR.uniform(-.015, .015)))  # noqa: F821
    bx(bm, -11.0 - .62, YI - .13, zb, -11.0 + .62, YI - .1, zb + hb, Matrix.Translation((-11.0, 0, zb)) @ t_ @ Matrix.Translation((11.0, 0, -zb)))  # noqa: F821
    zb += hb + RR.uniform(.03, .045)
ob_from(bm, "cellar_window_boards", WD["X"], bev=.004)
# what lies on the floor: fallen plaster and mortar, a few sheets of old paper, glass from the window, a tin cup
bm = bmesh.new()  # noqa: F821
for i in range(220):
    p = D((RR.uniform(RX0 + .3, RX1 - .3), RR.uniform(RY0 + .3, YI - .3), RZ0))  # noqa: F821
    if RR.random() < .5:                                  # crumbs along the walls' feet
        side = RR.randrange(4)
        p = D((RX0 + .14 + RR.uniform(0, .25), p.y, RZ0)) if side == 0 else D((RX1 - .14 - RR.uniform(0, .25), p.y, RZ0)) if side == 1 else \
            D((p.x, RY0 + .14 + RR.uniform(0, .25), RZ0)) if side == 2 else D((p.x, YI - .14 - RR.uniform(0, .25), RZ0))  # noqa: F821
    s = RR.uniform(.012, .045)
    vs = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)["verts"]  # noqa: F821
    for v in vs:
        v.co = D((p.x + v.co.x * RR.uniform(.8, 1.4), p.y + v.co.y * RR.uniform(.8, 1.4), RZ0 + s * .3 + v.co.z * .45))  # noqa: F821
ob_from(bm, "cellar_crumbs", RUB)
PAPER = plain("cellar_paper", (.36, .32, .24), .85)
bm = bmesh.new()  # noqa: F821
for (px, py, rz, w, h) in ((-10.7, 5.9, .4, .2, .27), (-10.95, 6.15, 1.3, .19, .25), (-9.3, 6.6, -.5, .2, .26), (-11.6, 4.0, .9, .27, .2)):
    vs = [bm.verts.new((px + math.cos(rz) * a - math.sin(rz) * b, py + math.sin(rz) * a + math.cos(rz) * b, RZ0 + .006 + .01 * (a * a)))  # noqa: F821
          for a, b in ((-w / 2, -h / 2), (w / 2, -h / 2), (w / 2, h / 2), (-w / 2, h / 2))]
    bm.faces.new(vs)
ob_from(bm, "cellar_papers", PAPER)
# the stairwell's shaft above the hole, up to a landing door in the church (lit from beyond)
bm = bmesh.new()  # noqa: F821
bx(bm, SW[0] - .1, SW[1] - .1, RZ1, SW[0], SW[3] + .1, RZ1 + 2.6)  # noqa: F821
bx(bm, SW[0], SW[1] - .1, RZ1, SW[2], SW[1], RZ1 + 2.6)  # noqa: F821
bx(bm, SW[2], SW[1] - .1, RZ1 + .05, SW[2] + .1, SW[3] + .1, RZ1 + 2.6)  # noqa: F821
bx(bm, SW[0], SW[1] - .1, RZ1 + 2.6, SW[2] + .1, SW[3] + .1, RZ1 + 2.7)  # noqa: F821
SH = ob_from(bm, "cellar_stairwell", LIGHTP)

# ------------------------------------------------------------------ the old stair up the west end
NST, RISE = 12, (RZ1 - RZ0) / 12  # noqa: F821
GO, Y_S = .25, 4.25
SX0, SX1 = RX0 + .16, RX0 + 1.08  # noqa: F821
STAIR_TOP = D((SX0 + .45, Y_S + (NST - 1) * GO, RZ1))  # noqa: F821
ang = math.atan2(RZ1 - RZ0, NST * GO)  # noqa: F821
L_ = math.hypot(RZ1 - RZ0, NST * GO) + .25  # noqa: F821
bm = bmesh.new()  # noqa: F821
for xs in (SX0, SX1 - .05):
    bx(bm, 0, -.05, -.17, .06, L_, .15, T(xs, Y_S - .32, RZ0 - .15, rx=ang))  # noqa: F821  stringers along the slope, 60 x 320, carrying the treads
STR = ob_from(bm, "cellar_stringers", DARKW["Y"], bev=.006)
bm = bmesh.new()  # noqa: F821
for k in range(1, NST):
    z = RZ0 + k * RISE  # noqa: F821
    y0 = Y_S + (k - 1) * GO
    if k in (4, 9):                                        # gone
        continue
    if k == 7:                                             # split, hanging from one end
        bx(bm, 0, 0, -.032, SX1 - SX0 - .1, .27, 0, T(SX0 + .05, y0, z - .02, ry=math.radians(-24), rz=math.radians(4)))
        continue
    bx(bm, SX0 + .02, y0 - .02, z - .05, SX1 - .02, y0 + .27, z)
TRD = ob_from(bm, "cellar_treads", DARKW["X"], bev=.01)
# the handrail on the open side: a newel at the foot, a rail up the slope, square balusters, two gone, one hanging
bm = bmesh.new()  # noqa: F821
bx(bm, SX1 - .02, Y_S - .35, RZ0, SX1 + .07, Y_S - .26, RZ0 + 1.12)  # noqa: F821
rail_len = math.hypot((NST - 1) * GO + .3, (RZ1 - RZ0)) + .2  # noqa: F821
bx(bm, -.03, 0, -.03, .03, rail_len, .03, T(SX1 + .025, Y_S - .3, RZ0 + 1.1, rx=ang))  # noqa: F821
for k in range(1, NST - 1):
    if k in (3, 8):
        continue
    yb = Y_S + (k - 1) * GO + .12
    zb = RZ0 + k * RISE  # noqa: F821
    top = RZ0 + 1.1 + (yb - (Y_S - .3)) * math.tan(ang)  # noqa: F821
    if k == 5:
        bx(bm, -.016, -.016, 0, .016, .016, top - zb - .05, T(SX1 + .025, yb, zb, rx=math.radians(28)))
        continue
    bx(bm, SX1 + .01, yb - .016, zb, SX1 + .042, yb + .016, top)
HR = ob_from(bm, "cellar_handrail", DARKW["Z"], bev=.004)

# ------------------------------------------------------------------ barrels
def barrel(name, base, H=.86, r0=.24, rm=.29, lying=False, rz=0.0, staves=18):
    bm = bmesh.new()  # noqa: F821
    nz = 10
    for s in range(staves):
        a0, a1 = 2 * math.pi * s / staves + .006, 2 * math.pi * (s + 1) / staves - .006  # noqa: F821
        rows = []
        for j in range(nz + 1):
            zz = H * j / nz
            r = r0 + (rm - r0) * math.sin(math.pi * j / nz) + RR.uniform(-.002, .002)  # noqa: F821
            rows.append([bm.verts.new((r * math.cos(a), r * math.sin(a), zz)) for a in (a0, a1)])
        for j in range(nz):
            bm.faces.new((rows[j][0], rows[j][1], rows[j + 1][1], rows[j + 1][0]))
    o = ob_from(bm, name, PINE["Z"], smooth=True)
    so = o.modifiers.new("thick", "SOLIDIFY"); so.thickness, so.offset = .02, -1
    # heads, sunk in the chime
    bm = bmesh.new()  # noqa: F821
    for zz in (.03, H - .03):
        r = r0 + (rm - r0) * math.sin(math.pi * zz / H) - .015  # noqa: F821
        c = bmesh.ops.create_circle(bm, cap_ends=True, segments=staves, radius=r)["verts"]  # noqa: F821
        for v in c:
            v.co.z = zz
    hd = ob_from(bm, name + "_heads", PINE["X"])
    # hoops
    bm = bmesh.new()  # noqa: F821
    for zz in (.05, .17, H - .17, H - .05, H * .38, H * .62):
        r = r0 + (rm - r0) * math.sin(math.pi * zz / H) + .003  # noqa: F821
        vs = []
        for i in range(48):
            a = 2 * math.pi * i / 48  # noqa: F821
            vs.append([bm.verts.new((r * math.cos(a), r * math.sin(a), zz + dz)) for dz in (-.018, .018)])
        for i in range(48):
            a, b = vs[i], vs[(i + 1) % 48]
            bm.faces.new((a[0], b[0], b[1], a[1]))
    hp = ob_from(bm, name + "_hoops", IRON, smooth=True)
    so = hp.modifiers.new("thick", "SOLIDIFY"); so.thickness, so.offset = .004, 1
    M_ = T(base.x, base.y, base.z + (rm if lying else 0), rz=rz, ry=math.pi / 2 if lying else 0)  # noqa: F821
    for x_ in (o, hd, hp):
        x_.matrix_world = M_ @ (Matrix.Translation((0, 0, -H / 2)) if lying else Matrix())  # noqa: F821
    return o


barrel("cellar_barrel_a", D((RX1 - .55, RY0 + .5, RZ0)))  # noqa: F821
barrel("cellar_barrel_b", D((RX1 - 1.15, RY0 + .42, RZ0)), H=.8, r0=.22, rm=.27, rz=.4)  # noqa: F821
barrel("cellar_barrel_c", D((-9.3, RY0 + .95, RZ0)), lying=True, rz=math.radians(70))  # noqa: F821


# ------------------------------------------------------------------ slatted crates (one burst open, straw spilling)
def crate(name, M_, X=.32, Y=.24, Z=.4, broken=False, lid=0):
    bm = bmesh.new()  # noqa: F821
    t, gap = .016, .022
    bh = (Z - 2 * gap) / 3
    for i in range(3):
        z0 = i * (bh + gap)
        for (x0, y0, x1, y1, miss) in ((-X, -Y, X, -Y + t, broken and i == 2), (-X, Y - t, X, Y, False),
                                       (-X, -Y + t, -X + t, Y - t, broken and i == 1), (X - t, -Y + t, X, Y - t, False)):
            if miss:
                continue
            bx(bm, x0, y0, z0 + RR.uniform(-.004, .004), x1, y1, z0 + bh, M_)
    bx(bm, -X + t, -Y + t, 0, X - t, Y - t, t, M_)
    for sx in (-1, 1):
        for sy in (-1, 1):
            xa = (X - t - .035, X - t) if sx > 0 else (-X + t, -X + t + .035)
            ya = (Y - t - .035, Y - t) if sy > 0 else (-Y + t, -Y + t + .035)
            bx(bm, xa[0], ya[0], 0, xa[1], ya[1], Z, M_)
    if lid == 1:                                            # its lid on, two boards
        for j in range(2):
            bx(bm, -X, -Y + j * Y, Z, X, -Y + (j + 1) * Y - .01, Z + t, M_)
    elif lid == 2:                                          # a lid board shoved askew
        bx(bm, -X, -Y * .6, Z, X, Y * .3, Z + t, M_ @ T(.08, .05, .004, rz=.35))
    ob_from(bm, name, PINE["X"], bev=.003)
    if broken:                                              # straw out of the burst side and on the floor
        bm = bmesh.new()  # noqa: F821
        for i in range(700):
            if i < 350:
                p = M_ @ D((RR.uniform(-X, X), RR.uniform(-Y, Y), RR.uniform(.02, Z * .85)))  # noqa: F821
            else:
                rr = RR.uniform(0, 1) ** .5 * .55
                a = RR.uniform(0, 6.283)
                p = M_ @ D((math.cos(a) * rr * 1.3, -Y - .15 + math.sin(a) * rr * .8, 0)) + D((0, 0, .003))  # noqa: F821
                p.z = RZ0 + .004 + RR.uniform(0, .02)  # noqa: F821
            a, b = RR.uniform(0, 6.283), RR.uniform(-.6, .6)
            L = RR.uniform(.06, .18)
            d = D((math.cos(a) * math.cos(b), math.sin(a) * math.cos(b), math.sin(b) * .5)) * L  # noqa: F821
            pts = [p, p + d * .5 + D((0, 0, RR.uniform(-.01, .01))), p + d]
            vs = [bm.verts.new(q) for q in pts]
            for u_, v_ in zip(vs, vs[1:]):
                bm.edges.new((u_, v_))
        o = ob_from(bm, name + "_straw", STRAW)
        o.data.materials.clear()
        cu = o  # strands as thin skin: convert edges to a curve-like skin via the wireframe-free route: a SKIN would be heavy
        sk = cu.modifiers.new("skin", "SKIN")
        for sv in cu.data.skin_vertices[0].data:
            sv.radius = (.0012, .0012)
        cu.data.materials.append(STRAW)


crate("cellar_crate_a", T(-6.0, RY0 + .45, RZ0, rz=.05), lid=1)  # noqa: F821
crate("cellar_crate_b", T(-6.0, RY0 + .47, RZ0 + .4 + .018, rz=-.08), lid=2)  # noqa: F821
crate("cellar_crate_c", T(-6.75, RY0 + .5, RZ0, rz=.25), broken=True)  # noqa: F821
crate("cellar_crate_d", T(-7.45, RY0 + .42, RZ0, rz=-.12), lid=0)  # noqa: F821
crate("cellar_crate_e", T(-9.6, RY0 + .55, RZ0, rz=.5), lid=1)  # noqa: F821


# ------------------------------------------------------------------ the long boxes: two pine coffins of the sect, one lid slid off
def coffin(name, M_, L=1.9, W=.58, Hh=.42, lid_off=0.0):
    sh = [(0, -W * .32), (L * .27, -W / 2), (L, -W * .33), (L, W * .33), (L * .27, W / 2), (0, W * .32)]   # head at x=0... foot at L
    bm = bmesh.new()  # noqa: F821
    t = .022

    def ring(z, inset=0.0):
        return [bm.verts.new(M_ @ D((x + (inset if x < L * .5 else -inset), y * (1 - inset * 2 / W), z))) for x, y in sh]  # noqa: F821
    # walls: outer and inner, a floor
    o0, o1, i0, i1 = ring(0), ring(Hh), ring(t, t), ring(Hh, t)
    for a, b in ((o0, o1), (i1, i0)):
        for i in range(6):
            j = (i + 1) % 6
            bm.faces.new((a[i], a[j], b[j], b[i]))
    for i in range(6):
        j = (i + 1) % 6
        bm.faces.new((o1[i], o1[j], i1[j], i1[i]))
    bm.faces.new(list(reversed(o0)))
    bm.faces.new(i0)
    ob_from(bm, name, COFW, bev=.004)
    bm = bmesh.new()  # noqa: F821
    Ml = M_ @ T(lid_off * .55, lid_off * .32, Hh + (0 if lid_off == 0 else .01), rz=lid_off * .45)
    lv0 = [bm.verts.new(Ml @ D((x, y, 0))) for x, y in sh]  # noqa: F821
    lv1 = [bm.verts.new(Ml @ D((x, y, .028))) for x, y in sh]  # noqa: F821
    for i in range(6):
        j = (i + 1) % 6
        bm.faces.new((lv0[i], lv0[j], lv1[j], lv1[i]))
    bm.faces.new(lv1)
    bm.faces.new(list(reversed(lv0)))
    ob_from(bm, name + "_lid", COFW, bev=.004)


COFW = wood_mat2("cellar_coffin_wood", (.085, .06, .042), "X", dust=.55, grey=.2)   # old stained pine, gone dark
coffin("cellar_coffin_a", T(-11.15, RY0 + .45, RZ0, rz=.02))  # noqa: F821
# beside it on the floor, the lid slid off askew
coffin("cellar_coffin_b", T(-8.95, RY0 + 1.1, RZ0, rz=math.pi + .1), lid_off=.8)  # noqa: F821


# ------------------------------------------------------------------ broken chairs heaped by the posts, a pew's end leaning
def chair(name, M_, broken=0):
    bm = bmesh.new()  # noqa: F821
    S = .42
    bx(bm, -.21, -.2, S - .03, .21, .2, S, M_)
    for i, (x, y) in enumerate(((-.18, -.17), (.18, -.17), (-.18, .17), (.18, .17))):
        if broken == 1 and i == 1:
            bx(bm, x - .016, y - .016, S - .25, x + .016, y + .016, S - .03, M_)
            continue
        bx(bm, x - .016, y - .016, 0, x + .016, y + .016, S - .03, M_)
    for x in (-.18, .18):
        bx(bm, x - .016, .155, S, x + .016, .19, S + .45, M_ @ T(0, 0, 0, rx=-.08))
    for k in range(3 if broken != 2 else 1):
        z = S + .16 + k * .11
        bx(bm, -.17, .16, z, .17, .18, z + .05, M_ @ T(0, 0, 0, rx=-.08))
    bx(bm, -.18, -.17, .12, .18, -.15, .14, M_)
    ob_from(bm, name, DARKW["X"], bev=.003)


chair("cellar_chair_a", T(-9.9, 4.95, RZ0, rz=.6))  # noqa: F821
chair("cellar_chair_b", T(-9.75, 5.05, RZ0 + .42, rz=2.6, rx=.18), broken=2)  # noqa: F821
chair("cellar_chair_c", T(-9.35, 4.75, RZ0 + .2, rz=-.9, ry=1.45), broken=1)  # noqa: F821
chair("cellar_chair_d", T(-8.85, 4.55, RZ0, rz=-2.4))  # noqa: F821
bm = bmesh.new()  # noqa: F821
bx(bm, 0, 0, 0, .05, .5, .98, T(RX0 + .05, RY0 + 1.6, RZ0, rx=-.18, rz=.08))  # noqa: F821  a pew end against the wall
bx(bm, 0, 0, 0, 1.9, .05, .55, T(-9.9, RY0 + .08, RZ0, rx=-.22))  # noqa: F821  a pew back leaning on the south wall
ob_from(bm, "cellar_pew_parts", DARKW["X"], bev=.006)

# ------------------------------------------------------------------ the heap under the window: coal, broken stone and brick; the plank down
for kind, n_, mt in (("coal", 150, COAL), ("stone", 40, RUB), ("brick", 18, BRICK)):
    bm = bmesh.new()  # noqa: F821
    for i in range(n_):
        a, r = RR.uniform(0, 6.283), RR.uniform(0, 1) ** .7 * 1.15
        p = HEAP + D((math.cos(a) * r * 1.6, math.sin(a) * r * .65, 0))  # noqa: F821
        p.y = min(p.y, YI - .1)  # noqa: F821
        hgt = max(0, .75 * (1 - r / 1.15) ** 1.3)
        s = RR.uniform(.035, .1) if kind == "coal" else RR.uniform(.05, .14)
        M_ = T(p.x, p.y, RZ0 + hgt * RR.uniform(.7, 1) + s * .35, rz=RR.uniform(0, 6.3), rx=RR.uniform(0, 6.3), ry=RR.uniform(0, 6.3))  # noqa: F821
        if kind == "brick":
            bx(bm, -.11 * (1 if i % 2 else .55), -.05, -.032, .11, .05, .032, M_)
            continue
        vs = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)["verts"]  # noqa: F821
        sq = D((RR.uniform(.8, 1.4), RR.uniform(.7, 1.1), RR.uniform(.45, .8)))  # noqa: F821
        for v in vs:
            q = D((v.co.x * sq.x, v.co.y * sq.y, v.co.z * sq.z))  # noqa: F821
            q *= RR.uniform(.78, 1.12)
            v.co = M_ @ q
    o = ob_from(bm, f"cellar_heap_{kind}", mt, bev=.004 if kind == "brick" else 0)
bm = bmesh.new()  # noqa: F821
bx(bm, -.13, -.016, 0, .13, .016, 2.25, T(CX - .3, YI - 1.18, RZ0 + .02, rx=math.radians(-28), rz=math.radians(-6)))  # noqa: F821
ob_from(bm, "cellar_plank_down", WD["Z"], bev=.006)
# loose coal and grit trodden across the floor
bm = bmesh.new()  # noqa: F821
for i in range(400):
    a, r = RR.uniform(0, 6.283), RR.uniform(.6, 3.2)
    p = HEAP + D((math.cos(a) * r * 1.4, math.sin(a) * r * .7, 0))  # noqa: F821
    if not (RX0 + .1 < p.x < RX1 - .1 and RY0 + .1 < p.y < YI - .1):  # noqa: F821
        continue
    s = RR.uniform(.008, .025)
    vs = bmesh.ops.create_icosphere(bm, subdivisions=1, radius=s)["verts"]  # noqa: F821
    for v in vs:
        v.co = D((p.x + v.co.x, p.y + v.co.y, RZ0 + s * .5 + v.co.z * .6))  # noqa: F821
ob_from(bm, "cellar_grit", COAL)


# ------------------------------------------------------------------ cobwebs: sheets in the corners and between the joists, strands everywhere
def sheet(a, b, c, sag=.08):
    """a dusty web hung from a to b, its belly dragged down toward c."""
    bm = bmesh.new()  # noqa: F821
    uvl = bm.loops.layers.uv.new("UVMap")
    n = 6
    grid = {}
    for i in range(n + 1):
        for j in range(n + 1 - i):
            u, v = i / n, j / n
            p = a + (b - a) * u + (c - a) * v
            p.z -= sag * math.sin(math.pi * u) * math.sin(math.pi * min(1, v * 1.5))  # noqa: F821
            grid[i, j] = bm.verts.new(p)
    for i in range(n):
        for j in range(n - i):
            tris = [(grid[i, j], grid[i + 1, j], grid[i, j + 1])]
            if j < n - i - 1:
                tris.append((grid[i + 1, j], grid[i + 1, j + 1], grid[i, j + 1]))
            for tri in tris:
                f = bm.faces.new(tri)
                for lo_ in f.loops:
                    q = lo_.vert.co
                    lo_[uvl].uv = ((q - a).length, (q - a).dot((c - a).normalized()))
    ob_from(bm, f"cellar_websheet_{len(bpy.data.objects)}", WEBS, smooth=True)  # noqa: F821


jx = [RX0 + .2 + .4 * i for i in range(20) if RX0 + .2 + .4 * i < RX1 - .1]  # noqa: F821
zj = RZ1 - .25  # noqa: F821
for i in range(16):
    k = RR.randrange(len(jx) - 1)
    yy = RR.choice((RR.uniform(RY0 + .05, RY0 + .9), RR.uniform(YI - 1.2, YI - .2), RR.uniform(RY0, YI)))  # noqa: F821
    a = D((jx[k] + .04, yy, zj + RR.uniform(0, .15)))  # noqa: F821
    b = D((jx[k + 1] - .04, yy + RR.uniform(-.3, .3), zj + RR.uniform(0, .15)))  # noqa: F821
    c = D(((a.x + b.x) / 2 + RR.uniform(-.1, .1), yy + RR.uniform(-.5, .5), RZ1 - .02))  # noqa: F821
    sheet(a, b, c, RR.uniform(.05, .18))
for (cx_, cy_) in ((RX0, RY0), (RX0, YI), (RX1, RY0)):  # noqa: F821
    sx_, sy_ = (1 if cx_ == RX0 else -1), (1 if cy_ == RY0 else -1)  # noqa: F821
    a = D((cx_ + sx_ * .02, cy_ + sy_ * .02, RZ1 - .28))  # noqa: F821
    sheet(a, a + D((sx_ * .7, 0, -.25)), a + D((0, sy_ * .7, -.2)), .1)  # noqa: F821
# under the stair, the stair's rail, a chair, the posts
sheet(D((SX0 + .05, Y_S + 1.0, RZ0 + .9)), D((SX1 - .05, Y_S + 1.6, RZ0 + 1.4)), D((SX0 + .1, Y_S + 1.1, RZ0 + .02)), .12)  # noqa: F821
sheet(D((-10.5, 4.42, RZ1 - .6)), D((-10.3, 4.6, RZ0 + 1.2)), D((-10.4, 4.0, RZ1 - .58)), .06)  # noqa: F821
sheet(D((-6.7, 4.42, RZ1 - .6)), D((-6.5, 4.4, RZ0 + 1.6)), D((-6.6, 4.9, RZ1 - .58)), .05)  # noqa: F821
bm = bmesh.new()  # noqa: F821
anchors = []
for x_ in jx:
    for _ in range(8):
        anchors.append(D((x_ + RR.choice((-.038, .038)), RR.uniform(RY0, YI), zj + RR.uniform(0, .22))))  # noqa: F821
for _ in range(60):
    anchors.append(D((RR.uniform(SX0, SX1 + .1), RR.uniform(Y_S, Y_S + 2.8), RR.uniform(RZ0 + .3, RZ1 - .2))))  # noqa: F821
for i in range(520):
    a = RR.choice(anchors)
    b = a + D((RR.uniform(-.6, .6), RR.uniform(-.6, .6), RR.uniform(-.5, .1)))  # noqa: F821
    mid = (a + b) / 2 + D((0, 0, -.06 * (a - b).length))  # noqa: F821
    vs = [bm.verts.new(q) for q in (a, mid, b)]
    bm.edges.new((vs[0], vs[1])); bm.edges.new((vs[1], vs[2]))
wo = ob_from(bm, "cellar_web_strands", WEB)
sk = wo.modifiers.new("skin", "SKIN")
for sv in wo.data.skin_vertices[0].data:
    sv.radius = (.0006, .0006)
for o in bpy.data.objects:  # noqa: F821
    if o.name.startswith(("cellar_web",)):
        o.visible_shadow = False

# ------------------------------------------------------------------ light
# the church's evening light from the landing above, down the stairwell
ld = bpy.data.lights.new("cellar_stair_light", "AREA")  # noqa: F821
ld.shape, ld.size, ld.size_y = "RECTANGLE", SW[2] - SW[0] - .1, SW[3] - SW[1] - .1
ld.energy, ld.color = float(os.environ.get("STAIRL", 380.0)), (1.0, .63, .36)  # noqa: F821
ld.spread = math.radians(70)  # noqa: F821
lo = bpy.data.objects.new("cellar_stair_light", ld)  # noqa: F821
lo.location = ((SW[0] + SW[2]) / 2, (SW[1] + SW[3]) / 2 + .2, RZ1 + 2.5)  # noqa: F821
lo.rotation_euler = D((0, -.15, -1)).to_track_quat("-Z", "Y").to_euler()  # noqa: F821
sc.collection.objects.link(lo)  # noqa: F821
# a dim cool fill from the open window behind the eye, so the dark keeps its shapes
ld = bpy.data.lights.new("cellar_fill", "AREA")  # noqa: F821
ld.shape, ld.size, ld.size_y, ld.energy, ld.color = "RECTANGLE", 1.0, .8, float(os.environ.get("FILLC", 18.0)), (.55, .62, .85)  # noqa: F821
lo = bpy.data.objects.new("cellar_fill", ld)  # noqa: F821
lo.location = (CX, YI - .4, ZT - .2)  # noqa: F821
lo.rotation_euler = D((-.6, -1, -.5)).to_track_quat("-Z", "Y").to_euler()  # noqa: F821
lo.visible_camera = False
sc.collection.objects.link(lo)  # noqa: F821
# sunset through the boarded window's gaps: a low sun-coloured spot outside it, so the blades fall across the room
ld = bpy.data.lights.new("cellar_slits", "SPOT")  # noqa: F821
ld.energy, ld.spot_size, ld.spot_blend, ld.color, ld.shadow_soft_size = float(os.environ.get("SLITL", 9000.0)), math.radians(16), .1, (1.0, .52, .24), .02  # noqa: F821
lo = bpy.data.objects.new("cellar_slits", ld)  # noqa: F821
_wc = D((-11.0, YF - .3, 3.69))                                  # noqa: F821  the boarded window's middle
_dn = (D((-9.7, 3.95, RZ0 + .45)) - _wc).normalized()              # noqa: F821  where the blades land
lo.location = _wc - _dn * 5.0
lo.rotation_euler = _dn.to_track_quat("-Z", "Y").to_euler()
sc.collection.objects.link(lo)  # noqa: F821
# and down the stairwell: a beam from the landing door onto the treads and the floor at the stair's foot
ld = bpy.data.lights.new("cellar_stair_beam", "SPOT")  # noqa: F821
ld.energy, ld.spot_size, ld.spot_blend, ld.color, ld.shadow_soft_size = float(os.environ.get("BEAML", 2500.0)), math.radians(38), .5, (1.0, .6, .32), .15  # noqa: F821
lo = bpy.data.objects.new("cellar_stair_beam", ld)  # noqa: F821
lo.location = (SW[2] - .1, SW[3] - .05, RZ1 + 2.3)  # noqa: F821
lo.rotation_euler = (D((SX0 + .6, Y_S + .6, RZ0)) - lo.location).to_track_quat("-Z", "Y").to_euler()  # noqa: F821
sc.collection.objects.link(lo)  # noqa: F821
# dust in the air
bm = bmesh.new()  # noqa: F821
bx(bm, RX0 + .03, RY0 + .03, RZ0 + .01, RX1 - .03, YI - .03, RZ1 + 2.5)  # noqa: F821
air = ob_from(bm, "cellar_air", None)
vm = bpy.data.materials.new("cellar_air")  # noqa: F821
vm.use_nodes = True
vnt = vm.node_tree
vnt.nodes.remove(vnt.nodes["Principled BSDF"])
pv = vnt.nodes.new("ShaderNodeVolumePrincipled")
pv.inputs["Density"].default_value = float(os.environ.get("AIRD", .05))  # noqa: F821
pv.inputs["Anisotropy"].default_value = .5
pv.inputs["Color"].default_value = (.9, .86, .8, 1)
vnt.links.new(pv.outputs[0], vnt.nodes["Material Output"].inputs["Volume"])
air.data.materials.append(vm)
air.visible_shadow = False

STAIR_PT = D((SX0 + .5, Y_S + 8 * GO, RZ0 + 9 * RISE + .1))  # noqa: F821
print("CELLAR ROOM built", len(bpy.data.objects))  # noqa: F821
