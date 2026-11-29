"""The outside in real textures (owner, 28 Nov: "outside still looks terrible in blakes and maybe needs codex to make texure
overlayes in blender"): Codex's tileable photo sets in models/src/study_out_tex/ (<name>_color.png, <name>_height.png),
box-projected from object coordinates in metres, each house shifted by its own random so no two tile alike, the big
snow fields sampled at two scales and turned so the tiles never line up, grime streaks down every wall, snow on top.
Exec'd by study_beauty.py just before the name rules (needs M and the lab_beauty/study_mats helpers).
"""
import bpy

OTEX = SRC_DIR / "study_out_tex"                                                            # noqa: F821


def _oimg(nt, name, vec, colorspace="sRGB"):
    p_ = OTEX / name
    if not p_.exists():
        return None
    im = bpy.data.images.load(str(p_), check_existing=True)
    im.colorspace_settings.name = colorspace
    t = _n(nt, "ShaderNodeTexImage", interpolation="Cubic", projection="BOX", projection_blend=.2)   # noqa: F821
    t.image = im
    nt.links.new(vec, t.inputs["Vector"])
    return t.outputs["Color"]


def _ovec(nt, size, rot=0.0, jitter=True):
    """Object coords in tiles (size metres a tile), turned rot about Z, shifted by the object's own random."""
    tc = _n(nt, "ShaderNodeTexCoord")                                                       # noqa: F821
    mp = _n(nt, "ShaderNodeMapping")                                                        # noqa: F821
    mp.inputs["Scale"].default_value = (1 / size,) * 3
    mp.inputs["Rotation"].default_value = (0, 0, rot)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])
    if not jitter:
        return mp.outputs["Vector"]
    oi = _n(nt, "ShaderNodeObjectInfo")                                                     # noqa: F821
    off = _n(nt, "ShaderNodeVectorMath", operation="MULTIPLY")                              # noqa: F821
    nt.links.new(oi.outputs["Random"], off.inputs[0])
    off.inputs[1].default_value = (7.31, 3.17, 0.0)                                         # sideways only: the courses stay level
    add = _n(nt, "ShaderNodeVectorMath", operation="ADD")                                   # noqa: F821
    nt.links.new(mp.outputs["Vector"], add.inputs[0])
    nt.links.new(off.outputs["Vector"], add.inputs[1])
    return add.outputs["Vector"]


def _tex(m_, name, size, tint=(1, 1, 1), bump=.6, dist=.01, invert=False, rough=None, two_scale=False, keep_base=0.0):
    """Lay the set <name> on m_: its colour (times tint) as the base colour (keep_base of the old colour multiplied in),
    its height as bump on top of whatever bump was there."""
    nt = m_.node_tree
    bs = _bsdf(m_)                                                                          # noqa: F821
    v = _ovec(nt, size)
    col = _oimg(nt, f"{name}_color.png", v)
    if col is None:
        print("OUTTEX missing", name)
        return m_
    hgt = _oimg(nt, f"{name}_height.png", v, "Non-Color")
    if two_scale:                                                                           # a second, larger, turned tiling, blended by a soft noise
        v2 = _ovec(nt, size * 2.71, rot=.83)
        col2 = _oimg(nt, f"{name}_color.png", v2)
        h2 = _oimg(nt, f"{name}_height.png", v2, "Non-Color")
        k = _range(nt, _noise(nt, .045, detail=3), .4, .6)                                   # noqa: F821
        col = _mix(nt, col, col2, k)                                                         # noqa: F821
        if hgt is not None and h2 is not None:
            hgt = _mixf(nt, _bw(nt, hgt), _bw(nt, h2), k)                                    # noqa: F821
    c = _mix(nt, col, (*tint, 1), 1.0, "MULTIPLY")                                          # noqa: F821
    old = _src(nt, "Base Color")                                                            # noqa: F821
    if keep_base > 0 and old is not None:
        c = _mix(nt, c, old, keep_base, "MULTIPLY")                                         # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    if rough is not None:
        _src(nt, "Roughness")                                                                # noqa: F821
        bs.inputs["Roughness"].default_value = rough
    if hgt is not None:
        h = _bw(nt, hgt) if not isinstance(hgt, bpy.types.NodeSocketFloat) else hgt         # noqa: F821
        if invert:
            h = _math(nt, "SUBTRACT", 1.0, h)                                                # noqa: F821
        _bump(nt, h, bump, dist)                                                             # noqa: F821
    return m_


def _grime(m_, amount=.55, size=3.0):
    """Water and dirt streaks running down (Codex's grime overlay, mid-grey neutral), darker toward the ground."""
    nt = m_.node_tree
    bs = _bsdf(m_)                                                                          # noqa: F821
    g = _oimg(nt, "grime_color.png", _ovec(nt, size))
    old = _value_or(nt, _src(nt, "Base Color"), tuple(bs.inputs["Base Color"].default_value))   # noqa: F821
    c = old
    if g is not None:                                                                       # overlay: 0.5 grey leaves it, darker darkens
        gm = _math(nt, "MULTIPLY", _bw(nt, g), 2.0)                                          # noqa: F821
        gm = _mixf(nt, 1.0, _math(nt, "MINIMUM", gm, 1.15), amount)                          # noqa: F821
        cg = _n(nt, "ShaderNodeCombineColor")                                               # noqa: F821
        for i_ in range(3):
            nt.links.new(gm, cg.inputs[i_])
        c = _mix(nt, c, cg.outputs[0], 1.0, "MULTIPLY")                                      # noqa: F821
    sep = _pos_z(nt)                                                                         # noqa: F821
    low = _math(nt, "MULTIPLY", _range(nt, sep.outputs["Z"], GROUND + 1.0, GROUND + .05), _range(nt, _noise(nt, 2.5, detail=5), .3, .7, .5, 1.0))   # noqa: F821
    c = _mix(nt, c, (.45, .4, .35, 1), _math(nt, "MULTIPLY", low, .6), "MULTIPLY")           # noqa: F821
    nt.links.new(c, bs.inputs["Base Color"])
    return m_


def _snow_on(m_, amount=1.0):
    return snow_cap(m_, amount)                                                              # noqa: F821


# ---- Blake's house: cream clapboard, grimed, snow on its ledges
M["clapboard"] = _snow_on(_grime(_tex(m_paint("clapboard_tex", (.8, .78, .72), .6, "trim"), "clapboard", 1.15, bump=.7, dist=.012)))   # noqa: F821
M["clapboard_out"] = M["clapboard"]
M["far_trim"] = _snow_on(_grime(m_paint("far_trim_tex", (.72, .7, .65), .5, "trim"), .35))       # painted trim, posts and eaves: no boards on them   # noqa: F821
# ---- slate roofs and brick chimneys
M["slate"] = _snow_on(_tex(mat("roof_slate_tex", (.5, .5, .5), .65), "slate", 1.7, tint=(.75, .75, .8), bump=.8, dist=.02))   # noqa: F821
M["chimney"] = _snow_on(_grime(_tex(mat("chimney_brick_tex", (.5, .5, .5), .9), "brick", 1.3, tint=(.75, .72, .7), bump=.8, dist=.012), .7))   # noqa: F821
# ---- the stone garden walls and kerbs
M["garden_wall"] = _snow_on(_grime(_tex(mat("garden_wall_tex", (.5, .5, .5), .85), "stone_wall", 2.0, tint=(.8, .78, .76), bump=1.0, dist=.03), .5))   # noqa: F821
# ---- bark on every tree
M["bark"] = _snow_on(_tex(mat("bark_tex", (.5, .5, .5), .9), "bark", .9, tint=(.7, .66, .62), bump=1.0, dist=.02))   # noqa: F821
# ---- snow: Codex's trodden crust at two scales, not pure white, a little grit; paths and streets churned grey-brown
for k_, nm_, rough_ in (("snow", "snow", .6), ("snow_path", "snow_path", .7)):
    M[k_] = _tex(m_snow(nm_ + "_tex", rough_), "snow", 2.4, tint=(.98, .95, .9), bump=.5, dist=.02, two_scale=True)   # noqa: F821
for k_ in ("street_e", "street_n"):
    M[k_] = _tex(m_street(k_ + "_tex", "X" if k_ == "street_e" else "Y"), "snow_street", 4.0, tint=(1.0, .98, .95), bump=.6, dist=.03, two_scale=True, keep_base=1.0)   # noqa: F821
# ---- the neighbours: each house its own of cream clapboard, dark green-grey clapboard or red brick, grimed, with
# its sash windows over (the far windows' lap bump turned off: the texture has its own laps and courses)
_fw = mat("far_walls_tex", (.5, .5, .5), .7)                                                 # noqa: F821
_nt = _fw.node_tree
_bs = _bsdf(_fw)                                                                             # noqa: F821
_sets = [("clapboard", 1.15, (.9, .88, .84), False), ("clapboard_dark", 1.15, (1, 1, 1), False), ("brick", 1.3, (.85, .8, .78), False)]
_oi = _n(_nt, "ShaderNodeObjectInfo")                                                        # noqa: F821
_cols, _hs = [], []
for nm_, size_, tint_, inv_ in _sets:
    v_ = _ovec(_nt, size_)
    c_ = _oimg(_nt, f"{nm_}_color.png", v_)
    h_ = _oimg(_nt, f"{nm_}_height.png", v_, "Non-Color")
    if c_ is None:
        continue
    _cols.append(_mix(_nt, c_, (*tint_, 1), 1.0, "MULTIPLY"))                                 # noqa: F821
    hb_ = _bw(_nt, h_) if h_ is not None else _value_or(_nt, None, .5, "value")               # noqa: F821
    _hs.append(_math(_nt, "SUBTRACT", 1.0, hb_) if inv_ else hb_)                            # noqa: F821
if _cols:
    _c, _h = _cols[0], _hs[0]
    for i_ in range(1, len(_cols)):
        sel_ = _math(_nt, "GREATER_THAN", _oi.outputs["Random"], i_ / len(_cols))            # noqa: F821
        _c, _h = _mix(_nt, _c, _cols[i_], sel_), _mixf(_nt, _h, _hs[i_], sel_)               # noqa: F821
    _nt.links.new(_c, _bs.inputs["Base Color"])
    _bump(_nt, _h, .7, .012)                                                                  # noqa: F821
_grime(_fw, .6)
_far_windows(_fw)                                                                            # noqa: F821
for nd_ in _nt.nodes:
    if nd_.bl_idname == "ShaderNodeTexWave":
        nd_.inputs["Scale"].default_value = 0.0
M["far_walls"] = _fw
# ---- study_outside2's: icicles, dead weeds, gutters; and the snowfield's trodden grit (its "trod" attribute)
M["ice"] = mat("icicle", (.85, .9, .95), .05)                                                # noqa: F821
_ib = _bsdf(M["ice"])                                                                        # noqa: F821
_ib.inputs["Transmission Weight"].default_value = .9
_ib.inputs["IOR"].default_value = 1.31
M["weed"] = mat("dead_weeds", (.16, .11, .06), .8)                                           # noqa: F821
_wn = M["weed"].node_tree
_wn.links.new(_mix(_wn, (.2, .14, .07, 1), (.07, .055, .04, 1), _range(_wn, _noise(_wn, 8.0, detail=2), .35, .65)), _bsdf(M["weed"]).inputs["Base Color"])   # noqa: F821
_bsdf(M["weed"]).inputs["Subsurface Weight"].default_value = .2                             # noqa: F821  thin dry stems glow a little against the sun
M["gutter"] = _grime(m_paint("gutter_paint", (.12, .12, .11), .45, "trim"), .5)              # noqa: F821
for k_ in ("snow", "snow_path"):
    _sn_ = M[k_].node_tree
    _sb_ = _bsdf(M[k_])                                                                      # noqa: F821
    _at = _n(_sn_, "ShaderNodeAttribute", attribute_name="trod")                             # noqa: F821
    _tf = _math(_sn_, "MULTIPLY", _at.outputs["Fac"], _range(_sn_, _noise(_sn_, 1.8, detail=6), .3, .7, .55, 1.25), clamp=True)   # noqa: F821
    _gr = _oimg(_sn_, "snow_street_color.png", _ovec(_sn_, 2.2, rot=.4))
    _old = _value_or(_sn_, _src(_sn_, "Base Color"), tuple(_sb_.inputs["Base Color"].default_value))   # noqa: F821
    if _gr is not None:
        _sn_.links.new(_mix(_sn_, _old, _mix(_sn_, _gr, (.85, .8, .75, 1), 1.0, "MULTIPLY"), _tf), _sb_.inputs["Base Color"])   # noqa: F821
    else:
        _sn_.links.new(_old, _sb_.inputs["Base Color"])
    _ro = _value_or(_sn_, _src(_sn_, "Roughness"), _sb_.inputs["Roughness"].default_value, "value")   # noqa: F821
    _sn_.links.new(_mixf(_sn_, _ro, .4, _tf), _sb_.inputs["Roughness"])                       # noqa: F821  wet slush shines a little
    # wind ripples: long low ridges across the whole field
    _rp = _noise(_sn_, 1.2, detail=3, stretch=(1.0, 6.0, 1.0))                               # noqa: F821
    _bump(_sn_, _rp, .45, .03)                                                                # noqa: F821
# ---- study_houses': each house's walls in its own clapboard or brick (no painted windows: they are modelled), dark old
# glass, curtains, shutters
_nw = mat("nwall", (.5, .5, .5), .7)                                                         # noqa: F821
_nwt = _nw.node_tree
_nwb = _bsdf(_nw)                                                                            # noqa: F821
_noi = _n(_nwt, "ShaderNodeObjectInfo")                                                      # noqa: F821
_pal_ = _n(_nwt, "ShaderNodeValToRGB")                                                       # noqa: F821
_pal_.color_ramp.interpolation = "CONSTANT"
_pcs = [(.42, .46, .5), (.78, .66, .4), (.72, .7, .64), (.46, .52, .42), (.58, .44, .36)]      # paint grown dull: no wall reads as white card      # grey-blue, the yellow of 135 Benefit, white, sage, dun
while len(_pal_.color_ramp.elements) < len(_pcs):
    _pal_.color_ramp.elements.new(0)
for _i, (_e, _c) in enumerate(zip(_pal_.color_ramp.elements, _pcs)):
    _e.position, _e.color = _i / len(_pcs), (*_c, 1)
_nwt.links.new(_noi.outputs["Random"], _pal_.inputs["Fac"])
_vcb = _ovec(_nwt, 1.15)
_cbc = _oimg(_nwt, "clapboard_color.png", _vcb)
_cbh = _oimg(_nwt, "clapboard_height.png", _vcb, "Non-Color")
_vbr = _ovec(_nwt, 1.3)
_brc = _oimg(_nwt, "brick_color.png", _vbr)
_brh = _oimg(_nwt, "brick_height.png", _vbr, "Non-Color")
if _cbc is not None and _brc is not None:
    _isb = _math(_nwt, "GREATER_THAN", _noi.outputs["Random"], .8)                          # noqa: F821  one in five of brick
    _cl = _mix(_nwt, _mix(_nwt, _cbc, (1.2, 1.2, 1.2, 1), 1.0, "MULTIPLY"), _pal_.outputs["Color"], 1.0, "MULTIPLY")   # noqa: F821
    _nwt.links.new(_mix(_nwt, _cl, _mix(_nwt, _brc, (.85, .8, .78, 1), 1.0, "MULTIPLY"), _isb), _nwb.inputs["Base Color"])   # noqa: F821
    _bump(_nwt, _mixf(_nwt, _bw(_nwt, _cbh), _bw(_nwt, _brh), _isb), .7, .012)              # noqa: F821
_grime(_nw, .6)
M["nwall"] = _snow_on(_nw, .6)
M["nglass"] = mat("old_glass", (.02, .025, .03), .08)                                        # noqa: F821
M["ncurt"] = mat("curtain", (.42, .2, .1), .9)                                               # noqa: F821
_ncb = _bsdf(M["ncurt"])                                                                     # noqa: F821
_ncb.inputs["Emission Color"].default_value = (1, .55, .25, 1)
_ncb.inputs["Emission Strength"].default_value = .25                                          # lit from the room behind
M["nshut"] = _grime(m_paint("shutter_paint", (.06, .09, .07), .45, "trim"), .4)              # noqa: F821
# each modelled stone of the garden walls: Codex's stone at a large scale, so it reads as the grain of one stone, not a
# second wall of blocks drawn over the first; footprints a trodden blue-grey, not white
M["fieldstone"] = _snow_on(_grime(_tex(mat("fieldstone", (.5, .5, .5), .85), "stone_wall", 5.0, tint=(.72, .7, .68), bump=.6, dist=.02), .5), .7)   # noqa: F821
M["snow_print"] = mat("snow_print", (.36, .4, .5), .8)                                                                       # noqa: F821
# Blake's own clapboards are modelled board by board: their paint only (old cream, chalky, grimed), no drawn boards
M["clap_real"] = _snow_on(_grime(m_paint("clap_real", (.74, .7, .6), .65, "trim"), .55), .5)                                  # noqa: F821
print("OUTTEX done:", sorted(p.name for p in OTEX.glob("*_color.png")))
