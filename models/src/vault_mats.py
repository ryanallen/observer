"""The vault's materials: Codex's tileable photos box-projected in metres (vault_tex/), procedural stand-ins where a
photo is missing, and the clay. Shared by build_vault.py and sheet_vault_models.py. Set vault_mats.STAGE first."""
import os
from pathlib import Path
import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
STAGE = os.environ.get("STAGE", "clay")


# ------------------------------------------------------------------ materials
MATS = {}


def mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    return m, nt.nodes, nt.links, nt.nodes["Principled BSDF"]


def noise(nt, lk, scale, detail=6, rough=.6, vec=None):
    n = nt.new("ShaderNodeTexNoise")
    n.inputs["Scale"].default_value, n.inputs["Detail"].default_value, n.inputs["Roughness"].default_value = scale, detail, rough
    if vec is not None:
        lk.new(vec, n.inputs["Vector"])
    return n


def ramp(nt, lk, src, stops):
    r = nt.new("ShaderNodeValToRGB")
    cr = r.color_ramp
    cr.elements[0].position, cr.elements[0].color = stops[0][0], (*stops[0][1], 1)
    cr.elements[1].position, cr.elements[1].color = stops[-1][0], (*stops[-1][1], 1)
    for p, c in stops[1:-1]:
        cr.elements.new(p).color = (*c, 1)
    lk.new(src, r.inputs[0])
    return r


def mixc(nt, lk, a, b, fac, mode="MIX"):
    m = nt.new("ShaderNodeMix")
    m.data_type, m.blend_type = "RGBA", mode
    if isinstance(fac, float):
        m.inputs["Factor"].default_value = fac
    else:
        lk.new(fac, m.inputs["Factor"])
    lk.new(a, m.inputs[6])
    lk.new(b, m.inputs[7])
    return m.outputs[2]


def math_node(nt, lk, op, a, b=None, v=None):
    m = nt.new("ShaderNodeMath")
    m.operation = op
    lk.new(a, m.inputs[0]) if not isinstance(a, float) else None
    if isinstance(a, float):
        m.inputs[0].default_value = a
    if b is not None:
        lk.new(b, m.inputs[1])
    elif v is not None:
        m.inputs[1].default_value = v
    return m.outputs[0]


def grime(nt, lk, col, pos, ao_dist=.25, dust_up=True, dust_k=.4, dust_col=(.2, .19, .17)):
    """AO grime in the gaps and corners, dust on the up-facing tops."""
    ao = nt.new("ShaderNodeAmbientOcclusion")
    ao.inputs["Distance"].default_value = ao_dist
    aor = ramp(nt, lk, ao.outputs["AO"], [(0.0, (.22, .2, .18)), (.9, (1, 1, 1))])
    col = mixc(nt, lk, col, aor.outputs[0], 1.0, "MULTIPLY")
    if dust_up:
        geo = nt.new("ShaderNodeNewGeometry")
        sep = nt.new("ShaderNodeSeparateXYZ")
        lk.new(geo.outputs["Normal"], sep.inputs[0])
        up = nt.new("ShaderNodeMapRange")
        up.inputs["From Min"].default_value, up.inputs["From Max"].default_value = .55, .95
        lk.new(sep.outputs["Z"], up.inputs["Value"])
        dn = noise(nt, lk, 2.5, 4, .5, pos)
        dr = nt.new("ShaderNodeMapRange")
        dr.inputs["From Min"].default_value, dr.inputs["From Max"].default_value = .3, .7
        lk.new(dn.outputs["Fac"], dr.inputs["Value"])
        f = math_node(nt, lk, "MULTIPLY", up.outputs[0], dr.outputs[0])
        f = math_node(nt, lk, "MULTIPLY", f, v=dust_k)
        dc = nt.new("ShaderNodeRGB")
        dc.outputs[0].default_value = (*dust_col, 1)
        col = mixc(nt, lk, col, dc.outputs[0], f)
    return col


def stone_mat(name, base=(.2, .185, .165), scale=1.0, blocks=True, wet=True, per_object=False):
    m, nt, lk, bs = mat(name)
    pos = nt.new("ShaderNodeNewGeometry").outputs["Position"]
    n1 = noise(nt, lk, 2.2 * scale, 8, .62, pos)
    n2 = noise(nt, lk, 22 * scale, 6, .7, pos)
    b = Vector(base)
    col = ramp(nt, lk, n1.outputs["Fac"], [(.3, tuple(b * .55)), (.5, tuple(b)), (.72, tuple(b * 1.35))]).outputs[0]
    spk = ramp(nt, lk, n2.outputs["Fac"], [(.35, (.75, .72, .7)), (.6, (1.08, 1.05, 1.0))])
    col = mixc(nt, lk, col, spk.outputs[0], 1.0, "MULTIPLY")
    height = n2.outputs["Fac"]
    if per_object:
        oi = nt.new("ShaderNodeObjectInfo")
        tone = ramp(nt, lk, oi.outputs["Random"], [(0, (.7, .68, .66)), (.5, (1.0, .97, .93)), (1, (1.25, 1.18, 1.08))])
        col = mixc(nt, lk, col, tone.outputs[0], 1.0, "MULTIPLY")
    if blocks:
        # ashlar courses: brick texture in world space, dark mortar, each block its own tone
        mp = nt.new("ShaderNodeMapping")
        lk.new(pos, mp.inputs["Vector"])
        br = nt.new("ShaderNodeTexBrick")
        br.offset, br.squash = .5, 1.0
        br.inputs["Scale"].default_value = 1.0
        br.inputs["Brick Width"].default_value, br.inputs["Row Height"].default_value = .62 * scale, .31 * scale
        br.inputs["Mortar Size"].default_value, br.inputs["Mortar Smooth"].default_value = .012, .6
        br.inputs["Color1"].default_value, br.inputs["Color2"].default_value = (1.1, 1.06, 1.0, 1), (.78, .76, .72, 1)
        br.inputs["Mortar"].default_value = (.25, .23, .2, 1)
        # project on the wall: use XY rotated per face would be best; world X+Y mixed with Z works on the seven faces
        sep = nt.new("ShaderNodeSeparateXYZ")
        lk.new(pos, sep.inputs[0])
        com = nt.new("ShaderNodeCombineXYZ")
        u = math_node(nt, lk, "ADD", sep.outputs["X"], sep.outputs["Y"])
        lk.new(u, com.inputs["X"])
        lk.new(sep.outputs["Z"], com.inputs["Y"])
        lk.new(com.outputs[0], br.inputs["Vector"])
        col = mixc(nt, lk, col, br.outputs["Color"], 1.0, "MULTIPLY")
        height = math_node(nt, lk, "ADD", math_node(nt, lk, "MULTIPLY", br.outputs["Fac"], v=-.6), math_node(nt, lk, "MULTIPLY", n2.outputs["Fac"], v=.4))
    if wet:
        # water streaks running down
        mp2 = nt.new("ShaderNodeMapping")
        mp2.inputs["Scale"].default_value = (6, 6, .35)
        lk.new(pos, mp2.inputs["Vector"])
        st = noise(nt, lk, 3, 4, .5, mp2.outputs[0])
        sr = ramp(nt, lk, st.outputs["Fac"], [(.55, (1, 1, 1)), (.7, (.62, .58, .54))])
        col = mixc(nt, lk, col, sr.outputs[0], 1.0, "MULTIPLY")
    col = grime(nt, lk, col, pos, .35, dust_k=.2)
    lk.new(col, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = .9
    bump = nt.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .55, .02
    lk.new(height, bump.inputs["Height"])
    lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def floor_mat(name):
    """The flagstones (each its own slab of geometry): worn grey-brown stone, each slab its own tone, stains, dust."""
    m = stone_mat(name, (.15, .14, .125), 1.4, blocks=False, wet=False, per_object=True)
    nt, lk = m.node_tree.nodes, m.node_tree.links
    bs = nt["Principled BSDF"]
    src = bs.inputs["Base Color"].links[0].from_socket
    pos = nt.new("ShaderNodeNewGeometry").outputs["Position"]
    sn = noise(nt, lk, .7, 5, .6, pos)
    sr = ramp(nt, lk, sn.outputs["Fac"], [(.6, (1, 1, 1)), (.72, (.5, .43, .38))])
    col = mixc(nt, lk, src, sr.outputs[0], 1.0, "MULTIPLY")
    dn = noise(nt, lk, 1.6, 6, .55, pos)
    dr = ramp(nt, lk, dn.outputs["Fac"], [(.35, (0, 0, 0)), (.65, (1, 1, 1))])
    dc = nt.new("ShaderNodeRGB")
    dc.outputs[0].default_value = (.19, .175, .155, 1)
    col = mixc(nt, lk, col, dc.outputs[0], math_node(nt, lk, "MULTIPLY", dr.outputs[0], v=.45))
    lk.new(col, bs.inputs["Base Color"])
    return m


def wood_mat(name, base=(.045, .03, .02)):
    m, nt, lk, bs = mat(name)
    tc = nt.new("ShaderNodeTexCoord")
    pos = nt.new("ShaderNodeNewGeometry").outputs["Position"]
    mp = nt.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (30, 30, 2.0)
    lk.new(tc.outputs["Object"], mp.inputs["Vector"])
    wv = nt.new("ShaderNodeTexWave")
    wv.wave_type, wv.bands_direction = "BANDS", "Z"
    wv.inputs["Scale"].default_value, wv.inputs["Distortion"].default_value, wv.inputs["Detail"].default_value = .8, 6, 6
    lk.new(mp.outputs[0], wv.inputs["Vector"])
    b = Vector(base)
    col = ramp(nt, lk, wv.outputs["Fac"], [(.2, tuple(b * .55)), (.6, tuple(b)), (1.0, tuple(b * 1.5))]).outputs[0]
    col = grime(nt, lk, col, pos, .08, dust_k=.3)
    # worn edges lighter
    lk.new(col, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value = .7
    bump = nt.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .35, .003
    lk.new(wv.outputs["Fac"], bump.inputs["Height"])
    lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def black_stone_mat(name):
    m, nt, lk, bs = mat(name)
    pos = nt.new("ShaderNodeNewGeometry").outputs["Position"]
    n1 = noise(nt, lk, 6, 8, .6, pos)
    col = ramp(nt, lk, n1.outputs["Fac"], [(.3, (.012, .011, .011)), (.7, (.035, .032, .03))]).outputs[0]
    col = grime(nt, lk, col, pos, .1, dust_k=.6)
    lk.new(col, bs.inputs["Base Color"])
    rr = ramp(nt, lk, n1.outputs["Fac"], [(.3, (.25, .25, .25)), (.7, (.55, .55, .55))])
    lk.new(rr.outputs[0], bs.inputs["Roughness"])
    bump = nt.new("ShaderNodeBump")
    bump.inputs["Strength"].default_value, bump.inputs["Distance"].default_value = .3, .004
    lk.new(noise(nt, lk, 40, 4, .6, pos).outputs["Fac"], bump.inputs["Height"])
    lk.new(bump.outputs[0], bs.inputs["Normal"])
    return m


def flat(name, rgb, rough=.85, metal=0.0, pos_noise=0.0):
    m, nt, lk, bs = mat(name)
    c = nt.new("ShaderNodeRGB")
    c.outputs[0].default_value = (*rgb, 1)
    col = c.outputs[0]
    pos = nt.new("ShaderNodeNewGeometry").outputs["Position"]
    if pos_noise:
        n = noise(nt, lk, 25, 5, .6, pos)
        nr = ramp(nt, lk, n.outputs["Fac"], [(.3, (1 - pos_noise,) * 3), (.7, (1 + pos_noise,) * 3)])
        col = mixc(nt, lk, col, nr.outputs[0], 1.0, "MULTIPLY")
    col = grime(nt, lk, col, pos, .08, dust_k=.5)
    lk.new(col, bs.inputs["Base Color"])
    bs.inputs["Roughness"].default_value, bs.inputs["Metallic"].default_value = rough, metal
    return m


def emit(name, rgb, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    o = nt.nodes.new("ShaderNodeOutputMaterial")
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value, e.inputs["Strength"].default_value = (*rgb, 1), strength
    nt.links.new(e.outputs[0], o.inputs[0])
    return m


def clay(name="clay"):
    m, nt, lk, bs = mat(name)
    bs.inputs["Base Color"].default_value = (.5, .5, .5, 1)
    bs.inputs["Roughness"].default_value = .8
    return m


TEX = HERE / "vault_tex"


def tex_mat(name, img, tile=.5, rough=(.55, .9), bump=.6, tint=(1, 1, 1), per_object=False, dust=.25, metal=0.0, ao=.25, stains=False):
    """A real texture (Codex's tileable photo) box-projected in the object's own metres (the models have no UVs):
    colour from the photo, roughness and relief from its luminance, AO grime in the gaps, dust on the tops."""
    m, nt, lk, bs = mat(name)
    tc = nt.new("ShaderNodeTexCoord")
    mp = nt.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (1 / tile,) * 3
    src = tc.outputs["Object"]
    if per_object:   # each stone its own patch of the photo
        oi = nt.new("ShaderNodeObjectInfo")
        off = nt.new("ShaderNodeVectorMath")
        off.operation = "ADD"
        sc_ = nt.new("ShaderNodeVectorMath")
        sc_.operation = "SCALE"
        sc_.inputs["Scale"].default_value = 37.0
        cmb = nt.new("ShaderNodeCombineXYZ")
        lk.new(oi.outputs["Random"], cmb.inputs["X"])
        lk.new(oi.outputs["Random"], cmb.inputs["Y"])
        lk.new(cmb.outputs[0], sc_.inputs[0])
        lk.new(tc.outputs["Object"], off.inputs[0])
        lk.new(sc_.outputs[0], off.inputs[1])
        src = off.outputs[0]
    lk.new(src, mp.inputs["Vector"])
    it = nt.new("ShaderNodeTexImage")
    it.image = bpy.data.images.load(str(TEX / img), check_existing=True)
    it.projection, it.projection_blend = "BOX", .25
    lk.new(mp.outputs[0], it.inputs["Vector"])
    col = it.outputs["Color"]
    if tint != (1, 1, 1):
        tn = nt.new("ShaderNodeRGB")
        tn.outputs[0].default_value = (*tint, 1)
        col = mixc(nt, lk, col, tn.outputs[0], 1.0, "MULTIPLY")
    pos = nt.new("ShaderNodeNewGeometry").outputs["Position"]
    if per_object:   # each stone its own tone
        oi2 = nt.new("ShaderNodeObjectInfo")
        tone = ramp(nt, lk, oi2.outputs["Random"], [(0, (.62, .6, .58)), (.5, (1.0, .96, .9)), (1, (1.3, 1.2, 1.05))])
        col = mixc(nt, lk, col, tone.outputs[0], 1.0, "MULTIPLY")
    if stains:
        # water run down the walls in long streaks, and candle soot gathering up toward the vault
        mp2 = nt.new("ShaderNodeMapping")
        mp2.inputs["Scale"].default_value = (5, 5, .3)
        lk.new(pos, mp2.inputs["Vector"])
        stn = noise(nt, lk, 2.5, 4, .55, mp2.outputs[0])
        sr = ramp(nt, lk, stn.outputs["Fac"], [(.5, (1, 1, 1)), (.68, (.5, .46, .42))])
        col = mixc(nt, lk, col, sr.outputs[0], 1.0, "MULTIPLY")
        sep = nt.new("ShaderNodeSeparateXYZ")
        lk.new(pos, sep.inputs[0])
        sn = noise(nt, lk, 1.2, 4, .6, pos)
        zz = math_node(nt, lk, "ADD", sep.outputs["Z"], math_node(nt, lk, "MULTIPLY", sn.outputs["Fac"], v=1.2))
        def rng(src, a, b):
            r = nt.new("ShaderNodeMapRange")
            r.inputs["From Min"].default_value, r.inputs["From Max"].default_value = a, b
            lk.new(src, r.inputs["Value"])
            return r.outputs[0]
        soot = ramp(nt, lk, rng(zz, 2.2, 4.4), [(0.0, (1, 1, 1)), (1.0, (.25, .22, .2))])
        col = mixc(nt, lk, col, soot.outputs[0], 1.0, "MULTIPLY")
        # damp low down, the stone darker and greener at the foot
        damp = ramp(nt, lk, rng(zz, 0.0, 1.1), [(0.0, (.6, .62, .55)), (1.0, (1, 1, 1))])
        col = mixc(nt, lk, col, damp.outputs[0], 1.0, "MULTIPLY")
    col = grime(nt, lk, col, pos, ao, dust_k=dust)
    lk.new(col, bs.inputs["Base Color"])
    bw = nt.new("ShaderNodeRGBToBW")
    lk.new(it.outputs["Color"], bw.inputs[0])
    rr = nt.new("ShaderNodeMapRange")
    rr.inputs["To Min"].default_value, rr.inputs["To Max"].default_value = rough[1], rough[0]
    lk.new(bw.outputs[0], rr.inputs["Value"])
    lk.new(rr.outputs[0], bs.inputs["Roughness"])
    bs.inputs["Metallic"].default_value = metal
    b = nt.new("ShaderNodeBump")
    b.inputs["Strength"].default_value, b.inputs["Distance"].default_value = bump, .004
    lk.new(bw.outputs[0], b.inputs["Height"])
    lk.new(b.outputs[0], bs.inputs["Normal"])
    return m


def T(img, fallback, **kw):
    """The texture if Codex's photo is here, else the procedural stand-in."""
    return (lambda: tex_mat("vault_" + img.split("_")[0], img, **kw)) if (TEX / img).exists() else fallback


def M(key):
    if key in MATS:
        return MATS[key]
    if STAGE == "clay":
        MATS[key] = MATS.get("_clay") or clay()
        MATS["_clay"] = MATS[key]
        return MATS[key]
    mk = {
        "wall": T("ashlar_color.png", lambda: stone_mat("vault_wall", (.2, .185, .165), blocks=False, per_object=True), tile=.8, per_object=True, rough=(.75, .95), bump=.8, tint=(.55, .52, .5), stains=True),
        "mortar": lambda: flat("vault_mortar", (.06, .055, .05), .95, pos_noise=.4),
        "rib": T("ashlar_color.png", lambda: stone_mat("vault_rib", (.24, .22, .195), 1.6, blocks=False), tile=.6, rough=(.75, .95), bump=.7, tint=(.6, .57, .54), stains=True),
        "floor": T("flag_color.png", lambda: floor_mat("vault_floor"), tile=1.0, per_object=True, rough=(.55, .9), bump=.7, tint=(.6, .58, .55), dust=.35),
        "pillar": T("ashlar_color.png", lambda: stone_mat("vault_pillar", (.17, .155, .14), 2.5, blocks=False, wet=False), tile=.5, rough=(.7, .95), bump=.7, tint=(.45, .43, .41), dust=.15),
        "wood": T("oak_color.png", lambda: wood_mat("vault_chair_wood"), tile=.35, rough=(.45, .85), bump=.4, tint=(.7, .65, .6), dust=.3, ao=.06),
        "velvet": T("velvet_color.png", lambda: flat("vault_chair_velvet", (.03, .009, .01), .95, pos_noise=.35), tile=.25, rough=(.8, 1.0), bump=.3, tint=(.6, .55, .55), ao=.05),
        "statue": T("basalt_color.png", lambda: black_stone_mat("vault_statue"), tile=.45, rough=(.25, .6), bump=.35, dust=.35, ao=.12),
        "iron": T("iron_color.png", lambda: flat("vault_iron", (.05, .045, .04), .6, .8, .4), tile=.12, rough=(.5, .9), bump=.5, metal=.6, ao=.02),
        "bone": lambda: flat("vault_bone", (.42, .34, .22), .7, pos_noise=.3),
        "tweed": lambda: flat("vault_tweed", (.13, .095, .06), .95, pos_noise=.45),
        "leather": lambda: flat("vault_leather", (.035, .025, .02), .6, pos_noise=.3),
        "paper": T("paper_color.png", lambda: flat("vault_paper", (.3, .25, .17), .9, pos_noise=.3), tile=.25, rough=(.85, .95), bump=.1, tint=(.42, .4, .38), ao=.02),
        "wax": T("wax_color.png", lambda: flat("vault_wax", (.3, .26, .19), .5, pos_noise=.25), tile=.1, rough=(.4, .7), bump=.2, tint=(.55, .5, .45), ao=.02),
        "brass": lambda: flat("vault_brass", (.35, .25, .1), .35, 1.0, .3),
        "rubble": lambda: stone_mat("vault_rubble", (.22, .2, .18), 3, blocks=False, wet=False),
        "web": lambda: flat("vault_web", (.6, .6, .58), .9),
        "flame": lambda: emit("vault_flame", (1.0, .62, .25), 18.0),
        "felt": lambda: flat("vault_felt", (.03, .028, .026), .95, pos_noise=.3),
    }
    MATS[key] = mk[key]()
    return MATS[key]


def setm(ob, key):
    ob.data.materials.clear()
    ob.data.materials.append(M(key))
    return ob


