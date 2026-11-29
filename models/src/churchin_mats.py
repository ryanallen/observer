"""The church inside's materials (build_churchin.py): Codex 10's textures (models/src/churchin_tex/), box-projected from
object coordinates in metres, under the lab's wear helpers (study_mats.py / lab_beauty.py: grime in the cavities, chipped
edges, patchy dust on every up-facing surface). Forty years shut: the dust is heavy. Exec'd into build_churchin's
globals after the scene is built (needs G, SRC_DIR, CTEX, sc, R).
"""
import zlib

BTEX = ROOT / "preview" / "room2" / "beauty" / "tex"                        # noqa: F821  the lab's overlays (dust, grime)
exec(compile((SRC_DIR / "study_mats.py").read_text(encoding="utf8"), "study_mats", "exec"), globals())   # noqa: F821


def _ct(nt, name, scale=1.0, colorspace="sRGB", offset=(0.0, 0.0), alpha=False, world=False):
    """One of Codex's churchin textures, box-projected (scale: repeats per metre)."""
    p_ = CTEX / name                                                         # noqa: F821
    if not p_.exists():
        return None
    im = bpy.data.images.load(str(p_), check_existing=True)
    im.colorspace_settings.name = colorspace
    tc = _n(nt, "ShaderNodeTexCoord")                                        # noqa: F821
    mp = _n(nt, "ShaderNodeMapping")                                         # noqa: F821
    mp.inputs["Scale"].default_value = (scale, scale, scale)
    mp.inputs["Location"].default_value = (*offset, offset[0] * .7)
    nt.links.new(tc.outputs["Object" if not world else "Generated"], mp.inputs["Vector"])
    if world:
        geo = _n(nt, "ShaderNodeNewGeometry")                                # noqa: F821
        nt.links.new(geo.outputs["Position"], mp.inputs["Vector"])
    t = _n(nt, "ShaderNodeTexImage", interpolation="Cubic", projection="BOX", projection_blend=.3)   # noqa: F821
    t.image = im
    nt.links.new(mp.outputs["Vector"], t.inputs["Vector"])
    return t if alpha else t.outputs["Color"]


def heavy_dust(m, amount=.9, scale=7.0, tone=(.34, .33, .31)):
    """Forty years of dust: grey felt on every up-facing surface, thinner on slopes, patchy, matte."""
    nt = m.node_tree
    bs = _bsdf(m)
    col = _value_or(nt, _src(nt, "Base Color"), tuple(bs.inputs["Base Color"].default_value))   # noqa: F821
    rough = _value_or(nt, _src(nt, "Roughness"), bs.inputs["Roughness"].default_value, "value")   # noqa: F821
    geo = _n(nt, "ShaderNodeNewGeometry")                                     # noqa: F821
    sep = _n(nt, "ShaderNodeSeparateXYZ")                                     # noqa: F821
    nt.links.new(geo.outputs["Normal"], sep.inputs[0])
    up = _range(nt, sep.outputs["Z"], .35, .9)                                # noqa: F821
    pat = _range(nt, _noise(nt, scale, detail=8, rough=.65), .3, .62, .55, 1.0)   # noqa: F821
    fine = _range(nt, _noise(nt, 90, detail=4), .3, .7, .85, 1.0)             # noqa: F821
    f = _math(nt, "MULTIPLY", _math(nt, "MULTIPLY", up, pat), _math(nt, "MULTIPLY", fine, amount), clamp=True)   # noqa: F821
    cav = _cavity(nt, .05)                                                    # noqa: F821  dust banks into the corners too
    f = _math(nt, "MAXIMUM", f, _math(nt, "MULTIPLY", cav, amount * .45), clamp=True)   # noqa: F821
    nt.links.new(_mix(nt, col, (*tone, 1), f), bs.inputs["Base Color"])        # noqa: F821
    nt.links.new(_mixf(nt, rough, .96, f), bs.inputs["Roughness"])            # noqa: F821
    if bs.inputs["Coat Weight"].default_value > 0:
        nt.links.new(_mixf(nt, bs.inputs["Coat Weight"].default_value, 0.0, f), bs.inputs["Coat Weight"])   # noqa: F821
    _bump(nt, _math(nt, "MULTIPLY", f, fine), .25, .0015)                     # noqa: F821
    return m


def m_tex(name, tex, scale, tint_=(1, 1, 1), rough=.7, bump=.2, kind=None, coat=0.0, dust=.9):
    m = mat(name, (.5, .5, .5), rough)                                        # noqa: F821
    nt = m.node_tree
    bs = _bsdf(m)
    c = _ct(nt, tex, scale)
    if c is None:
        c = _value_or(nt, None, (.4, .38, .35, 1))                            # noqa: F821
    c2 = _ct(nt, tex, scale * .63, offset=(.37, .61))                          # a second offset, mixed by a large noise, so no repeat shows
    if c2 is not None:
        c = _mix(nt, c, c2, _range(nt, _noise(nt, .4, detail=3), .42, .58))   # noqa: F821
    c = _mix(nt, c, (*tint_, 1), 1.0, "MULTIPLY")                             # noqa: F821
    mott = _range(nt, _noise(nt, 1.3, detail=7, rough=.6), .3, .7)            # noqa: F821
    c = _mix(nt, c, (.7, .66, .6, 1), _math(nt, "MULTIPLY", mott, .45), "MULTIPLY")   # noqa: F821
    cav = _cavity(nt, .08)                                                    # noqa: F821  grime in the gaps and corners
    c = _mix(nt, c, (.3, .27, .23, 1), _math(nt, "MULTIPLY", cav, .8), "MULTIPLY")   # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    nt.links.new(_mixf(nt, rough - .1, rough + .12, _bw(nt, c)), bs.inputs["Roughness"])   # noqa: F821
    if bump:
        _bump(nt, _bw(nt, c), bump, .002)                                     # noqa: F821
    bs.inputs["Coat Weight"].default_value = coat
    bs.inputs["Coat Roughness"].default_value = .35
    if kind:
        _wear(m, kind)                                                        # noqa: F821
    if dust:
        heavy_dust(m, dust)
    return m


def m_stone(name, col=(.58, .56, .5), course=.32, dust=.9):
    """Dressed limestone: ashlar courses (a brick pattern of big blocks with thin mortar), each block its own tone, soot,
    grime in the joints, chips."""
    m = mat(name, col, .8)                                                    # noqa: F821
    nt = m.node_tree
    bs = _bsdf(m)
    # courses run level on every wall: the brick pattern laid in world (x, z) on walls facing y, in (y, z) on walls
    # facing x, blended by the normal, so no face is smeared
    geo = _n(nt, "ShaderNodeNewGeometry")                                     # noqa: F821
    sp = _n(nt, "ShaderNodeSeparateXYZ")                                      # noqa: F821
    nt.links.new(geo.outputs["Position"], sp.inputs[0])
    sn = _n(nt, "ShaderNodeSeparateXYZ")                                      # noqa: F821
    nt.links.new(geo.outputs["Normal"], sn.inputs[0])
    va = _n(nt, "ShaderNodeCombineXYZ")                                       # noqa: F821
    nt.links.new(sp.outputs["X"], va.inputs[0])
    nt.links.new(sp.outputs["Z"], va.inputs[1])
    vb = _n(nt, "ShaderNodeCombineXYZ")                                       # noqa: F821
    nt.links.new(sp.outputs["Y"], vb.inputs[0])
    nt.links.new(sp.outputs["Z"], vb.inputs[1])
    fac = _range(nt, _math(nt, "ABSOLUTE", sn.outputs["X"]), .35, .65)        # noqa: F821
    vm = _n(nt, "ShaderNodeMix", data_type="VECTOR")                          # noqa: F821
    nt.links.new(fac, vm.inputs["Factor"])
    nt.links.new(va.outputs[0], vm.inputs[4])
    nt.links.new(vb.outputs[0], vm.inputs[5])
    br = _n(nt, "ShaderNodeTexBrick", inputs={"Scale": 1.0, "Mortar Size": .006, "Mortar Smooth": .3, "Bias": 0.0,   # noqa: F821
                                              "Brick Width": course * 1.9, "Row Height": course})
    br.offset = .5
    nt.links.new(vm.outputs[1], br.inputs["Vector"])
    br.inputs["Color1"].default_value = (*col, 1)
    br.inputs["Color2"].default_value = (*[v * .82 for v in col], 1)
    br.inputs["Mortar"].default_value = (.2, .19, .17, 1)
    c = br.outputs["Color"]
    pg = _ct(nt, "plaster_grime.png", .8)
    if pg is not None:
        c = _mix(nt, c, pg, .45, "OVERLAY")                                   # noqa: F821
    mott = _range(nt, _noise(nt, 3, detail=9, rough=.7), .3, .75)             # noqa: F821
    c = _mix(nt, c, (.55, .52, .47, 1), _math(nt, "MULTIPLY", mott, .5), "MULTIPLY")   # noqa: F821
    cav = _cavity(nt, .1)                                                     # noqa: F821
    c = _mix(nt, c, (.25, .23, .2, 1), _math(nt, "MULTIPLY", cav, .8), "MULTIPLY")   # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    _bump(nt, _math(nt, "SUBTRACT", 1.0, br.outputs["Fac"]), .5, .004)        # noqa: F821  the joints sunk
    _bump(nt, _noise(nt, 40, detail=8), .15, .002)                            # noqa: F821
    if dust:
        heavy_dust(m, dust)
    return m


def m_books(name, base=(.35, .3, .26), dust=.6):
    """Leather bindings from Codex's spine atlas: each book (all its parts share the object attribute `seed`) takes its
    own strip of the forty spines; boards take the strip's middle; gilt bands catch a little light."""
    m = mat(name, base, .6)                                                   # noqa: F821
    nt = m.node_tree
    bs = _bsdf(m)
    at = _n(nt, "ShaderNodeAttribute", attribute_type="OBJECT", attribute_name="seed")   # noqa: F821
    tc = _n(nt, "ShaderNodeTexCoord")                                         # noqa: F821
    sep = _n(nt, "ShaderNodeSeparateXYZ")                                     # noqa: F821
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])
    strip = _math(nt, "FLOOR", _math(nt, "MULTIPLY", at.outputs["Fac"], 39.999))   # noqa: F821
    u = _math(nt, "DIVIDE", _math(nt, "ADD", strip, _math(nt, "ADD", .15, _math(nt, "MULTIPLY", sep.outputs["Y"], .7))), 40.0)   # noqa: F821
    v = _math(nt, "ADD", .03, _math(nt, "MULTIPLY", sep.outputs["Z"], .94))   # noqa: F821
    cmb = _n(nt, "ShaderNodeCombineXYZ")                                      # noqa: F821
    nt.links.new(u, cmb.inputs[0])
    nt.links.new(v, cmb.inputs[1])
    p_ = CTEX / "book_spines.png"                                             # noqa: F821
    if p_.exists():
        im = bpy.data.images.load(str(p_), check_existing=True)
        t = _n(nt, "ShaderNodeTexImage", interpolation="Cubic")               # noqa: F821
        t.image = im
        nt.links.new(cmb.outputs[0], t.inputs["Vector"])
        c = _mix(nt, t.outputs["Color"], (.78, .74, .7, 1), 1.0, "MULTIPLY")  # noqa: F821
        bw = _bw(nt, t.outputs["Color"])                                      # noqa: F821
        gilt = _range(nt, bw, .45, .6)                                        # noqa: F821  the bright gilt in the atlas
        nt.links.new(_mixf(nt, .62, .35, gilt), bs.inputs["Roughness"])       # noqa: F821
        nt.links.new(_mixf(nt, 0.0, .7, gilt), bs.inputs["Metallic"])         # noqa: F821
        _bump(nt, bw, .2, .0008)                                              # noqa: F821
    else:
        c = _value_or(nt, None, (*base, 1))                                   # noqa: F821
    worn = _range(nt, _noise(nt, 40, detail=6), .58, .8)                      # noqa: F821  scuffed leather
    c = _mix(nt, c, (.45, .4, .34, 1), _math(nt, "MULTIPLY", worn, .35))      # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    if dust:
        heavy_dust(m, dust, 12)
    return m


def m_leather_dark(name, col, dust=.35):
    m = m_leather(name, col, 900.0, tuple(min(1, v * 2.6) for v in col))     # noqa: F821
    if dust:
        heavy_dust(m, dust, 14)
    return m


def m_glass_dirty(name):
    m = mat(name, (.55, .5, .38), .35)                                         # noqa: F821
    bs = _bsdf(m)
    bs.inputs["Transmission Weight"].default_value = .75
    bs.inputs["IOR"].default_value = 1.5
    nt = m.node_tree
    grime = _range(nt, _noise(nt, 4, detail=8, rough=.7), .35, .7)            # noqa: F821
    nt.links.new(_mixf(nt, .6, .15, grime), bs.inputs["Transmission Weight"])  # noqa: F821
    nt.links.new(_mix(nt, (.5, .46, .36, 1), (.2, .18, .14, 1), grime), bs.inputs["Base Color"])   # noqa: F821
    nt.links.new(_mixf(nt, .25, .8, grime), bs.inputs["Roughness"])           # noqa: F821
    return m


def m_brass_old(name):
    m = m_brass(name, (.55, .4, .18))                                         # noqa: F821
    nt = m.node_tree
    bs = _bsdf(m)
    col = _value_or(nt, _src(nt, "Base Color"), tuple(bs.inputs["Base Color"].default_value))   # noqa: F821
    cav = _cavity(nt, .04)                                                    # noqa: F821
    tarn = _range(nt, _noise(nt, 6, detail=8, rough=.65), .38, .7)            # noqa: F821
    f = _math(nt, "MAXIMUM", _math(nt, "MULTIPLY", cav, .9), _math(nt, "MULTIPLY", tarn, .7), clamp=True)   # noqa: F821
    nt.links.new(_mix(nt, col, (.09, .08, .05, 1), f), bs.inputs["Base Color"])   # noqa: F821  black-brown tarnish
    nt.links.new(_mixf(nt, .3, .75, f), bs.inputs["Roughness"])                # noqa: F821
    heavy_dust(m, .7, 10)
    return m


MATS = {
    "floor": m_tex("ci_floor", "dust_stone_floor.png", .45, (.9, .88, .85), .85, .35, dust=1.0),
    "chancel_floor": m_stone("ci_chancel", (.36, .33, .29), .45, dust=.8),
    "stone": m_stone("ci_stone"),
    "ashlar": m_stone("ci_ashlar", (.6, .58, .52), .3),
    "plaster": m_tex("ci_plaster", "plaster_grime.png", .35, (.95, .92, .86), .9, .3, dust=.5),
    "oak": m_tex("ci_oak", "pew_wood.png", 1.4, (1.5, 1.15, .8), .5, .2, kind=None, coat=.25, dust=1.0),
    "oak_dark": m_tex("ci_oak_dark", "pew_wood.png", 1.1, (.75, .56, .4), .5, .12, kind=None, coat=.2, dust=.85),
    "pine": m_tex("ci_pine", "pew_wood.png", 1.0, (.8, .7, .55), .7, .15),
    "boards": m_tex("ci_boards", "pew_wood.png", .9, (.6, .58, .55), .85, .3, dust=.6),
    "sheet": m_tex("ci_sheet", "dust_sheet.png", 1.2, (1.3, 1.27, 1.2), .95, .25, dust=.5),
    "brass": m_brass_old("ci_brass"),
    "iron": m_paint("ci_iron", (.03, .028, .026), .7, "blackpaint"),          # noqa: F821
    "glass": m_glass_dirty("ci_glass"),
    "books": m_books("ci_books"),
    "forbidden": m_leather_dark("ci_forbidden", (.02, .015, .013)),
    "cipher": m_leather_dark("ci_cipher", (.09, .025, .018), .25),
    "paper": heavy_dust(mat("ci_paper", (.62, .55, .4), .85), .55, 30),       # noqa: F821
    "cloth_red": m_tex("ci_cloth_red", "dust_sheet.png", 3.0, (.42, .07, .06), .95, .15, dust=.9),
    "cloth_black": m_tex("ci_cloth_black", "dust_sheet.png", 3.0, (.06, .055, .055), .95, .15, dust=.6),
    "wax": heavy_dust(mat("ci_wax", (.03, .028, .03), .45), .6),              # noqa: F821
    "rubble": m_tex("ci_rubble", "plaster_grime.png", 2.0, (.9, .86, .8), .9, .4, dust=.6),
    "shard": m_glass_dirty("ci_shard"),
    "bone": mat("ci_bone", (.6, .55, .45), .7),                               # noqa: F821
    "web": mat("ci_web", (.42, .41, .39), .95),                                # noqa: F821
    "dark": mat("ci_dark", (.012, .011, .01), .9),                            # noqa: F821
}
MATS["iron"] = heavy_dust(MATS["iron"], .7)
for k, obs in G.items():                                                      # noqa: F821
    m = MATS.get(k)
    if m is None:
        continue
    for o in obs:
        if o is None or o.name not in bpy.data.objects or o.type not in ("MESH", "CURVE"):
            continue
        o.data.materials.clear()
        o.data.materials.append(m)
# each book's parts share a seed (its root's name), so a book wears one binding
for o in bpy.data.objects:
    if o.type == "MESH" and o in set(G["books"] + G["forbidden"] + G["cipher"] + G["paper"]):   # noqa: F821
        r_ = o
        while r_.parent:
            r_ = r_.parent
        o["seed"] = (zlib.crc32(r_.name.encode()) % 10007) / 10007.0
for o in G["web"]:                                                            # noqa: F821
    o.visible_shadow = False
    o.data.bevel_depth = .0016 if "corona" in o.name else .0005
print("MATS", len(MATS))
